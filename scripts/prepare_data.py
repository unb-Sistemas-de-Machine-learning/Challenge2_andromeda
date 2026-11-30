"""Inspect the source and sample without writing raw account identifiers."""
from run_benchmark import sample_zip, MAPPING
import collections
import json

if __name__=='__main__':
    rows=sample_zip()
    print(json.dumps({'sample_rows':len(rows),'mapping':MAPPING,
          'by_cohort':dict(collections.Counter(r['cohort'] for r in rows)),
          'exact_duplicates':len(rows)-len({(r['text'],r['amount'],r['timestamp']) for r in rows})},ensure_ascii=False))
