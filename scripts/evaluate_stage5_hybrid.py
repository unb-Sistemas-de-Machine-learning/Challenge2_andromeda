"""Frozen synthetic diagnostic; never estimates performance on real Brazilian statements."""
import collections
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.inference.bank_expense import BankExpenseClassifier
from src.inference.hybrid_expense import CorrectionStore, HybridExpenseClassifier, LocalRetriever, RuleEngine, normalize

DATA = ROOT / 'data/synthetic/stage5_cases.json'
RESULT = ROOT / 'reports/stage5_results.json'
REPORT = ROOT / 'reports/stage5_hybrid_evaluation.md'
CLASSES = (1, 2, 3, 4, 5)


def measure(cases, predictor):
    predictions, durations = [], []
    for case in cases:
        start = time.perf_counter()
        predictions.append(predictor(case['description']))
        durations.append((time.perf_counter() - start) * 1000)
    labeled = [(case['label'], prediction) for case, prediction in zip(cases, predictions) if case['label'] is not None]
    per_class = {}
    for label in CLASSES:
        tp = sum(y == label and p == label for y, p in labeled)
        predicted = sum(p == label for p in predictions)
        support = sum(y == label for y, _ in labeled)
        precision = tp / predicted if predicted else 0
        recall = tp / support if support else 0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
        per_class[str(label)] = {'precision': precision, 'recall': recall, 'f1': f1, 'support': support}
    return {
        'macro_f1': sum(item['f1'] for item in per_class.values()) / len(CLASSES),
        'per_class': per_class,
        'suggestion_coverage': sum(p is not None for p in predictions) / len(cases),
        'suggestion_coverage_labeled': sum(p is not None for _, p in labeled) / len(labeled),
        'review_rate': 1.0, 'automatic_coverage': 0.0,
        'accepted_error_rate': None,
        'suggestion_error_labeled': sum(p != y for y, p in labeled if p is not None) / sum(p is not None for _, p in labeled) if any(p is not None for _, p in labeled) else None,
        'unknown_suggestion_count': sum(case['label'] is None and p is not None for case, p in zip(cases, predictions)),
        'latency_median_ms': sorted(durations)[len(durations)//2],
        'latency_p95_ms': sorted(durations)[min(len(durations)-1, int(.95*(len(durations)-1)))],
        'predictions_by_id': {case['id']: prediction for case, prediction in zip(cases, predictions)}
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-prefix', type=Path, help='new prefix for reproduction files; existing paths are never overwritten')
    args = parser.parse_args(argv)
    result_path = args.output_prefix.with_suffix('.json') if args.output_prefix else RESULT
    report_path = args.output_prefix.with_suffix('.md') if args.output_prefix else REPORT
    if args.output_prefix and (result_path.exists() or report_path.exists()):
        parser.error('reproduction output already exists')
    data = json.loads(DATA.read_text(encoding='utf-8'))
    adapt, cases = data['adaptation'], data['evaluation']
    if {x['family'] for x in adapt} & {x['family'] for x in cases}:
        raise ValueError('adaptation/evaluation family leakage')
    if {normalize(x['description']) for x in adapt} & {normalize(x['description']) for x in cases}:
        raise ValueError('adaptation/evaluation description leakage')
    baseline = BankExpenseClassifier()
    rules = RuleEngine()
    with tempfile.TemporaryDirectory() as tmp:
        store = CorrectionStore(Path(tmp) / 'corrections.sqlite')
        hybrid = HybridExpenseClassifier(store=store, rules=rules, baseline=baseline)
        before = measure(cases, lambda text: hybrid.predict(text)['categoria'])
        for row in adapt:
            store.add(row['description'], row['label'], confirmed=True, family_id=row['family'])
        index_start = time.perf_counter()
        retrieval = LocalRetriever(store.list())
        index_build_ms = (time.perf_counter() - index_start) * 1000
        store_bytes = (Path(tmp) / 'corrections.sqlite').stat().st_size
        results = {
            'current_classifier': measure(cases, lambda text: baseline.predict(text)['categoria']),
            'rules_only': measure(cases, lambda text: (rules.predict(text) or {}).get('category')),
            'retrieval_only_after_confirmed_corrections': measure(cases, lambda text: (retrieval.predict(text) or {}).get('category')),
            'hybrid_before_corrections': before,
            'hybrid_after_corrections': measure(cases, lambda text: hybrid.predict(text)['categoria'])
        }
    output = {'dataset': str(DATA.relative_to(ROOT)), 'provenance': data['provenance'],
              'fixture_version': data['version'], 'rule_version': rules.version,
              'adaptation_count': len(adapt), 'evaluation_count': len(cases),
              'labeled_evaluation_count': sum(x['label'] is not None for x in cases),
              'ambiguous_evaluation_count': sum(x['label'] is None for x in cases),
              'family_overlap': 0, 'description_overlap': 0,
              'correction_store_bytes': store_bytes, 'retrieval_index_build_ms': index_build_ms,
              'retrieval_policy': {'minimum_similarity': .35, 'minimum_support_families': 2,
                                   'minimum_shared_terms': 2, 'minimum_class_margin': .15},
              'automatic_acceptance_policy': 'disabled; no real Brazilian validation',
              'results': results}
    result_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = ['# Etapa 5 — avaliação sintética do híbrido', '',
             'Conjunto totalmente sintético e criado para diagnóstico funcional. Não estima desempenho em extratos brasileiros reais. Configuração congelada em `stage5_hybrid_design.md` antes da execução. Correções de adaptação e casos de avaliação têm famílias e descrições normalizadas disjuntas. As 5 linhas ambíguas não têm rótulo verdadeiro e não entram no F1; sugestões nelas são contadas separadamente.', '',
             '| Componente | Macro-F1 de sugestões | Cobertura de sugestões | Erro entre sugestões rotuladas | Sugestões em ambíguas | Revisão | Cobertura automática | Latência mediana ms |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name, item in results.items():
        err = 'n.d.' if item['suggestion_error_labeled'] is None else f"{item['suggestion_error_labeled']:.3f}"
        lines.append(f"| {name} | {item['macro_f1']:.3f} | {item['suggestion_coverage']:.3f} | {err} | {item['unknown_suggestion_count']} | 1,000 | 0,000 | {item['latency_median_ms']:.3f} |")
    lines += ['', '## Por categoria', '', '| Componente | Classe | Precisão | Recall | F1 | Suporte |', '|---|---:|---:|---:|---:|---:|']
    for name, item in results.items():
        for label, detail in item['per_class'].items():
            lines.append(f"| {name} | {label} | {detail['precision']:.3f} | {detail['recall']:.3f} | {detail['f1']:.3f} | {detail['support']} |")
    lines += ['', 'Previsões por caso e custos estruturados estão em `stage5_results.json`. Macro-F1 inclui abstenções como ausência de acerto; precisão inclui sugestões feitas em linhas ambíguas como falsos positivos. Como nenhuma previsão é aceita sem revisão, a taxa de erro **entre aceitas** é indefinida, não zero. Tempo é mediana local em 25 chamadas, não benchmark de produção.', '',
              f'O índice local de {len(adapt)} correções foi montado em {index_build_ms:.3f} ms; o SQLite temporário ocupou {store_bytes} bytes. Não houve download de modelo ou chamada de rede. Esses custos são de execução local pequena e não projetam escala.', '',
              'Os exemplos foram construídos com termos compartilhados entre famílias de adaptação e teste, favorecendo recuperação. Regras contêm alguns aliases exatos presentes na avaliação sintética. Esses fatores demonstram o mecanismo, mas limitam fortemente a generalização. Saúde recebe sugestões locais experimentais, sem validação para automação. O baseline v1 não prevê Saúde. Nenhum modelo ou limiar foi selecionado usando este teste.', '']
    report_path.write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({name: round(item['macro_f1'], 3) for name, item in results.items()}))


if __name__ == '__main__':
    main()
