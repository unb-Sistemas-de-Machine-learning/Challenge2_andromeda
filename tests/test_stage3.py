import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from prepare_stage3_data import prepare, normalize, assert_disjoint_partitions
from evaluate_stage3 import model_input
from src.inference.bank_expense import BankExpenseClassifier


class Stage3Tests(unittest.TestCase):
    def test_preparation_is_deterministic_and_traceable(self):
        first = prepare(); second = prepare()
        self.assertEqual(first, second)
        self.assertEqual(len(first), 754)
        self.assertEqual(len({r['row_id'] for r in first}), len(first))
        self.assertEqual(first[0]['description_normalized'], normalize(first[0]['description_original']))
        self.assertTrue(all(r['label_kind'] == 'curated_keyword_weak' for r in first))

    def test_mapping_and_conflicts(self):
        rows = prepare()
        self.assertTrue(any(r['status'] == 'incompatible' and r['source_group'] == 2 for r in rows))
        self.assertTrue(any(r['status'] == 'label_conflict' for r in rows))
        self.assertTrue(any(r['status'] == 'eligible_weak' and r['mapped_category'] == 4 for r in rows))
        self.assertTrue(all(r['mapped_category'] == '' for r in rows if r['source_group'] == 2))

    def test_model_input_has_no_forbidden_fields(self):
        row = prepare()[0]
        self.assertEqual(model_input(row), {'destinatario': row['description_normalized']})

    def test_partition_guard(self):
        train = [{'family_id': 'f1', 'description_normalized': 'a'}]
        validation = [{'family_id': 'f1', 'description_normalized': 'b'}]
        with self.assertRaises(ValueError):
            assert_disjoint_partitions({'train': train, 'validation': validation})
        with self.assertRaises(ValueError):
            assert_disjoint_partitions({'train': train, 'test': [{'family_id': 'f2', 'description_normalized': 'a'}]})
        assert_disjoint_partitions({'train': train, 'validation': [{'family_id': 'f2', 'description_normalized': 'b'}]})

    def test_no_fake_independent_test_or_promotion(self):
        result = json.loads((ROOT / 'reports/stage3_results.json').read_text(encoding='utf-8'))
        self.assertFalse(result['independent_test_available'])
        self.assertIsNone(result['selected_stage3_candidate'])
        self.assertIsNone(result['independent_test_result'])
        self.assertFalse(result['health_supported'])
        self.assertEqual(result['partition_ids'], {})
        for model in result['models'].values():
            self.assertFalse(model['abstention']['automatic_acceptance_allowed'])

    def test_existing_inference_contract_for_empty_unknown_and_ambiguous(self):
        classifier = BankExpenseClassifier()
        for text in ('', '   ', 'zxqv unknown merchant 93841', 'pix'):
            output = classifier.predict(text)
            self.assertEqual(set(output), {'categoria', 'nome_categoria', 'confianca', 'requer_revisao'})
            self.assertTrue(output['requer_revisao'])
            self.assertIsNone(output['confianca'])
        self.assertIsNone(classifier.predict('')['categoria'])


if __name__ == '__main__':
    unittest.main()
