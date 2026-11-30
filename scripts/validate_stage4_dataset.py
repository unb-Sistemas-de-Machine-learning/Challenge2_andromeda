"""Aggregate-only validator for local Stage 4 imports. Does not display descriptions."""
import argparse
import collections
import csv
import json
from pathlib import Path

from import_stage4_transactions import FIELDS, SENSITIVE

REQUIRED = set(FIELDS)
FORBIDDEN = {'amount', 'balance', 'date', 'transaction_date', 'account_number',
             'card_number', 'cpf', 'cnpj', 'raw_transaction_id', 'email', 'phone'}
CLASSES = ('1', '2', '3', '4', '5')


def validate(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        columns = set(reader.fieldnames or [])
        if not REQUIRED <= columns or FORBIDDEN & columns:
            raise ValueError('schema missing required fields or includes forbidden fields')
        rows = list(reader)
    ids = set(); issues = collections.Counter(); by_class = collections.defaultdict(list)
    by_text = collections.defaultdict(set)
    for row in rows:
        if row['record_id'] in ids:
            issues['duplicate_record_id'] += 1
        ids.add(row['record_id'])
        if row['category'] and row['category'] not in CLASSES:
            issues['invalid_category'] += 1
        if row['label_kind'] not in {'human_confirmed', 'unverified_import'}:
            issues['invalid_label_kind'] += 1
        if row['usage_scope'] not in {'training', 'evaluation', 'both'}:
            issues['invalid_usage_scope'] += 1
        if row['category'] and row['label_kind'] != 'human_confirmed':
            issues['unverified_category'] += 1
        if row['description_original'] and any(p.search(row['description_original']) for p in SENSITIVE):
            issues['possible_sensitive_original'] += 1
        if any(p.search(row['description_normalized']) for p in SENSITIVE):
            issues['possible_sensitive_normalized'] += 1
        if not row['description_normalized']:
            issues['missing_description'] += 1
        if row['category']:
            by_class[row['category']].append(row)
            by_text[row['description_normalized']].add(row['category'])
    conflicts = {text for text, labels in by_text.items() if len(labels) > 1}
    issues['category_conflict_rows'] = sum(r['description_normalized'] in conflicts for r in rows)
    if any(r['training_eligible'] == 'true' and (r['label_kind'] != 'human_confirmed' or r['description_normalized'] in conflicts or r['quality_flag'] != 'specific' or r['usage_scope'] not in {'training', 'both'}) for r in rows):
        issues['invalid_training_eligible'] += 1
    classes = {}
    for label in CLASSES:
        items = by_class[label]
        classes[label] = {'confirmed_rows': len(items), 'families': len({r['family_id'] for r in items}),
                          'sources': len({r['source_id'] for r in items}),
                          'banks': len({r['bank_id'] for r in items}),
                          'generic_rows': sum(r['quality_flag'] == 'generic' for r in items),
                          'eligible_rows': sum(r['training_eligible'] == 'true' for r in items)}
    total_confirmed = sum(item['confirmed_rows'] for item in classes.values())
    gate = (len(rows) > 0 and not any(issues.values()) and
            total_confirmed / len(rows) >= .95 and
            all(item['confirmed_rows'] >= 150 and item['eligible_rows'] >= 100 and item['families'] >= 30 and
                item['sources'] >= 3 and item['banks'] >= 2 for item in classes.values()))
    return {'rows': len(rows), 'confirmed_rows': total_confirmed, 'issues': dict(issues),
            'classes': classes, 'pilot_data_gate_passed': gate,
            'independent_test_ready': False,
            'note': 'Pilot thresholds are planning gates; independent split and label audit remain required.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    args = parser.parse_args()
    result = validate(args.dataset)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not any(result['issues'].values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
