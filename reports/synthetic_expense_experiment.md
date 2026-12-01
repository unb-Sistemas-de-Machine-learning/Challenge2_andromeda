# Classificador experimental de gastos sintéticos

## Objetivo e metodologia

Reproduzir as cinco categorias do catálogo a partir do nome do destinatário. Foram feitos dois cenários estratificados (70/15/15): transações de empresas conhecidas e empresas inteiramente inéditas. O pré-processamento TF-IDF é ajustado apenas no treino. Hiperparâmetros são escolhidos na validação; o teste é consultado depois da seleção.

Nomes literais de categoria foram removidos do texto de entrada de 5 empresas; o nome original permanece no CSV.

## Origem e distribuição

CSV: `C:\Users\dvmrn\Repositórios\Challenge2_andromeda\data\synthetic\transacoes_bancarias_10000.csv`; SHA-256: `c58e1a6bd112806013d17e4201e0536d55e760cc79f650aaff14e6c911172cad`. O arquivo tem 10.000 linhas, 500 empresas e nenhum registro descartado.

| Categoria | Transações |
|---|---:|
| alimentação | 2000 |
| gastos_fixos | 2000 |
| lazer | 2000 |
| saúde | 2000 |
| transporte | 2000 |

## Modelos e métricas

TF-IDF por palavras ou caracteres + SGD de regressão logística multinomial, com alpha 0,001 e 0,1; classe majoritária como baseline. Divisão por zero nas métricas recebe 0. A pontuação softmax não é calibrada. scikit-learn não está instalado neste ambiente; a vetorização e o classificador são as implementações NumPy já existentes no projeto.

### known_companies

Partições: {'train': 7000, 'validation': 1500, 'test': 1500}; percentuais: train 70.0%, validation 15.0%, test 15.0%. Empresas por partição: {'train': 500, 'validation': 500, 'test': 500}.

Categorias por partição: {'train': {'alimentação': 1400, 'gastos_fixos': 1400, 'lazer': 1400, 'saúde': 1400, 'transporte': 1400}, 'validation': {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}, 'test': {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}}.

| Modelo | Recursos | alpha | F1 macro val. | Acurácia teste | Precisão macro teste | Recall macro teste | F1 macro teste | F1 ponderado teste | N teste |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| classe_majoritaria | nenhum | — | 0.067 | 0.200 | 0.040 | 0.200 | 0.067 | 0.067 | 1500 |
| tfidf_word_logistic_alpha_0.001 | destinatario | 0.001 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1500 |
| tfidf_word_logistic_alpha_0.1 | destinatario | 0.1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1500 |
| tfidf_char_logistic_alpha_0.001 | destinatario | 0.001 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1500 |
| tfidf_char_logistic_alpha_0.1 | destinatario | 0.1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1500 |
| tfidf_word_logistic_alpha_0.001_plus_amount_time | destinatario, valor_brl, hora, dia_semana, mes | 0.001 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1500 |

Selecionado pela validação: **tfidf_word_logistic_alpha_0.001**. Diferença absoluta no teste contra classe majoritária: {'accuracy': 0.8, 'macro_f1': 0.9333333333333333, 'weighted_f1': 0.9333333333333333}. Recursos adicionais (valor e tempo) mudaram o F1 macro em +0.000 na validação e +0.000 no teste; não foram usados na seleção principal.

Resultados por categoria do modelo selecionado:

| Categoria | Suporte | Precisão | Recall | F1 |
|---|---:|---:|---:|---:|
| alimentação | 300 | 1.000 | 1.000 | 1.000 |
| gastos_fixos | 300 | 1.000 | 1.000 | 1.000 |
| lazer | 300 | 1.000 | 1.000 | 1.000 |
| saúde | 300 | 1.000 | 1.000 | 1.000 |
| transporte | 300 | 1.000 | 1.000 | 1.000 |

Distribuição verdadeira: {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}. Prevista: {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}.

Matriz de confusão do selecionado (linhas = verdade, colunas = previsão):

| Verdade / previsão | alimentação | gastos_fixos | lazer | saúde | transporte |
|---|---:|---:|---:|---:|---:|
| alimentação | 300 | 0 | 0 | 0 | 0 |
| gastos_fixos | 0 | 300 | 0 | 0 | 0 |
| lazer | 0 | 0 | 300 | 0 | 0 |
| saúde | 0 | 0 | 0 | 300 | 0 |
| transporte | 0 | 0 | 0 | 0 | 300 |

Confusões mais frequentes: nenhuma.

### unseen_companies

Partições: {'train': 7000, 'validation': 1500, 'test': 1500}; percentuais: train 70.0%, validation 15.0%, test 15.0%. Empresas por partição: {'train': 350, 'validation': 75, 'test': 75}.

Categorias por partição: {'train': {'alimentação': 1400, 'gastos_fixos': 1400, 'lazer': 1400, 'saúde': 1400, 'transporte': 1400}, 'validation': {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}, 'test': {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}}.

| Modelo | Recursos | alpha | F1 macro val. | Acurácia teste | Precisão macro teste | Recall macro teste | F1 macro teste | F1 ponderado teste | N teste |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| classe_majoritaria | nenhum | — | 0.067 | 0.200 | 0.040 | 0.200 | 0.067 | 0.067 | 1500 |
| tfidf_word_logistic_alpha_0.001 | destinatario | 0.001 | 0.511 | 0.413 | 0.651 | 0.413 | 0.415 | 0.415 | 1500 |
| tfidf_word_logistic_alpha_0.1 | destinatario | 0.1 | 0.414 | 0.413 | 0.667 | 0.413 | 0.420 | 0.420 | 1500 |
| tfidf_char_logistic_alpha_0.001 | destinatario | 0.001 | 0.555 | 0.493 | 0.508 | 0.493 | 0.498 | 0.498 | 1500 |
| tfidf_char_logistic_alpha_0.1 | destinatario | 0.1 | 0.515 | 0.480 | 0.514 | 0.480 | 0.486 | 0.486 | 1500 |
| tfidf_char_logistic_alpha_0.001_plus_amount_time | destinatario, valor_brl, hora, dia_semana, mes | 0.001 | 0.567 | 0.523 | 0.551 | 0.523 | 0.529 | 0.529 | 1500 |

Selecionado pela validação: **tfidf_char_logistic_alpha_0.001**. Diferença absoluta no teste contra classe majoritária: {'accuracy': 0.29333333333333333, 'macro_f1': 0.43155172413793097, 'weighted_f1': 0.43155172413793097}. Recursos adicionais (valor e tempo) mudaram o F1 macro em +0.012 na validação e +0.030 no teste; não foram usados na seleção principal.

Resultados por categoria do modelo selecionado:

| Categoria | Suporte | Precisão | Recall | F1 |
|---|---:|---:|---:|---:|
| alimentação | 300 | 0.467 | 0.467 | 0.467 |
| gastos_fixos | 300 | 0.353 | 0.400 | 0.375 |
| lazer | 300 | 0.471 | 0.533 | 0.500 |
| saúde | 300 | 0.750 | 0.600 | 0.667 |
| transporte | 300 | 0.500 | 0.467 | 0.483 |

Distribuição verdadeira: {'alimentação': 300, 'gastos_fixos': 300, 'lazer': 300, 'saúde': 300, 'transporte': 300}. Prevista: {'alimentação': 300, 'gastos_fixos': 340, 'lazer': 340, 'saúde': 240, 'transporte': 280}.

Matriz de confusão do selecionado (linhas = verdade, colunas = previsão):

| Verdade / previsão | alimentação | gastos_fixos | lazer | saúde | transporte |
|---|---:|---:|---:|---:|---:|
| alimentação | 140 | 40 | 40 | 20 | 60 |
| gastos_fixos | 80 | 120 | 40 | 20 | 40 |
| lazer | 40 | 60 | 160 | 0 | 40 |
| saúde | 0 | 80 | 40 | 180 | 0 |
| transporte | 40 | 40 | 60 | 20 | 140 |

Confusões mais frequentes: saúde → gastos_fixos: 80; gastos_fixos → alimentação: 80; transporte → lazer: 60; lazer → gastos_fixos: 60; alimentação → transporte: 60.

## Análise de erros

Os erros do modelo selecionado em cada teste estão no CSV de erros. Como cada empresa gera 20 transações com o mesmo nome, erros de uma empresa tendem a repetir-se; o número efetivo de destinatários no teste B é 75.

- known_companies: 0 transações incorretas em 0 empresas. Sem erros no teste.
- unseen_companies: 760 transações incorretas em 38 empresas. Exemplos: Cedae (gastos_fixos → alimentação); FGV (gastos_fixos → alimentação); Desktop (gastos_fixos → lazer); Dasa (saúde → gastos_fixos); Smart Fit (gastos_fixos → transporte).

## Comparação com o modelo principal

O modelo principal foi treinado em descrições do Reino Unido, usa rótulos numéricos de outro mapeamento, não cobre Saúde e pode abster-se. Não existe comparação válida de cinco categorias nos mesmos conjuntos; as métricas históricas não são tratadas como melhoria ou piora deste experimento.

## Limitações e próxima etapa

Os dados e valores são sintéticos e os rótulos foram herdados do catálogo. Uma empresa pode originar gastos de finalidades distintas. O cenário de empresas conhecidas é otimista por compartilhar nomes entre partições; o cenário de empresas desconhecidas mede apenas generalização dentro desse catálogo. Coletar dados brasileiros rotulados independentemente e avaliar calibração antes de qualquer uso real. Não implantar este modelo.

## Reprodução

```powershell
python scripts/train_synthetic_expense.py
python -m unittest discover -s tests -v
```
