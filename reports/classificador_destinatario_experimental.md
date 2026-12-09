# Classificador experimental por destinatário

> **Histórico, substituído:** esta execução seguiu o mapeamento `CASA_SERVIÇOS → CASA_UTILIDADES` e `LAZER → LAZER_CULTURA` do prompt anterior. Esses nomes alteram a taxonomia da fonte. O treinamento corrigido está em `reports/correcao_rotulos_destinatario.md` e usa outro registro experimental; não use este run para representar `CASA_SERVIÇOS` ou `LAZER`.

Execução em 7 de dezembro de 2026. O treinamento foi concluído pela DAG `train_classifier` do Airflow (`manual__2026-12-07T20:22:42+00:00`) e registrado no MLflow no experimento `finapp-recipient-classification-experimental`, run `a55da88e9a8c4986acd5d3a3725810a2`. O modelo `finapp-recipient-classifier-experimental`, versão **1**, foi carregado novamente pelo URI `models:/finapp-recipient-classifier-experimental/1` e respondeu a uma chamada de inferência. Não houve promoção nem escrita na Gold.

## Dados e contrato

O CSV sintético original tem 15.000 linhas, 700 destinatários distintos e quatro colunas (`destinatario`, `valor_brl`, `data_hora`, `categoria`). O manifesto publicado no SILO está em `datasets/prepared/synthetic/tx_synth_v2/latest.json`, versão `v2-6b92bc4a064a`; SHA-256 do CSV fonte: `e047262e69ffa4600668c44b8d4feb92ed9c78420cad92ea7a6030e3ebd99ae4`. Os hashes dos três arquivos preparados foram conferidos antes do treino. A preparação não foi repetida porque fonte e mapeamento publicados já correspondiam à versão atual.

O mapeamento conserva as sete classes: `ALIMENTACAO`, `TRANSPORTE`, `CASA_UTILIDADES`, `LAZER_CULTURA`, `EDUCACAO`, `SAUDE` e `OUTRAS_DESPESAS`. `CASA_SERVIÇOS` vira `CASA_UTILIDADES`; `LAZER` vira `LAZER_CULTURA`. O mapeamento e as categorias originais constam no manifesto. A entrada do pipeline registrado contém apenas `description_norm`, derivada do argumento público `destinatario: str`. Valor, data, hora, ID e categoria não entram nos atributos. O TF-IDF é ajustado separadamente em cada fold de treino, usando destinatários únicos para as frequências dos termos.

| Partição | Transações | Destinatários |
| --- | ---: | ---: |
| Treino | 10.494 | 490 |
| Validação preparada | 2.250 | 105 |
| Teste exploratório | 2.256 | 105 |

Treino e validação preparados foram reunidos para seleção com `StratifiedGroupKFold(5)`, seed 42, com grupos definidos pelo nome normalizado. Nenhum destinatário exato cruza partições ou folds. Após a seleção, o modelo final foi ajustado nesses 595 destinatários e avaliado uma vez nos 105 destinatários do teste. Esse teste já tinha sido inspecionado anteriormente; suas métricas são exploratórias e não representam validação externa independente.

## Comparação de candidatos

Métrica principal: macro-F1 por destinatário, média de cinco folds; desvio padrão entre folds na coluna seguinte. A regra de escolha usa candidatos a até um erro padrão do melhor e, entre eles, prioriza menor variabilidade e representação mais simples. O tempo é a soma de ajuste e previsão nos cinco folds, medido no contêiner Airflow.

| Candidato | Macro-F1 por destinatário | Desvio | Tempo (s) |
| --- | ---: | ---: | ---: |
| LogReg palavras + caracteres C=0,3 | 0,530 | 0,041 | 17,55 |
| LogReg combinado balanceado C=1 | 0,527 | 0,039 | 23,93 |
| LogReg combinado C=1 | 0,526 | 0,040 | 22,59 |
| **SGD combinado alpha=1e-4 (escolhido)** | **0,522** | **0,037** | **1,46** |
| LogReg combinado C=10 | 0,516 | 0,038 | 24,98 |
| LogReg caracteres 2–4 C=1 | 0,515 | 0,048 | 23,52 |
| LogReg caracteres 3–5 C=1 | 0,511 | 0,040 | 21,75 |
| ComplementNB combinado alpha=0,1 | 0,472 | 0,032 | 1,10 |
| ComplementNB caracteres 2–4 alpha=0,1 | 0,469 | 0,037 | 0,89 |
| LogReg palavras C=1 | 0,374 | 0,025 | 0,85 |
| Classe majoritária | 0,027 | 0,003 | 0,02 |

## Holdout sintético exploratório

Por **destinatário**: acurácia 0,562; precisão macro 0,605; recall macro 0,562; macro-F1 0,567; F1 ponderado 0,567. Por transação: acurácia 0,563; precisão macro 0,606; recall macro 0,564; macro-F1 0,569; F1 ponderado 0,569. As transações repetidas do mesmo destinatário não constituem observações independentes para incerteza.

| Categoria | Precisão | Recall | F1 | Destinatários |
| --- | ---: | ---: | ---: | ---: |
| ALIMENTACAO | 0,438 | 0,467 | 0,452 | 15 |
| CASA_UTILIDADES | 0,714 | 0,667 | 0,690 | 15 |
| EDUCACAO | 0,647 | 0,733 | 0,688 | 15 |
| LAZER_CULTURA | 0,450 | 0,600 | 0,514 | 15 |
| OUTRAS_DESPESAS | 0,412 | 0,467 | 0,438 | 15 |
| SAUDE | 1,000 | 0,467 | 0,636 | 15 |
| TRANSPORTE | 0,571 | 0,533 | 0,552 | 15 |

Houve 46 destinatários com previsão incorreta entre 105. Exemplos: `KFC` foi classificado como `OUTRAS_DESPESAS`, `Bio Ritmo` como `TRANSPORTE`, `Wizard` como `TRANSPORTE`, `Amazon Music` como `OUTRAS_DESPESAS`, `Tok&Stok` como `LAZER_CULTURA`, `Fleury` como `LAZER_CULTURA` e `Qatar Airways` como `ALIMENTACAO`. Há nomes curtos ou pouco descritivos (`KFC`, `CDPI`, `Avis`) e marcas cuja categoria não está explícita no texto; isso é uma hipótese sobre a causa, não um diagnóstico causal medido. A matriz de confusão, todas as previsões e os relatórios por classe estão nos artefatos do run.

O ajuste final levou 0,351 s. A previsão em lote das 2.256 linhas levou 0,032 s (0,014 ms por linha); 200 chamadas individuais à função de inferência levaram em média 1,45 ms cada no mesmo contêiner. O diretório do modelo registrado mede 132.310 bytes, incluindo `model.pkl` (129.958 bytes) e metadados. São tempos locais observados, sem garantia de latência em produção.

## Limitações e revisão

`CASA_SERVIÇOS` contém contas domésticas, telecomunicações e academias. Na fonte, 12 destinatários ligados a academias correspondem a **259 transações** das 2.143 dessa categoria e recebem o rótulo `CASA_UTILIDADES`. Isso afeta a interpretação da classe e possivelmente as métricas; não foi recategorizado para favorecer o modelo.

O agrupamento impede vazamento por nome exato, mas existem nomes de uma mesma marca em partições diferentes: `Enel Rio`/`Enel São Paulo` no treino e `Enel Ceará` no teste; `CPFL Paulista`/`CPFL Santa Cruz` no treino e `CPFL Piratininga` na validação; nomes `Energisa` aparecem nas três partições. Podem representar entidades regionais distintas ou aliases de uma mesma família. A generalização para marcas totalmente novas pode ser pior que a métrica apresentada; um teste futuro por família de marca deve resolver essa incerteza antes de qualquer uso operacional.

Não há calibração dos scores nem limiar de aceitação validado. A função `suggest_category` devolve `requer_revisao: true` para toda sugestão; entrada vazia recebe `categoria: null`. Nomes desconhecidos, genéricos ou truncados ainda podem receber uma categoria, sempre marcada para revisão. Não foi estimada cobertura de previsões aceitas porque nenhuma previsão é aceita automaticamente. O CSV é inteiramente sintético, gerado de um catálogo de nomes e com rótulos impostos; estes números não medem desempenho em transações brasileiras reais.

## Reprodução

No repositório, com os serviços Docker em execução:

```powershell
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-import-errors
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags trigger train_classifier
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-runs -d train_classifier
```

O manifesto e os splits estão no bucket `datasets` do SILO em `prepared/synthetic/tx_synth_v2/`; o run e seus artefatos estão no MLflow em `http://localhost:5000`, run ID acima. Para carregar o registro no ambiente Airflow:

```python
import mlflow
from finapp_common.ml.inference import suggest_category

model = mlflow.sklearn.load_model("models:/finapp-recipient-classifier-experimental/1")
print(suggest_category("Smart Fit", model, "1"))
```

Foram executados 8 testes de modelagem/inferência e 3 testes do dataset no contêiner Airflow, todos com sucesso. Eles cobrem isolamento por destinatário, mapeamento das sete classes, reprodutibilidade das divisões, contrato sem valor/data/hora, serialização e entradas válidas/vazias. O código executado está em `airflow/dags/train_classifier.py`, `shared/finapp_common/ml/modeling.py` e `shared/finapp_common/ml/inference.py`.
