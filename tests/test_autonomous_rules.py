import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from audit_adaptive_rules import audit
from src.inference.adaptive_expense import AdaptiveExpenseClassifier, SafeCorrectionStore


class RuleAuditTests(unittest.TestCase):
    def test_current_rules_audit_clean(self):
        result = audit(ROOT / 'config/adaptive_rules_v2.json')
        self.assertEqual(result['rules'], 5)
        self.assertEqual(result['conflicting_aliases'], 0)
        self.assertEqual(result['issues'], [])

    def test_generic_and_cross_category_alias_rejected(self):
        config = json.loads((ROOT / 'config/adaptive_rules_v2.json').read_text(encoding='utf-8'))
        config['rules'][0]['aliases'].append('PIX')
        config['rules'][1]['aliases'].append(config['rules'][0]['aliases'][0])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'rules.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            result = audit(path)
        self.assertIn('generic_or_unsafe_alias', result['issues'])
        self.assertIn('cross_category_alias_conflict', result['issues'])

    def test_adaptive_output_never_echoes_sensitive_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            classifier = AdaptiveExpenseClassifier(store=SafeCorrectionStore(Path(tmp) / 'c.sqlite'))
            text = 'LOJA 4111 1111 1111 1111'
            output = classifier.predict(text)
            self.assertIsNone(output['categoria'])
            self.assertNotIn(text, json.dumps(output, ensure_ascii=False))
            self.assertTrue(output['requer_revisao'])


if __name__ == '__main__':
    unittest.main()
