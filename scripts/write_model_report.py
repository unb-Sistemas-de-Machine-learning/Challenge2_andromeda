"""Render the measured MoneyData model report from result artifacts."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'reports'/'results.json').read_text(encoding='utf-8'))
s=json.loads((ROOT/'data'/'processed'/'bank_transactions'/'summary.json').read_text(encoding='utf-8'))
fmt=lambda x: f'{x:.3f}'.replace('.',',')
classes={1:'Alimentação',2:'Transporte',3:'Moradia e contas',4:'Saúde',5:'Lazer e compras'}
table='\n'.join(f"| {key} — {classes[key]} | {r['counts']['test'][str(key)]} | {fmt(r['test']['per_class'][str(key)]['precision'])} | {fmt(r['test']['per_class'][str(key)]['recall'])} | {fmt(r['test']['per_class'][str(key)]['f1'])} |" for key in r['classes_evaluated'])
candidates='\n'.join(f"| {c['kind']} | {c['alpha']} | {fmt(c['validation_macro_f1'])} | {fmt(c['train_seconds'])} |" for c in r['candidates'])
correct=r['examples']['correct'][0];wrong=r['examples']['errors'][0]
text=f'''# Primeiro classificador de despesas — MoneyData

Execução local em 29/11/2026. Fonte, licença e exclusões: [auditoria do dataset](dataset_audit.md). O benchmark sintético anterior foi preservado em `results_synthetic_benchmark.json` e `results_synthetic_benchmark.csv`; suas métricas não são diretamente comparáveis às desta base, porque dados, rótulos e protocolo diferem.

## Dados e protocolo

Foram selecionadas {s['source_eligible']} linhas com categorias compatíveis, das quais uma era `Health` e não fornecia suporte para treino/avaliação. Foram excluídas mais {s['excluded_conflict_rows']} linhas de {s['conflict_groups']} famílias com rótulos conflitantes. Restaram {sum(p['rows'] for p in s['partitions'].values())} linhas: {s['partitions']['train']['rows']} treino, {s['partitions']['validation']['rows']} validação e {s['partitions']['test']['rows']} teste, de {sum(p['groups'] for p in s['partitions'].values())} grupos de estabelecimento. Semente 42. Nenhum grupo, descrição idêntica ou par de descrições com similaridade ≥0,90 atravessou partições na verificação executada. A divisão preserva nomes de estabelecimento, mas um único histórico bancário limita a representatividade.

Somente `Transaction Description` entrou no modelo. IDs, saldo, categoria verdadeira, valores, datas, códigos bancários e localização não foram usados. As classes avaliadas foram 1, 2, 3 e 5. **Saúde (4) está indisponível**, sem F1 presumido.

## Seleção sem usar teste

Foram testados TF-IDF de palavras, caracteres e combinação, cada um com regularização 0,001, 0,01 e 0,1. O maior macro-F1 da validação escolheu `{r['selection']['kind']}` com α={r['selection']['alpha']}. O classificador é a implementação de regressão logística SGD já existente no benchmark anterior, reutilizada com classes configuráveis. `scikit-learn` não estava instalado e a tentativa anterior de instalação falhou por DNS/rede. Esses números não são resultados da implementação scikit-learn.

| Vetorização | α | Macro-F1 validação | Treino (s) |
|---|---:|---:|---:|
{candidates}

## Teste com estabelecimentos inéditos

Acurácia **{fmt(r['test']['accuracy'])}**, macro-F1 **{fmt(r['test']['macro_f1'])}**, weighted-F1 **{fmt(r['test']['weighted_f1'])}** em {sum(map(int,r['counts']['test'].values()))} transações. A seleção foi feita antes de consultar esses resultados.

| Categoria | Suporte no teste | Precisão | Recall | F1 |
|---|---:|---:|---:|---:|
{table}

Matriz de confusão; linhas = verdade, colunas = previsão, ordem 1, 2, 3, 5: `{r['test']['confusion_matrix']}`. O modelo tende a prever Alimentação para nomes não vistos; o recall de Lazer e compras é especialmente baixo. Exemplo de acerto sem dado pessoal: `{correct['description']}` → {classes[correct['true']]}. Exemplo de erro: `{wrong['description']}` era {classes[wrong['true']]}, previsto como {classes[wrong['predicted']]}. Descrições truncadas e estabelecimentos inéditos deixam pouca evidência semântica.

## Abstenção, custos e inferência

O limiar de score {r['selection']['score_threshold']} foi escolhido só na validação, exigindo pelo menos 20 aceitas e até 10% de erro entre elas. No teste, a interface aceitou {r['deployed_abstention']['accepted']} de 443 (**{fmt(r['deployed_abstention']['coverage'])}** de cobertura) e errou **{fmt(r['deployed_abstention']['error_among_accepted'])}** das aceitas. Esse erro excede o limite usado na validação. Todas as saídas exigem revisão manual; sem texto ou evidência lexical suficiente a categoria é `null`. A confiança é `null`, pois o softmax não foi calibrado. Não há recomendação de classificação automática.

Treino da configuração escolhida: {fmt(r['train_seconds'])} s. Latência mediana/p95 da **matriz linear sem vetorização**: {fmt(r['latency']['single_linear_only_median_ms'])}/{fmt(r['latency']['single_linear_only_p95_ms'])} ms, em até 100 itens. Latência mediana/p95 **fim a fim no módulo de inferência**: {fmt(r['end_to_end_inference_median_ms'])}/{fmt(r['end_to_end_inference_p95_ms'])} ms em 443 itens, sem leitura do modelo do disco. Artefato persistido (`models/bank_transactions_v1`): {r['model_bytes']} B. Pico de memória não medido.

## Reprodução

No PowerShell, na raiz do repositório:

```powershell
python -m venv --system-site-packages .venv
.venv\\Scripts\\python.exe scripts\\audit_bank_dataset.py
.venv\\Scripts\\python.exe scripts\\prepare_bank_data.py
.venv\\Scripts\\python.exe scripts\\train_bank_classifier.py
.venv\\Scripts\\python.exe scripts\\write_model_report.py
.venv\\Scripts\\python.exe -m unittest discover -s tests -v
'LIDL GB NOTTINGHAM' | .venv\\Scripts\\python.exe -m src.inference.bank_expense
```

Para avançar, coletar rótulos de Saúde e de estabelecimentos brasileiros reais com consentimento, revisar casos ambíguos e validar calibração/abstenção em uma amostra maior e independente. O artefato atual serve como baseline experimental sujeito a revisão manual.
'''
(ROOT/'reports'/'model_report.md').write_text(text,encoding='utf-8')
print(ROOT/'reports'/'model_report.md')
