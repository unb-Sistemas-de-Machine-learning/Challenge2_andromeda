"""Prepare the attributed Budgi keyword lexicon. These rows are NOT bank transactions."""
import collections
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'config/stage3_budgi_expense_source.json'
MAPPING = ROOT / 'config/stage3_mapping.json'
OUTPUT = ROOT / 'data/processed/stage3_dataset.csv'
SUMMARY = ROOT / 'reports/stage3_data_summary.json'
FIELDS = ['row_id', 'source', 'source_version', 'source_group', 'source_label',
          'description_original', 'description_normalized', 'family_id',
          'mapped_category', 'mapping_reason', 'label_kind', 'status']


def normalize(value):
    value = unicodedata.normalize('NFKD', value.casefold())
    value = ''.join(ch for ch in value if not unicodedata.combining(ch))
    return ' '.join(re.findall(r'[a-z0-9]+', value))


def prepare(source=SOURCE, mapping=MAPPING):
    raw = json.loads(Path(source).read_text(encoding='utf-8'))
    rules = json.loads(Path(mapping).read_text(encoding='utf-8'))
    assert len(raw['expense']) == len(rules['groups'])
    rows = []
    for group_id, group in enumerate(raw['expense']):
        decision = rules['groups'][str(group_id)]
        for word in group['keywords']:
            clean = normalize(word)
            rows.append({
                'row_id': f'budgi-expense-{group_id:02d}-{len(rows):04d}',
                'source': rules['source'], 'source_version': raw['version'],
                'source_group': group_id,
                'source_label': '|'.join(group['categoryTerms']),
                'description_original': word,
                'description_normalized': clean,
                'family_id': hashlib.sha256(clean.encode('utf-8')).hexdigest()[:16] if clean else '',
                'mapped_category': decision['category'] or '',
                'mapping_reason': decision['reason'],
                'label_kind': rules['label_kind'], 'status': 'eligible_weak' if decision['category'] else 'incompatible'
            })
    by_text = collections.defaultdict(list)
    for row in rows:
        if row['description_normalized']:
            by_text[row['description_normalized']].append(row)
    for row in rows:
        key = row['description_normalized']
        if not key:
            row['status'] = 'missing_description'
        elif len(by_text[key]) > 1:
            categories = {str(r['mapped_category']) for r in by_text[key]}
            row['status'] = 'label_conflict' if len(categories) > 1 else 'duplicate'
    return rows


def summarize(rows):
    count = lambda field: dict(sorted(collections.Counter(str(r[field]) for r in rows).items()))
    eligible = [r for r in rows if r['status'] == 'eligible_weak']
    return {
        'source': 'https://github.com/budgi-it/community-category-keywords',
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'mapping_sha256': hashlib.sha256(MAPPING.read_bytes()).hexdigest(),
        'unit': 'curated keyword occurrence, not transaction',
        'rows': len(rows), 'status_counts': count('status'),
        'source_group_counts': count('source_group'),
        'mapped_category_counts_all': count('mapped_category'),
        'eligible_weak_by_class': dict(sorted(collections.Counter(str(r['mapped_category']) for r in eligible).items())),
        'distinct_normalized_keywords': len({r['description_normalized'] for r in rows if r['description_normalized']}),
        'eligible_weak_distinct_families': len({r['family_id'] for r in eligible}),
        'actual_transaction_rows': 0,
        'independent_test_rows': 0,
        'independent_test_available': False,
        'partition_ids': {},
        'no_forbidden_model_fields': True
    }


def assert_disjoint_partitions(partitions):
    """Guard for a future observed-transaction split, grouped by family and text."""
    seen_families, seen_texts = set(), set()
    for name, rows in partitions.items():
        families = {r['family_id'] for r in rows}
        texts = {r['description_normalized'] for r in rows}
        if seen_families & families or seen_texts & texts:
            raise ValueError(f'overlap in partition {name}')
        seen_families.update(families); seen_texts.update(texts)


def main():
    rows = prepare()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
    summary = summarize(rows)
    SUMMARY.parent.mkdir(exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
