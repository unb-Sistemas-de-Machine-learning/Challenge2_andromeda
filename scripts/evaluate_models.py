"""Print measured comparison from reports/results.json."""
import json
from pathlib import Path

if __name__=='__main__':
    results=json.loads((Path(__file__).resolve().parents[1]/'reports'/'results_synthetic_benchmark.json').read_text(encoding='utf-8'))
    for run in results['runs']:
        best=max(run['models'],key=lambda item:item['validation_macro_f1'])
        print(run['cohort'],run['protocol'],best['name'],best['metrics']['macro_f1'])
