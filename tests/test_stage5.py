import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from src.inference.bank_expense import BankExpenseClassifier
from src.inference.hybrid_expense import CorrectionStore, HybridExpenseClassifier, LocalRetriever, RuleEngine, normalize


class Stage5Tests(unittest.TestCase):
    def test_correction_crud_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CorrectionStore(Path(temp) / 'private.sqlite')
            with self.assertRaises(ValueError):
                store.add('Padaria Sol Central', 1)
            with self.assertRaises(ValueError):
                store.add('Padaria Sol Central', 1, confirmed=True, alias='Pad Sol')
            record_id = store.add('Padaria Sol Central', 1, confirmed=True, family_id='padaria-sol',
                                  alias='Pad Sol', alias_confirmed=True)
            self.assertEqual(store.get(record_id)['category'], 1)
            self.assertEqual(store.get(record_id)['alias'], 'pad sol')
            self.assertEqual(len(store.list()), 1)
            store.update(record_id, 'Padaria Sol Centro', 1, confirmed=True)
            self.assertEqual(store.get(record_id)['normalized'], 'padaria sol centro')
            self.assertIsNone(store.get(record_id)['alias'])
            self.assertTrue(store.delete(record_id))
            self.assertIsNone(store.get(record_id))

    def test_normalization_preserves_distinguishing_tokens(self):
        self.assertEqual(normalize('UBER *TRIP 123'), 'uber trip 123')
        self.assertNotEqual(normalize('UBER *TRIP'), normalize('UBER EATS'))
        self.assertNotEqual(normalize('LOJA 01'), normalize('LOJA 02'))

    def test_generic_and_sensitive_corrections_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CorrectionStore(Path(temp) / 'private.sqlite')
            for description in ('PIX', 'Amazon', 'pessoa@email.com', 'CPF 123.456.789-00'):
                with self.assertRaises(ValueError):
                    store.add(description, 1, confirmed=True)
            with self.assertRaises(ValueError):
                store.add('Padaria Sol', 9, confirmed=True)

    def test_rules_are_specific_and_versioned(self):
        rules = RuleEngine()
        self.assertEqual(rules.predict('UBER TRIP')['category'], 2)
        self.assertIsNone(rules.predict('UBER'))
        self.assertIsNone(rules.predict('UBER EATS'))
        self.assertIsNone(rules.predict('PIX'))
        self.assertTrue(all(r['reviewable'] and r['source'] and r['scope'] for r in rules.rules))

    def test_retrieval_needs_two_independent_families(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CorrectionStore(Path(temp) / 'private.sqlite')
            store.add('PADARIA SOL CENTRAL', 1, confirmed=True, family_id='sol')
            self.assertIsNone(LocalRetriever(store.list()).predict('PADARIA NOVA CENTRAL'))
            store.add('PADARIA MAR CENTRAL', 1, confirmed=True, family_id='mar')
            self.assertEqual(LocalRetriever(store.list()).predict('PADARIA NOVA CENTRAL')['category'], 1)
            self.assertIsNone(LocalRetriever(store.list()).predict('PIX'))

    def test_hybrid_without_history_and_with_exact_alias(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CorrectionStore(Path(temp) / 'private.sqlite')
            hybrid = HybridExpenseClassifier(store=store)
            self.assertIsNone(hybrid.predict('PIX')['categoria'])
            self.assertTrue(hybrid.predict('PIX')['requer_revisao'])
            self.assertIsNone(hybrid.predict('AMAZON')['categoria'])
            self.assertEqual(hybrid.predict('UBER TRIP')['categoria'], 2)
            store.add('CLINICA SOL CONSULTA', 4, confirmed=True, alias='CLINICA SOL RETORNO', alias_confirmed=True)
            answer = hybrid.predict('CLINICA SOL RETORNO')
            self.assertEqual(answer['categoria'], 4)
            self.assertTrue(answer['requer_revisao'])
            self.assertIsNone(answer['confianca'])

    def test_conflicting_corrections_abstain(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CorrectionStore(Path(temp) / 'private.sqlite')
            store.add('SERVICO ALFA', 2, confirmed=True)
            store.add('SERVICO ALFA', 5, confirmed=True)
            answer = HybridExpenseClassifier(store=store).predict('SERVICO ALFA')
            self.assertIsNone(answer['categoria'])
            self.assertEqual(answer['motivo_revisao'], 'correcoes_conflitantes')

    def test_synthetic_partition_and_baseline_contract(self):
        data = json.loads((ROOT / 'data/synthetic/stage5_cases.json').read_text(encoding='utf-8'))
        adapt = data['adaptation']; evaluation = data['evaluation']
        self.assertFalse({r['family'] for r in adapt} & {r['family'] for r in evaluation})
        self.assertFalse({normalize(r['description']) for r in adapt} & {normalize(r['description']) for r in evaluation})
        self.assertEqual({r['label'] for r in adapt}, {1, 2, 3, 4, 5})
        baseline = BankExpenseClassifier()
        self.assertEqual(set(baseline.predict('UBER TRIP')),
                         {'categoria', 'nome_categoria', 'confianca', 'requer_revisao'})
        self.assertTrue(baseline.predict('UBER TRIP')['requer_revisao'])


if __name__ == '__main__':
    unittest.main()
