import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.inference.adaptive_expense import (AdaptiveExpenseClassifier, CachedRetriever,
                                           SafeCorrectionStore, StoreUnavailable, risk_reason)
from src.inference.adaptive_gateway import ExperimentalExpenseGateway
from src.inference.hybrid_expense import RuleEngine


class AdaptiveTests(unittest.TestCase):
    def test_sensitive_and_ambiguous_inputs(self):
        for value in ('PIX', 'PIX JOAO', 'MERCADO LIVRE LIVRO', 'AMAZON MARKETPLACE',
                      'ESTORNO LOJA', 'CONTA 12345', 'LOJA 4111 1111 1111 1111',
                      'PIX 11 91234-5678', 'EMAIL pessoa@exemplo.com', 'LOJA 1234567'):
            self.assertIsNotNone(risk_reason(value), value)
        self.assertEqual(risk_reason('X' * 241), 'entrada_longa')
        self.assertEqual(risk_reason(None), 'entrada_vazia')

    def test_store_rejects_sensitive_and_conflicting_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SafeCorrectionStore(Path(tmp) / 'corrections.sqlite')
            with self.assertRaises(ValueError):
                store.add('LOJA 4111 1111 1111 1111', 5, confirmed=True)
            with self.assertRaises(ValueError):
                store.add('PADARIA SOL', 1, confirmed=True, family_id='pessoa@exemplo.com')
            with self.assertRaises(ValueError):
                store.add('PADARIA SOL', 1)
            first = store.add('PADARIA SOL CENTRAL', 1, confirmed=True,
                              alias='PAD SOL CENTRO', alias_confirmed=True)
            self.assertEqual(store.get(first)['category'], 1)
            with self.assertRaises(ValueError):
                store.add('OUTRA LOJA', 5, confirmed=True, alias='PAD SOL CENTRO', alias_confirmed=True)
            with self.assertRaises(ValueError):
                store.update(first, 'LOJA 11 91234-5678', 1, confirmed=True)
            self.assertTrue(store.delete(first))

    def test_concurrent_conflicting_confirmations_are_serialized(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SafeCorrectionStore(Path(tmp) / 'concurrent.sqlite')
            gate = threading.Barrier(2)

            def add(category):
                gate.wait()
                try:
                    store.add('MERCEARIA FICTICIA NORTE', category, confirmed=True)
                    return 'inserted'
                except ValueError:
                    return 'conflict'

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(add, (1, 5)))
            self.assertCountEqual(results, ('inserted', 'conflict'))
            self.assertEqual(len(store.list()), 1)

    def test_cache_rebuilds_after_edit_delete_and_external_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SafeCorrectionStore(Path(tmp) / 'corrections.sqlite')
            cache = CachedRetriever(store)
            cache.evidence('PADARIA LUA CENTRAL')
            self.assertEqual(cache.rebuilds, 1)
            cache.evidence('PADARIA LUA CENTRAL')
            self.assertEqual(cache.rebuilds, 1)
            a = store.add('PADARIA SOL CENTRAL', 1, confirmed=True, family_id='sol')
            b = store.add('PADARIA MAR CENTRAL', 1, confirmed=True, family_id='mar')
            self.assertEqual(cache.evidence('PADARIA LUA CENTRAL')[1]['category'], 1)
            self.assertEqual(cache.rebuilds, 2)
            store.update(a, 'PADARIA SOL CENTRO', 1, confirmed=True, family_id='sol')
            cache.evidence('PADARIA LUA CENTRAL')
            self.assertEqual(cache.rebuilds, 3)
            store.delete(b)
            self.assertIsNone(cache.evidence('PADARIA LUA CENTRAL')[1])
            self.assertEqual(cache.rebuilds, 4)

    def test_baseline_only_does_not_suggest(self):
        class FakeBaseline:
            def predict(self, text):
                return {'categoria': 1}
        with tempfile.TemporaryDirectory() as tmp:
            hybrid = AdaptiveExpenseClassifier(store=SafeCorrectionStore(Path(tmp) / 'c.sqlite'), baseline=FakeBaseline())
            result = hybrid.predict('NOME DESCONHECIDO')
            self.assertIsNone(result['categoria'])
            self.assertTrue(result['requer_revisao'])
            self.assertEqual(result['motivo_revisao'], 'sem_evidencia_local')

    def test_local_conflict_abstains_and_baseline_disagreement_is_flagged(self):
        class FakeBaseline:
            def predict(self, text):
                return {'categoria': 5}
        with tempfile.TemporaryDirectory() as tmp:
            store = SafeCorrectionStore(Path(tmp) / 'c.sqlite')
            hybrid = AdaptiveExpenseClassifier(store=store, baseline=FakeBaseline())
            self.assertEqual(hybrid.predict('UBER TRIP')['categoria'], 2)
            self.assertEqual(hybrid.predict('UBER TRIP')['motivo_revisao'], 'baseline_discorda_revisao')
            store.add('UBER TRIP', 5, confirmed=True)
            conflict = hybrid.predict('UBER TRIP')
            self.assertIsNone(conflict['categoria'])
            self.assertEqual(conflict['motivo_revisao'], 'fontes_locais_discordam')

    def test_missing_or_corrupt_store_falls_back_safely(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'c.sqlite'
            store = SafeCorrectionStore(path)
            hybrid = AdaptiveExpenseClassifier(store=store)
            path.unlink()
            result = hybrid.predict('UBER TRIP')
            self.assertTrue(result['requer_revisao'])
            self.assertEqual(result['categoria'], 2)
            self.assertTrue(any(e.get('status') == 'unavailable' for e in result['evidencias']))
            bad = Path(tmp) / 'bad.sqlite'; bad.write_text('not a database', encoding='utf-8')
            with self.assertRaises(StoreUnavailable) as error:
                SafeCorrectionStore(bad)
            self.assertNotIn(str(bad), str(error.exception))

    def test_locked_store_and_missing_model_degrade_safely(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'c.sqlite'
            store = SafeCorrectionStore(path)
            with patch('src.inference.adaptive_expense.BankExpenseClassifier', side_effect=FileNotFoundError('missing')):
                hybrid = AdaptiveExpenseClassifier(store=store)
            self.assertEqual(hybrid.predict('UBER TRIP')['categoria'], 2)
            blocker = sqlite3.connect(path)
            try:
                blocker.execute('BEGIN EXCLUSIVE')
                answer = hybrid.predict('UBER TRIP')
                self.assertTrue(answer['requer_revisao'])
                self.assertTrue(any(e.get('status') == 'unavailable' for e in answer['evidencias']))
            finally:
                blocker.rollback(); blocker.close()

    def test_rule_config_and_original_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'rules.json'
            path.write_text('{bad', encoding='utf-8')
            with self.assertRaises(json.JSONDecodeError):
                RuleEngine(path)
        from src.inference.bank_expense import BankExpenseClassifier
        old = BankExpenseClassifier().predict('UBER TRIP')
        self.assertEqual(set(old), {'categoria', 'nome_categoria', 'confianca', 'requer_revisao'})

    def test_gateway_disabled_by_default_and_undo(self):
        default = ExperimentalExpenseGateway()
        self.assertEqual(default.mode, 'baseline')
        self.assertEqual(set(default.predict('UBER TRIP')),
                         {'categoria', 'nome_categoria', 'confianca', 'requer_revisao'})
        with self.assertRaises(RuntimeError):
            default.confirm_correction('PADARIA SOL', 1)
        with tempfile.TemporaryDirectory() as tmp:
            store = SafeCorrectionStore(Path(tmp) / 'c.sqlite')
            gateway = ExperimentalExpenseGateway(enabled=True, store=store)
            record_id = gateway.confirm_correction('PADARIA SOL CENTRAL', 1)
            self.assertEqual(gateway.predict('PADARIA SOL CENTRAL')['categoria'], 1)
            self.assertTrue(gateway.undo_correction(record_id))
            self.assertNotEqual(gateway.predict('PADARIA SOL CENTRAL')['motivo_revisao'], 'correcoes_conflitantes')


if __name__ == '__main__':
    unittest.main()
