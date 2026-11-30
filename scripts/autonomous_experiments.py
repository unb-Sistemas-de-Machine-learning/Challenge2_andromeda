"""Exploratory comparison on an authored synthetic stress set; no model selection."""
import argparse
import collections
import json
import math
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.evaluate_stage5_hybrid import measure
from src.inference.adaptive_expense import AdaptiveExpenseClassifier, SafeCorrectionStore, risk_reason
from src.inference.bank_expense import BankExpenseClassifier
from src.inference.hybrid_expense import CorrectionStore, HybridExpenseClassifier, LocalRetriever, RuleEngine, normalize

ADAPT = ROOT / 'data/synthetic/stage5_cases.json'
STRESS = ROOT / 'data/synthetic/autonomous_stress_cases.json'
OUTPUT = ROOT / 'reports/autonomous_experiments.json'


class CharRetriever:
    """Small character trigram TF-IDF proof of concept; deliberately not integrated."""
    def __init__(self, rows):
        self.rows = list(rows)
        self.df = collections.Counter()
        for row in self.rows:
            self.df.update(self._grams(row['normalized']))
        n = len(self.rows)
        self.idf = {g: math.log((1+n)/(1+df))+1 for g, df in self.df.items()}
        self.vectors = [self._vector(row['normalized']) for row in self.rows]

    @staticmethod
    def _grams(text):
        clean = normalize(text)
        return {clean[i:i+3] for i in range(max(0, len(clean)-2))}

    def _vector(self, text):
        values = {g: self.idf[g] for g in self._grams(text) if g in self.idf}
        norm = math.sqrt(sum(x*x for x in values.values()))
        return {g:x/norm for g,x in values.items()} if norm else {}

    def predict(self, description):
        if risk_reason(description):
            return None
        q = self._vector(description)
        scored = []
        for row, vector in zip(self.rows, self.vectors):
            shared = set(q) & set(vector)
            if len(shared) >= 8:
                scored.append((sum(q[g]*vector[g] for g in shared), row['category'], row['family_id']))
        if not scored:
            return None
        best = max(scored)
        families = {family for score, category, family in scored if category == best[1] and score >= .45}
        rival = max((score for score, category, _ in scored if category != best[1]), default=0)
        return best[1] if best[0] >= .45 and len(families) >= 2 and best[0]-rival >= .15 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('experiment output already exists')
    adaptation = json.loads(ADAPT.read_text(encoding='utf-8'))['adaptation']
    stress = json.loads(STRESS.read_text(encoding='utf-8'))
    cases = stress['evaluation']
    if {x['family'] for x in adaptation} & {x['family'] for x in cases}:
        raise ValueError('family leakage')
    if {normalize(x['description']) for x in adaptation} & {normalize(x['description']) for x in cases}:
        raise ValueError('description leakage')
    baseline, rules = BankExpenseClassifier(), RuleEngine()
    with tempfile.TemporaryDirectory() as tmp:
        old_store = CorrectionStore(Path(tmp) / 'old.sqlite')
        new_store = SafeCorrectionStore(Path(tmp) / 'new.sqlite')
        old_hybrid = HybridExpenseClassifier(store=old_store, rules=rules, baseline=baseline)
        new_hybrid = AdaptiveExpenseClassifier(store=new_store, rules=rules, baseline=baseline)
        old_before = measure(cases, lambda text: old_hybrid.predict(text)['categoria'])
        new_before = measure(cases, lambda text: new_hybrid.predict(text)['categoria'])
        for row in adaptation:
            old_store.add(row['description'], row['label'], confirmed=True, family_id=row['family'])
            new_store.add(row['description'], row['label'], confirmed=True, family_id=row['family'])
        word = LocalRetriever(old_store.list())
        char = CharRetriever(old_store.list())
        results = {
            'majority_class_1': measure(cases, lambda text: 1),
            'frozen_baseline': measure(cases, lambda text: baseline.predict(text)['categoria']),
            'rules_only': measure(cases, lambda text: (rules.predict(text) or {}).get('category')),
            'word_tfidf_only': measure(cases, lambda text: (word.predict(text) or {}).get('category') if not risk_reason(text) else None),
            'char_tfidf_only': measure(cases, char.predict),
            'stage5_hybrid_before': old_before,
            'stage5_hybrid_after': measure(cases, lambda text: old_hybrid.predict(text)['categoria']),
            'adaptive_v2_before': new_before,
            'adaptive_v2_after': measure(cases, lambda text: new_hybrid.predict(text)['categoria'])
        }
        cache_rebuilds = new_hybrid.retriever.rebuilds
    order = [1, 2, 3, 4, 5, None]
    for item in results.values():
        predicted = item['predictions_by_id']
        item['confusion_order'] = [str(x) if x is not None else 'abstain_or_ambiguous' for x in order]
        item['confusion_matrix'] = [[sum(case['label'] == true and predicted[case['id']] == guess
                                        for case in cases) for guess in order] for true in order]
    output = {'provenance': stress['provenance'], 'dataset': str(STRESS.relative_to(ROOT)),
              'adaptation_source': str(ADAPT.relative_to(ROOT)), 'seed': 42,
              'adaptation_count': len(adaptation), 'evaluation_count': len(cases),
              'family_overlap': 0, 'description_overlap': 0,
              'char_policy': {'grams': 3, 'min_shared': 8, 'min_similarity': .45,
                              'min_support_families': 2, 'min_margin': .15},
              'v2_cache_rebuilds': cache_rebuilds, 'results': results,
              'selection': 'none; synthetic stress diagnostic only'}
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({name: round(value['macro_f1'], 3) for name,value in results.items()}))


if __name__ == '__main__':
    main()
