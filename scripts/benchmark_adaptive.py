"""Repeatable local microbenchmark with fictional merchants; no private data."""
import argparse
import json
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.inference.adaptive_expense import AdaptiveExpenseClassifier, SafeCorrectionStore
from src.inference.bank_expense import BankExpenseClassifier
from src.inference.hybrid_expense import CorrectionStore, HybridExpenseClassifier, RuleEngine, normalize

OUTPUT = ROOT / 'reports/autonomous_benchmark.json'


def summary(values):
    values = sorted(values)
    return {'median_ms': statistics.median(values),
            'p95_ms': values[min(len(values)-1, int(.95*(len(values)-1)))],
            'runs': len(values)}


def timed(call):
    start = time.perf_counter_ns()
    call()
    return (time.perf_counter_ns()-start) / 1_000_000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('benchmark output already exists')
    tracemalloc.start()
    cold = [timed(BankExpenseClassifier) for _ in range(5)]
    baseline = BankExpenseClassifier()
    result = {'provenance': 'fictional in-memory merchants; no transaction data',
              'python': sys.version.split()[0], 'repeats': 3,
              'per_repeat_predictions': 40, 'baseline_initialization': summary(cold),
              'scales': []}
    with tempfile.TemporaryDirectory() as tmp:
        for n in (0, 10, 100):
            scale = {'corrections': n}
            for name in ('stage5', 'adaptive_v2'):
                cls = CorrectionStore if name == 'stage5' else SafeCorrectionStore
                store = cls(Path(tmp) / f'{name}_{n}.sqlite')
                insertion = []
                for i in range(n):
                    text = f'MERCHANT FICTICIO {i} SERVICO {i%5}'
                    insertion.append(timed(lambda t=text, i=i: store.add(t, i%5+1, confirmed=True,
                                                                          family_id=f'family_{i}')))
                query = [timed(store.list) for _ in range(10)]
                rules = RuleEngine() if name == 'stage5' else RuleEngine(ROOT / 'config/adaptive_rules_v2.json')
                if name == 'stage5':
                    startup = timed(lambda: HybridExpenseClassifier(store=store, rules=rules, baseline=baseline))
                    classifier = HybridExpenseClassifier(store=store, rules=rules, baseline=baseline)
                else:
                    startup = timed(lambda: AdaptiveExpenseClassifier(store=store, rules=rules, baseline=baseline))
                    classifier = AdaptiveExpenseClassifier(store=store, rules=rules, baseline=baseline)
                first_prediction = timed(lambda: classifier.predict('MERCHANT NOVO 1 SERVICO 1'))
                latencies = []
                for repeat in range(3):
                    for i in range(40):
                        latencies.append(timed(lambda i=i: classifier.predict(f'MERCHANT NOVO {i%10} SERVICO {i%5}')))
                scale[name] = {'insertion': summary(insertion) if insertion else None,
                               'sqlite_list': summary(query), 'classifier_startup_ms': startup,
                               'prediction': summary(latencies),
                               'first_prediction_including_index_build_ms': first_prediction,
                               'cache_rebuilds': getattr(getattr(classifier, 'retriever', None), 'rebuilds', None),
                               'db_bytes': store.path.stat().st_size}
            result['scales'].append(scale)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    result['python_allocations_peak_bytes'] = peak
    result['normalization_1000_calls_ms'] = timed(lambda: [normalize('MERCADO FICTICIO 01 CENTRO') for _ in range(1000)])
    result['rule_scaling'] = []
    with tempfile.TemporaryDirectory() as tmp:
        for count in (5, 50, 500):
            config = {'version': 'benchmark-synthetic', 'rules': [
                {'id': f'fixture_{i}', 'category': i % 5 + 1, 'source': 'synthetic benchmark',
                 'scope': 'exact', 'confidence': 'unvalidated', 'reviewable': True,
                 'aliases': [f'FICTICIO ESTABELECIMENTO {i}']} for i in range(count)]}
            path = Path(tmp) / f'rules_{count}.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            engine = RuleEngine(path)
            lookups = [timed(lambda: engine.predict('FICTICIO ESTABELECIMENTO 4')) for _ in range(1000)]
            result['rule_scaling'].append({'rules': count, 'lookup': summary(lookups)})
    result['memory_note'] = 'tracemalloc counts Python allocations only, not process RSS or NumPy native memory'
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'scales': [s['corrections'] for s in result['scales']],
                      'peak_python_bytes': peak}))


if __name__ == '__main__':
    main()
