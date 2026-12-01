import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from improve_bank_classifier import sample_weights, policy_pass
from src.inference.bank_expense import BankExpenseClassifier


class ImprovementTests(unittest.TestCase):
    def test_family_weights_reduce_repetition(self):
        rows=[{'label':1,'group':'large'}]*20+[{'label':1,'group':'small'}]
        weights=sample_weights(rows,'group')
        self.assertLess(weights[0],weights[-1])
        self.assertAlmostEqual(float(weights.mean()),1,places=6)

    def test_risk_gate_rejects_concentrated_acceptance(self):
        row={'accepted_families':20,'row_error':0,'family_error':0,
             'largest_family_share':.8,'wilson95_family_error_upper':.16}
        self.assertFalse(policy_pass(row))

    def test_stage2_artifact_keeps_inference_contract(self):
        candidate=BankExpenseClassifier(ROOT/'models'/'bank_transactions_stage2_candidate')
        output=candidate.predict('LIDL GB NOTTINGHAM')
        self.assertEqual(set(output),{'categoria','nome_categoria','confianca','requer_revisao'})
        self.assertIsNone(output['categoria'])
        self.assertTrue(output['requer_revisao'])
        default=BankExpenseClassifier()
        self.assertEqual(default.model.meta['validation_score_threshold'],.5)

    def test_original_results_remain_stage1(self):
        old=json.loads((ROOT/'reports'/'results.json').read_text(encoding='utf-8'))
        self.assertAlmostEqual(old['test']['macro_f1'],0.2406019656019656)
        self.assertEqual(old['selection']['kind'],'char')


if __name__=='__main__':unittest.main()
