"""Diagnostic concordance of frozen old artifacts with weak keywords, never an independent test."""
import collections
import csv
import json
import sys
import time
from pathlib import Path

from prepare_stage3_data import ROOT, OUTPUT, SUMMARY
from run_benchmark import metrics
sys.path.insert(0, str(ROOT))
from src.inference.predict import Classifier

REPORT = ROOT / 'reports/stage3_results.json'
CSV = ROOT / 'reports/stage3_results.csv'
CLASSES = [1, 2, 3, 5]


def model_input(row):
    return {'destinatario': row['description_normalized']}


def diagnostic(rows, model_dir):
    model = Classifier(model_dir)
    y, pred, scores, known, durations = [], [], [], [], []
    for row in rows:
        start = time.perf_counter()
        label, score, tokens = model.score(model_input(row))
        durations.append((time.perf_counter() - start) * 1000)
        y.append(int(row['mapped_category'])); pred.append(label); scores.append(score); known.append(tokens)
    result = metrics(y, pred, CLASSES)
    accepted = [i for i, (s, k) in enumerate(zip(scores, known))
                if k and model.meta['validation_score_threshold'] is not None
                and s >= model.meta['validation_score_threshold']]
    distribution = collections.Counter(str(pred[i]) for i in accepted)
    result.update({
        'artifact_bytes': sum(p.stat().st_size for p in Path(model_dir).iterdir() if p.is_file()),
        'training_seconds_stage3': None,
        'latency_median_ms': sorted(durations)[len(durations)//2],
        'selection': 'none; frozen prior artifact',
        'merchant_family_metrics': None,
        'independent_merchant_families': 0,
        'unseen_merchant_f1': None,
        'independent_test_metrics': None,
        'abstention': {
            'threshold': model.meta['validation_score_threshold'],
            'threshold_origin': 'stage1 validation' if model.meta['validation_score_threshold'] is not None else 'none',
            'accepted_rows': len(accepted),
            'accepted_families': len({rows[i]['family_id'] for i in accepted}),
            'coverage_on_weak_lexicon': len(accepted)/len(rows) if rows else 0,
            'weak_label_error_on_accepted': sum(pred[i] != y[i] for i in accepted)/len(accepted) if accepted else None,
            'accepted_predicted_classes': dict(distribution),
            'automatic_acceptance_allowed': False
        }
    })
    return result


def main():
    summary = json.loads(SUMMARY.read_text(encoding='utf-8'))
    with OUTPUT.open(encoding='utf-8', newline='') as handle:
        rows = [r for r in csv.DictReader(handle) if r['status'] == 'eligible_weak' and int(r['mapped_category']) in CLASSES]
    models = {
        'baseline_v1': diagnostic(rows, ROOT / 'models/bank_transactions_v1'),
        'stage2_char_group': diagnostic(rows, ROOT / 'models/bank_transactions_stage2_candidate')
    }
    result = {
        'protocol': 'reports/stage3_evaluation_protocol.md', 'seed': 42,
        'source': summary['source'], 'source_sha256': summary['source_sha256'],
        'mapping_sha256': summary['mapping_sha256'],
        'evaluation_kind': 'weak_lexicon_concordance_only',
        'label_kind': 'curated_keyword_weak', 'partition_ids': {},
        'rows_in_diagnostic': len(rows),
        'distinct_keyword_families': len({r['family_id'] for r in rows}),
        'rows_by_class': dict(collections.Counter(str(r['mapped_category']) for r in rows)),
        'actual_transaction_rows': 0, 'independent_test_available': False,
        'selected_stage3_candidate': None, 'independent_test_result': None,
        'health_supported': False, 'models': models,
        'limitations': ['Keywords are not transactions', 'Labels reflect source theme, not observed purchase purpose',
                        'Family ID is normalized keyword, not verified merchant family',
                        'Prior models and Stage 1/2 tests were already inspected',
                        'Scores are uncalibrated']
    }
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with CSV.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['model', 'evaluation_kind', 'rows', 'macro_f1_weak',
                                                   'accuracy_weak', 'accepted_rows', 'accepted_error_weak',
                                                   'latency_median_ms', 'artifact_bytes', 'independent_test_macro_f1'])
        writer.writeheader()
        for name, item in models.items():
            writer.writerow({'model': name, 'evaluation_kind': result['evaluation_kind'], 'rows': len(rows),
                             'macro_f1_weak': item['macro_f1'], 'accuracy_weak': item['accuracy'],
                             'accepted_rows': item['abstention']['accepted_rows'],
                             'accepted_error_weak': item['abstention']['weak_label_error_on_accepted'],
                             'latency_median_ms': item['latency_median_ms'],
                             'artifact_bytes': item['artifact_bytes'], 'independent_test_macro_f1': ''})
    print(json.dumps({'rows': len(rows), 'models': {k: v['macro_f1'] for k,v in models.items()}}, ensure_ascii=False))


if __name__ == '__main__':
    main()
