"""Write stage-2 comparison from measured JSON without changing v1 artifacts."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'reports'/'improvement_results.json').read_text(encoding='utf-8'))
F=lambda x:'—' if x is None else f'{x:.3f}'.replace('.',',')
rows=[];matrices=[]
for c in r['candidates']:
    recalls=' / '.join(F(c['test']['per_class'][str(k)]['recall']) for k in (1,2,3,5))
    rows.append(f"| {c['name']} | {F(c['validation']['macro_f1'])} | {F(c['validation_group']['macro_f1'])} | {F(c['test']['macro_f1'])} | {F(c['test_group']['macro_f1'])} | {recalls} | {F(c['train_seconds'])} | {c['artifact_bytes']} | {F(c['latency_end_to_end_median_ms'])} |")
    matrices.append(f"- `{c['name']}`: `{c['test']['confusion_matrix']}`")
by={c['name']:c for c in r['candidates']}
baseline=by['baseline_v1'];chosen=by[r['selected_candidate']]
actual_candidate_bytes=sum(p.stat().st_size for p in (ROOT/'models'/'bank_transactions_stage2_candidate').iterdir())
CI=lambda c:f"[{F(c[0])}; {F(c[1])}]"
risk=[]
for name in ('baseline_v1',r['selected_candidate']):
    candidate=by[name]
    for threshold in (.4,.5,.6):
        v=next(x for x in candidate['validation_risk'] if x['threshold']==threshold)
        t=next(x for x in candidate['test_risk'] if x['threshold']==threshold)
        risk.append(f"| {name} | {F(threshold)} | {v['accepted']} / {v['accepted_families']} | {F(v['row_error'])} | {F(v['family_error'])} | {F(v['wilson95_family_error_upper'])} | {F(v['largest_family_share'])} | {t['accepted']} / {t['accepted_families']} | {F(t['row_error'])} |")
text=f'''# Etapa 2 — melhoria do classificador de despesas

Execução local em 29/11/2026. Diagnóstico prévio em [error_analysis.md](error_analysis.md). Partições `train.jsonl`, `validation.jsonl` e `test.jsonl` da Etapa 1 foram mantidas. O v1 foi reproduzido exatamente antes do treinamento. Todas as métricas completas por classe, candidatos, matrizes, limiares e intervalos estão em [improvement_results.json](improvement_results.json) e [improvement_results.csv](improvement_results.csv); `results.json/csv` da Etapa 1 não foram alterados.

## Comparação controlada

Onze candidatos: baseline v1, TF-IDF de palavras/caracteres/combinado com regressão logística SGD, ajustes de regularização e pesos de classe/família, além de Complement Naive Bayes com palavras e caracteres. Pesos usaram apenas o treino: fatores inversos de frequência por classe e/ou família, com raiz quadrada e média normalizada a 1. O conjunto de validação escolheu o maior **macro-F1 por família**, com macro-F1 por linha como desempate. Uma família gera uma única previsão por voto majoritário; os resultados por linha estão ao lado. Nenhum candidato usou valor, data, localização, saldo ou rótulo como entrada. `scikit-learn` continuou indisponível; LinearSVC não foi executado. O SGD e o ComplementNB reutilizam as implementações NumPy existentes.

| Candidato | F1 val linhas | F1 val famílias | F1 teste linhas | F1 teste famílias | Recall teste 1 / 2 / 3 / 5 | Treino s | Artefato estimado B | Latência fim a fim mediana ms |
|---|---:|---:|---:|---:|---|---:|---:|---:|
{chr(10).join(rows)}

Acurácia e weighted-F1 de cada candidato estão no JSON/CSV. As matrizes de confusão do teste usam linhas verdadeiras e colunas previstas, ordem 1, 2, 3, 5:

{chr(10).join(matrices)}

O candidato escolhido pela validação foi **{r['selected_candidate']}**, com macro-F1 por família {F(chosen['validation_group']['macro_f1'])} contra {F(baseline['validation_group']['macro_f1'])} do v1. No teste, seu macro-F1 por linha foi **{F(chosen['test']['macro_f1'])}** contra **{F(baseline['test']['macro_f1'])}** do v1; por família, {F(chosen['test_group']['macro_f1'])} contra {F(baseline['test_group']['macro_f1'])}. A distribuição de previsões não confirma melhora equilibrada: os recalls de Transporte, Moradia e contas e Lazer e compras do selecionado foram {F(chosen['test']['per_class']['2']['recall'])}, {F(chosen['test']['per_class']['3']['recall'])} e {F(chosen['test']['per_class']['5']['recall'])}. A classe 3 caiu a zero.

No teste, `char_class` e `char_complement_nb` tiveram macro-F1 por linha de {F(by['char_class']['test']['macro_f1'])} e {F(by['char_complement_nb']['test']['macro_f1'])}. Esses números são **exploratórios após a seleção prévia**; escolhê-los agora pelo teste violaria o protocolo. Seus intervalos bootstrap pareados por família para a diferença contra v1 incluem zero: `char_class` {CI(by['char_class']['test_vs_baseline_posthoc']['ci95'])}; `char_complement_nb` {CI(by['char_complement_nb']['test_vs_baseline_posthoc']['ci95'])}. Para o candidato selecionado, a diferença no teste tem intervalo {CI(r['test_bootstrap_difference_posthoc']['ci95'])}. O bootstrap reamostrou famílias dentro de cada classe, 1.000 vezes; não tratou transações recorrentes como independentes. Há somente cinco famílias de Moradia e contas em validação e teste, então os intervalos ainda são frágeis.

## Risco versus cobertura

Critério operacional declarado antes da avaliação do teste: na validação, erro por linha ≤10%, erro por família ≤10%, pelo menos 20 famílias aceitas, nenhuma família com mais de 25% das aceitações e limite superior de Wilson 95% para erro por família ≤20%. Scores softmax não são probabilidades calibradas. A tabela mostra limiares ilustrativos; o JSON contém todos de 0,35 a 0,90, incluindo distribuição das classes aceitas.

| Modelo | Limiar | Aceitas val / famílias | Erro val linha | Erro val família | Wilson sup. | Maior família val | Aceitas teste / famílias | Erro teste linha |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(risk)}

**Nenhum limiar passou** o critério pré-declarado na validação; a política para aceitação sem revisão tem cobertura zero. No v1, limiar 0,50 aceitou 70 linhas do teste, 69 previstas como Alimentação e uma como Lazer e compras, com 10 erros. Isso demonstra que a cobertura total esconde concentração por classe. No candidato selecionado, o limiar 0,50 aceitou {next(x for x in chosen['test_risk'] if x['threshold']==.5)['accepted']} linhas, com erro {F(next(x for x in chosen['test_risk'] if x['threshold']==.5)['row_error'])}; a distribuição prevista entre aceitas foi {next(x for x in chosen['test_risk'] if x['threshold']==.5)['accepted_predictions']}. Nenhuma dessas simulações autoriza uso sem revisão.

## Decisão e limitações

**Manter `models/bank_transactions_v1/` como modelo padrão.** O candidato definido somente pela validação foi salvo separadamente em `models/bank_transactions_stage2_candidate/` ({actual_candidate_bytes} B efetivos), mas não ativado; sua metadata tem limiar `null`, portanto a interface compatível se abstém de todas as sugestões se ele for carregado. A interface padrão `BankExpenseClassifier()` permanece funcional e continua marcando toda previsão com `requer_revisao: true` e `confianca: null`. Não há evidência consistente para alegar melhoria de generalização. A principal limitação observada é a pequena diversidade de famílias, o desequilíbrio de famílias por classe e a mudança de padrões de descrição entre partições. **Saúde (4) não foi treinada nem avaliada.** Nenhuma regra lexical foi adicionada: padrões vistos em poucos comerciantes ou na validação não sustentam precisão para estabelecimentos novos.

## Reproduzir

```powershell
.venv\\Scripts\\python.exe scripts\\analyze_bank_errors.py
.venv\\Scripts\\python.exe scripts\\improve_bank_classifier.py
.venv\\Scripts\\python.exe scripts\\write_improvement_report.py
.venv\\Scripts\\python.exe -m unittest discover -s tests -v
```

Próximo passo: obter dados rotulados adicionais, sobretudo famílias de Moradia e contas, Lazer e compras e Saúde, e um novo conjunto externo brasileiro mantido intacto. Com mais famílias independentes, repetir a seleção e confirmar os candidatos de pesos de classe e ComplementNB em um teste ainda não consultado.
'''
(ROOT/'reports'/'model_improvement_report.md').write_text(text,encoding='utf-8')
print(ROOT/'reports'/'model_improvement_report.md')
