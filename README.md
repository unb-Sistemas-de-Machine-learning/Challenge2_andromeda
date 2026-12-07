# Challenge2_andromeda
Challenge 2 - Equipe Andrômeda - Sistemas de Machine Learning 2026/02

## Transações brasileiras sintéticas

`scripts/generate_synthetic_transactions.py` lê `empresa` e `categoria` de
`output/extrato_500_empresas_rascunho.csv` e gera
`data/synthetic/transacoes_bancarias_10000.csv`. Os 10.000 registros usam as
500 empresas da fonte, com 2.000 transações por categoria original. Valores e
horários são inteiramente fictícios; o arquivo não representa a distribuição
real de transações bancárias brasileiras. A fonte é um catálogo em rascunho:
o gerador preserva seus nomes e rótulos, sem comprovar a existência ou a
categoria de cada empresa.

```powershell
python scripts/generate_synthetic_transactions.py
```

O período padrão é de dezembro de 2025 a novembro de 2026, com seed 42.
Use `--start-date YYYY-MM-01`, `--months`, `--seed`, `--count`, `--source`,
`--ranges`, `--output` e `--report` para alterar os parâmetros. As três faixas
de valor por categoria ficam em `config/synthetic_transaction_ranges.json`,
em centavos, e são sorteadas com pesos de 55%, 35% e 10%. Uma escala estável
por empresa acrescenta variação. O relatório de qualidade fica em
`reports/synthetic_transactions_quality.json`.

O CSV de saída usa UTF-8, vírgula como delimitador e ponto decimal. Para ler
com pandas: `pd.read_csv("data/synthetic/transacoes_bancarias_10000.csv", sep=",", decimal=".", encoding="utf-8")`.

```powershell
python -m unittest tests.test_generate_synthetic_transactions -v
```

## Classificador experimental dos dados sintéticos

`scripts/train_synthetic_expense.py` valida o CSV gerado e compara classe
majoritária, TF-IDF por palavras e por caracteres com regressão logística SGD.
Executa uma divisão estratificada 70/15/15 de transações de empresas conhecidas
e outra com empresas distintas em cada partição. Seleciona a configuração pelo
F1 macro da validação e avalia o teste depois. Um experimento adicional mede o
efeito de valor e tempo; o classificador selecionado usa somente o nome da
empresa. Nomes literais de categorias são removidos do texto de entrada.

```powershell
python scripts/train_synthetic_expense.py
```

Os modelos experimentais ficam em `models/synthetic_expense_experimental/`
(diretório ignorado pelo Git, como os demais pesos). Resultados detalhados,
métricas e erros ficam em `reports/synthetic_expense_experiment.*`. Para usar
um artefato sem alterar a API principal:

```python
from src.inference.experimental_synthetic import ExperimentalSyntheticClassifier
model = ExperimentalSyntheticClassifier("models/synthetic_expense_experimental/unseen_companies")
print(model.predict("Amil"))
```

O modelo principal foi treinado em rótulos de outra fonte e não cobre Saúde;
suas métricas históricas não são diretamente comparáveis. O ambiente atual
não contém scikit-learn; este experimento reutiliza as implementações NumPy
do projeto. O dataset e seus rótulos são sintéticos e não demonstram desempenho
em extratos bancários reais.

### Etapa 2: empresas desconhecidas

`scripts/improve_unseen_generalization.py` executa cinco divisões estratificadas
por destinatário. Seleciona uma representação de texto pela validação agrupada
e compara duas variantes finais nas mesmas partições: A usa somente
`destinatario`; B acrescenta `valor_brl` padronizado com parâmetros do treino.
Nenhuma data ou hora é lida para os registros de modelagem. Os modelos ficam em
`models/unseen_generalization_stage2/seed_*/A/` e `/B/`; os resultados ficam em
`reports/unseen_generalization_experiment.md`,
`reports/unseen_generalization_results.json` e CSVs de métricas e erros.

```powershell
python scripts/improve_unseen_generalization.py
python -m unittest tests.test_unseen_generalization_stage2 -v
```

Os resultados são exploratórios porque o catálogo fixa uma categoria por
empresa e os valores foram gerados artificialmente a partir dessas categorias.

### Avaliação privada de um extrato real

`scripts/convert_nubank_statement.py` extrai Pix enviados de um PDF do Nubank
com o mesmo layout do extrato analisado, remove destinatários com CPF e MEIs
identificados por nome pessoal e grava somente nomes empresariais em
`data/private/`. Um mapa de rótulos privado separa categorias sustentadas pelo
nome, sugestões e casos indeterminados. `scripts/evaluate_real_statement.py`
avalia os modelos congelados da Etapa 2 apenas nos rótulos sustentados e resume
acertos por transferência e por empresa. O diretório `data/private/` é ignorado
pelo Git.

```powershell
python scripts/convert_nubank_statement.py --pdf "<caminho-do-extrato.pdf>"
python scripts/evaluate_real_statement.py
```

A extração de PDF requer `pdfplumber`, disponível no runtime integrado do
Codex. Os resultados são uma comparação com rótulos aproximados pelo tipo de
destinatário; o PDF não informa a finalidade de cada transferência.

## Primeiro classificador funcional de despesas

O projeto inclui um baseline treinado com o `Bank Transactions Dataset.zip` local. A [auditoria](reports/dataset_audit.md) descreve origem, licença, categorias e exclusões. O [relatório do modelo](reports/model_report.md) apresenta o teste com estabelecimentos desconhecidos. Métricas completas estão em `reports/results.json` e a seleção das configurações em `reports/results.csv`. Os resultados anteriores do ZIP sintético foram preservados em `reports/results_synthetic_benchmark.json` e `.csv`, junto com [seu relatório](reports/report.md).

A planilha nova é de transações bancárias anonimizadas do Reino Unido. O subconjunto supervisionado permite avaliar as classes 1, 2, 3 e 5. **Saúde (4) possui apenas uma linha e não foi treinada.** O modelo é experimental e exige confirmação manual.

### Reproduzir no Windows, sem baixar modelos

Coloque `Bank Transactions Dataset.zip` na raiz do repositório. O ambiente local precisa de Python 3.11 e NumPy 2.x; `scikit-learn` não estava disponível neste ambiente. Os scripts reutilizam o baseline NumPy já existente no benchmark anterior.

```powershell
python -m venv --system-site-packages .venv
.venv\Scripts\python.exe scripts\audit_bank_dataset.py
.venv\Scripts\python.exe scripts\prepare_bank_data.py
.venv\Scripts\python.exe scripts\train_bank_classifier.py
.venv\Scripts\python.exe scripts\write_model_report.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

O pipeline lê o XLSX diretamente do ZIP, sem extrair ou modificar a fonte. As partições intermediárias ficam em `data/processed/bank_transactions/` e o modelo salvo em `models/bank_transactions_v1/`. Esses caminhos são ignorados pelo Git junto com os dados e pesos grandes. Para reproduzir o benchmark sintético anterior, execute `scripts/run_benchmark.py` separadamente; ele grava nos arquivos `results_synthetic_benchmark.*`.

### Inferência importável

```python
from src.inference.bank_expense import BankExpenseClassifier

classifier = BankExpenseClassifier()
result = classifier.predict('LIDL GB NOTTINGHAM')
# categoria, nome_categoria, confianca, requer_revisao
```

Ou pela linha de comando:

```powershell
'LIDL GB NOTTINGHAM' | .venv\Scripts\python.exe -m src.inference.bank_expense
```

Uma descrição sem suporte retorna `categoria: null`. Toda previsão retorna `requer_revisao: true`; `confianca` permanece `null` até haver calibração validada. Não inclua extratos pessoais ou credenciais neste repositório.

### Etapa 2: diagnóstico e comparação

O [diagnóstico de erros](reports/error_analysis.md) e o [relatório de melhoria](reports/model_improvement_report.md) comparam 11 candidatos nas mesmas partições por família de estabelecimento. Os dados estruturados ficam em `reports/improvement_results.json` e `.csv`. A seleção da validação não se confirmou no teste, por isso `models/bank_transactions_v1/` permanece como padrão. O candidato da Etapa 2 foi salvo separadamente em `models/bank_transactions_stage2_candidate/` e não foi ativado.

```powershell
.venv\Scripts\python.exe scripts\analyze_bank_errors.py
.venv\Scripts\python.exe scripts\improve_bank_classifier.py
.venv\Scripts\python.exe scripts\write_improvement_report.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```
## Etapa 3: fontes brasileiras e validação independente

Consulte [fontes](reports/brazilian_data_sources.md), [protocolo](reports/stage3_evaluation_protocol.md), [qualidade](reports/stage3_data_quality.md) e [resultado](reports/stage3_model_report.md). O léxico brasileiro disponível contém palavras-chave curadas, não transações rotuladas. A Etapa 3 não selecionou nem promoveu um modelo e não realizou teste independente brasileiro.

```powershell
.venv\Scripts\python.exe scripts\prepare_stage3_data.py
.venv\Scripts\python.exe scripts\evaluate_stage3.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Etapa 4: aquisição de dados brasileiros

O [levantamento de fontes](reports/stage4_data_acquisition.md), o [plano de coleta voluntária](reports/stage4_data_collection_plan.md) e o [relatório de conclusão](reports/stage4_completion_report.md) documentam o bloqueio de dados reais. A ferramenta isolada `scripts/import_stage4_transactions.py` aceita CSV/OFX locais com consentimento registrado e revisão humana; `scripts/validate_stage4_dataset.py` verifica apenas agregados. O modelo padrão não foi alterado.

## Etapa 5: híbrido experimental adaptativo

O [desenho](reports/stage5_hybrid_design.md), a [avaliação sintética](reports/stage5_hybrid_evaluation.md) e a [conclusão](reports/stage5_completion_report.md) descrevem regras específicas, recuperação TF-IDF local e correções explícitas em SQLite. O componente `src/inference/hybrid_expense.py` é separado da inferência vigente. Nenhuma sugestão é aceita sem revisão.

```powershell
.venv\Scripts\python.exe scripts\evaluate_stage5_hybrid.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Evolução autônoma experimental

A [auditoria](reports/autonomous_audit.md), a [pesquisa](reports/autonomous_research.md), o [benchmark](reports/autonomous_benchmark.md), a [revisão de segurança](reports/autonomous_security_review.md), o [plano de integração](reports/autonomous_integration_plan.md) e o [relatório de conclusão](reports/autonomous_completion_report.md) documentam a variante v2. A interface `ExperimentalExpenseGateway` fica desativada por padrão e não altera `BankExpenseClassifier.predict()`. A variante aprende apenas com correções confirmadas, usa SQLite local, abstém em conflito de evidências locais e sempre exige revisão.

```python
from src.inference.adaptive_gateway import ExperimentalExpenseGateway

gateway = ExperimentalExpenseGateway()  # baseline existente
# Apenas para piloto local e com revisão humana:
gateway = ExperimentalExpenseGateway(enabled=True)
suggestion = gateway.predict('PADARIA SOL CENTRAL')
```

As métricas publicadas para a variante vêm de descrições **sintéticas**, não estimam desempenho em transações brasileiras reais. Use nomes novos ao reproduzir os arquivos de saída:

```powershell
.venv\Scripts\python.exe scripts\autonomous_experiments.py --output reports\nova_avaliacao_sintetica.json
.venv\Scripts\python.exe scripts\benchmark_adaptive.py --output reports\novo_benchmark.json
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

