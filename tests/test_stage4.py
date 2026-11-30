import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from import_stage4_transactions import FIELDS, build, csv_rows, load_consent, normalized, ofx_rows
from validate_stage4_dataset import validate


def consent():
    return {'consent_id': 'fictional', 'consent_evidence_attested': True, 'status': 'granted',
            'purpose': 'research_expense_classifier', 'source_id': 'volunteer-fictional',
            'bank_id': 'bank-fictional', 'source_version': 'v1',
            'allow_training': True, 'allow_independent_evaluation': True,
            'allow_original_description': False, 'allow_health_category': False}


class Stage4Tests(unittest.TestCase):
    def setUp(self):
        self.key = b'k' * 32

    def test_consent_is_required(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'consent.json'
            invalid = consent(); invalid['status'] = 'not_granted'
            path.write_text(json.dumps(invalid), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_consent(path)
            path.write_text(json.dumps(consent()), encoding='utf-8')
            self.assertEqual(load_consent(path)['source_id'], 'volunteer-fictional')

    def test_csv_mapping_and_no_original_or_financial_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'fictional.csv'
            path.write_text('descricao,id,valor,saldo\nPadaria Sol,a1,-10,999\n', encoding='utf-8')
            mapping = {'description': 'descricao', 'transaction_id': 'id', 'amount': 'valor'}
            source = list(csv_rows(path, mapping))
            rows, counts = build(source, consent(), self.key, 'voluntary_csv')
            self.assertEqual(counts['imported'], 1)
            self.assertEqual(rows[0]['description_original'], '')
            self.assertEqual(rows[0]['description_normalized'], 'padaria sol')
            self.assertEqual(rows[0]['category'], '')
            self.assertEqual(rows[0]['label_kind'], 'unverified_import')
            self.assertNotIn('amount', rows[0]); self.assertNotIn('saldo', rows[0])
            self.assertEqual(set(rows[0]), set(FIELDS))

    def test_missing_duplicate_and_privacy_rejection(self):
        source = [{'description': '', 'transaction_id': 'a'},
                  {'description': 'Padaria Sol', 'transaction_id': 'b'},
                  {'description': 'Padaria Sol', 'transaction_id': 'b'},
                  {'description': 'Fulano CPF 123.456.789-00', 'transaction_id': 'c'}]
        rows, counts = build(source, consent(), self.key, 'voluntary_csv')
        self.assertEqual(len(rows), 1)
        self.assertEqual(counts['missing_description'], 1)
        self.assertEqual(counts['duplicate'], 1)
        self.assertEqual(counts['privacy_rejected'], 1)

    def test_review_does_not_promote_source_label(self):
        source = [{'description': 'Padaria Sol', 'transaction_id': 'b', 'source_category': 'Alimentacao'}]
        pending, _ = build(source, consent(), self.key, 'voluntary_csv')
        self.assertEqual(pending[0]['training_eligible'], 'false')
        reviewed, _ = build(source, consent(), self.key, 'voluntary_csv', {pending[0]['record_id']: '1'})
        self.assertEqual(reviewed[0]['label_kind'], 'human_confirmed')
        self.assertEqual(reviewed[0]['training_eligible'], 'true')
        with self.assertRaises(ValueError):
            build(source, consent(), self.key, 'voluntary_csv', {pending[0]['record_id']: '4'})

    def test_evaluation_only_consent_cannot_create_training_rows(self):
        source = [{'description': 'Padaria Sol', 'transaction_id': 'b'}]
        evaluation_consent = consent(); evaluation_consent['allow_training'] = False
        pending, _ = build(source, evaluation_consent, self.key, 'voluntary_csv')
        reviewed, _ = build(source, evaluation_consent, self.key, 'voluntary_csv',
                            {pending[0]['record_id']: '1'})
        self.assertEqual(reviewed[0]['usage_scope'], 'evaluation')
        self.assertEqual(reviewed[0]['training_eligible'], 'false')

    def test_conflict_and_generic_are_not_training_eligible(self):
        source = [{'description': 'Padaria Sol', 'transaction_id': 'b'},
                  {'description': 'Padaria Sol', 'transaction_id': 'c'},
                  {'description': 'Pix', 'transaction_id': 'd'}]
        pending, _ = build(source, consent(), self.key, 'voluntary_csv')
        review = dict(zip([r['record_id'] for r in pending], ['1', '5', '2']))
        reviewed, counts = build(source, consent(), self.key, 'voluntary_csv', review)
        self.assertEqual(counts['category_conflict'], 2)
        self.assertTrue(all(r['training_eligible'] == 'false' for r in reviewed))

    def test_ofx_sgml_import(self):
        content = '<OFX><STMTTRN><FITID>fictional1\n<DTPOSTED>20260101\n<TRNAMT>-10\n<NAME>Padaria Sol\n</STMTTRN></OFX>'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'fictional.ofx'
            path.write_text(content, encoding='utf-8')
            rows = list(ofx_rows(path))
            self.assertEqual(rows[0]['description'], 'Padaria Sol')
            self.assertEqual(len(build(rows, consent(), self.key, 'voluntary_ofx')[0]), 1)

    def test_validator_requires_real_review_and_diversity(self):
        source = [{'description': 'Padaria Sol', 'transaction_id': 'b'}]
        pending, _ = build(source, consent(), self.key, 'voluntary_csv')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'prepared.csv'
            with path.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS)
                writer.writeheader(); writer.writerows(pending)
            result = validate(path)
            self.assertFalse(result['pilot_data_gate_passed'])
            self.assertEqual(result['confirmed_rows'], 0)
            self.assertFalse(result['independent_test_ready'])

    def test_cli_two_pass_fictional_workflow(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            input_file = base / 'fictional.csv'
            input_file.write_text('descricao,id\nPadaria Sol,f1\n', encoding='utf-8')
            mapping = base / 'map.json'
            mapping.write_text(json.dumps({'description': 'descricao', 'transaction_id': 'id'}), encoding='utf-8')
            manifest = base / 'consent.json'
            manifest.write_text(json.dumps(consent()), encoding='utf-8')
            key = base / 'key.bin'; key.write_bytes(self.key)
            script = ROOT / 'scripts/import_stage4_transactions.py'
            common = [sys.executable, str(script), '--input', str(input_file), '--map', str(mapping),
                      '--consent', str(manifest), '--key', str(key)]
            pending_file = base / 'pending.csv'
            subprocess.run(common + ['--output', str(pending_file)], check=True, capture_output=True)
            with pending_file.open(encoding='utf-8', newline='') as stream:
                pending = list(csv.DictReader(stream))
            self.assertEqual(pending[0]['category'], '')
            review_file = base / 'review.csv'
            review_file.write_text('record_id,category,reviewer_confirmation\n'
                                   + pending[0]['record_id'] + ',1,holder_confirmed\n', encoding='utf-8')
            reviewed_file = base / 'reviewed.csv'
            subprocess.run(common + ['--review', str(review_file), '--output', str(reviewed_file)],
                           check=True, capture_output=True)
            result = validate(reviewed_file)
            self.assertEqual(result['confirmed_rows'], 1)
            self.assertFalse(result['pilot_data_gate_passed'])


if __name__ == '__main__':
    unittest.main()
