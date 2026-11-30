# Primeiro classificador de despesas — MoneyData

Execução local em 29/11/2026. Fonte, licença e exclusões: [auditoria do dataset](dataset_audit.md). O benchmark sintético anterior foi preservado em `results_synthetic_benchmark.json` e `results_synthetic_benchmark.csv`; suas métricas não são diretamente comparáveis às desta base, porque dados, rótulos e protocolo diferem.

## Dados e protocolo

Foram selecionadas 2160 linhas com categorias compatíveis, das quais uma era `Health` e não fornecia suporte para treino/avaliação. Foram excluídas mais 53 linhas de 2 famílias com rótulos conflitantes. Restaram 2106 linhas: 990 treino, 673 validação e 443 teste, de 348 grupos de estabelecimento. Semente 42. Nenhum grupo, descrição idêntica ou par de descrições com similaridade ≥0,90 atravessou partições na verificação executada. A divisão preserva nomes de estabelecimento, mas um único histórico bancário limita a representatividade.

Somente `Transaction Description` entrou no modelo. IDs, saldo, categoria verdadeira, valores, datas, códigos bancários e localização não foram usados. As classes avaliadas foram 1, 2, 3 e 5. **Saúde (4) está indisponível**, sem F1 presumido.

## Seleção sem usar teste

Foram testados TF-IDF de palavras, caracteres e combinação, cada um com regularização 0,001, 0,01 e 0,1. O maior macro-F1 da validação escolheu `char` com α=0.1. O classificador é a implementação de regressão logística SGD já existente no benchmark anterior, reutilizada com classes configuráveis. `scikit-learn` não estava instalado e a tentativa anterior de instalação falhou por DNS/rede. Esses números não são resultados da implementação scikit-learn.

| Vetorização | α | Macro-F1 validação | Treino (s) |
|---|---:|---:|---:|
| word | 0.001 | 0,402 | 0,193 |
| word | 0.01 | 0,401 | 0,190 |
| word | 0.1 | 0,428 | 0,189 |
| char | 0.001 | 0,466 | 0,215 |
| char | 0.01 | 0,461 | 0,217 |
| char | 0.1 | 0,519 | 0,218 |
| combined | 0.001 | 0,461 | 0,216 |
| combined | 0.01 | 0,443 | 0,215 |
| combined | 0.1 | 0,516 | 0,220 |

## Teste com estabelecimentos inéditos

Acurácia **0,402**, macro-F1 **0,241**, weighted-F1 **0,284** em 443 transações. A seleção foi feita antes de consultar esses resultados.

| Categoria | Suporte no teste | Precisão | Recall | F1 |
|---|---:|---:|---:|---:|
| 1 — Alimentação | 161 | 0,404 | 0,988 | 0,573 |
| 2 — Transporte | 34 | 1,000 | 0,088 | 0,162 |
| 3 — Moradia e contas | 124 | 0,938 | 0,121 | 0,214 |
| 5 — Lazer e compras | 124 | 0,033 | 0,008 | 0,013 |

Matriz de confusão; linhas = verdade, colunas = previsão, ordem 1, 2, 3, 5: `[[159, 0, 1, 1], [31, 3, 0, 0], [81, 0, 15, 28], [123, 0, 0, 1]]`. O modelo tende a prever Alimentação para nomes não vistos; o recall de Lazer e compras é especialmente baixo. Exemplo de acerto sem dado pessoal: `PUB ON THE POND` → Alimentação. Exemplo de erro: `THE PRINCIPAL MANC` era Alimentação, previsto como Moradia e contas. Descrições truncadas e estabelecimentos inéditos deixam pouca evidência semântica.

## Abstenção, custos e inferência

O limiar de score 0.5 foi escolhido só na validação, exigindo pelo menos 20 aceitas e até 10% de erro entre elas. No teste, a interface aceitou 70 de 443 (**0,158** de cobertura) e errou **0,143** das aceitas. Esse erro excede o limite usado na validação. Todas as saídas exigem revisão manual; sem texto ou evidência lexical suficiente a categoria é `null`. A confiança é `null`, pois o softmax não foi calibrado. Não há recomendação de classificação automática.

Treino da configuração escolhida: 0,218 s. Latência mediana/p95 da **matriz linear sem vetorização**: 0,009/0,009 ms, em até 100 itens. Latência mediana/p95 **fim a fim no módulo de inferência**: 0,028/0,054 ms em 443 itens, sem leitura do modelo do disco. Artefato persistido (`models/bank_transactions_v1`): 82891 B. Pico de memória não medido.

## Reprodução

No PowerShell, na raiz do repositório:

```powershell
python -m venv --system-site-packages .venv
.venv\Scripts\python.exe scripts\audit_bank_dataset.py
.venv\Scripts\python.exe scripts\prepare_bank_data.py
.venv\Scripts\python.exe scripts\train_bank_classifier.py
.venv\Scripts\python.exe scripts\write_model_report.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
'LIDL GB NOTTINGHAM' | .venv\Scripts\python.exe -m src.inference.bank_expense
```

Para avançar, coletar rótulos de Saúde e de estabelecimentos brasileiros reais com consentimento, revisar casos ambíguos e validar calibração/abstenção em uma amostra maior e independente. O artefato atual serve como baseline experimental sujeito a revisão manual.
