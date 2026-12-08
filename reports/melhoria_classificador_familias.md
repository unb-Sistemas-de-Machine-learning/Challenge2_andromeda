# Experimentos para melhorar a classificação por destinatário

Execução de 7 de dezembro de 2026. Todos os resultados abaixo são de dados **sintéticos** e usam apenas `destinatario: str` na inferência. Os sete rótulos originais foram preservados, inclusive `CASA_SERVIÇOS` e `LAZER`. Nenhum modelo foi promovido ou ligado à classificação da aplicação; nada foi gravado na Gold.

## Dados e avaliação

Dataset SILO: `datasets/prepared/synthetic/tx_synth_v3/latest.json`, versão `v3-7e3c17df7421`, SHA-256 do CSV fonte `e047262e69ffa4600668c44b8d4feb92ed9c78420cad92ea7a6030e3ebd99ae4`. Os hashes dos splits foram validados antes da avaliação. O CSV original contém 15.000 transações e 700 destinatários únicos, com 100 por classe. Os 595 destinatários dos splits de treino e validação foram usados no desenvolvimento, 85 por classe. As 105 entidades do antigo teste não foram usadas para escolher candidatos nem tiveram suas métricas apresentadas como teste cego.

O manifesto de famílias, com regra, seed 42, versão da fonte e mapeamento de cada nome, está em `datasets/prepared/synthetic/tx_synth_v3/family-groups/9a5f37e63f72a9b5ec99b163d135109c89af5cfd34dbabb64f34dc21556af4fd.json`. Os 700 nomes formaram 656 famílias; no desenvolvimento, 595 nomes formaram 564 famílias. Dezesseis famílias de marca agruparam 60 nomes. Exemplos: Enel, CPFL, Energisa, Equatorial, Neoenergia, Unimed, Apple, Amazon, Claro e Vivo. A regra usa apenas o texto do nome, nunca o rótulo ou o resultado do modelo.

Termos genéricos ou ambíguos como `Hospital` (20 nomes), `Universidade` (16), `Águas` (8), `PUC` (7), `SAAE` (6), `DAE` (3) e `DMAE` (2) foram mantidos separados. Similaridade textual isolada gera falsos pares, como `SENAI São Paulo` e `Senac São Paulo`; não houve fusão automática. Algumas dessas entidades separadas ainda podem compartilhar uma organização, deixando risco residual de similaridade entre folds. Cinco famílias de marca contêm rótulos diferentes entre seus produtos ou serviços: Vivo, Apple, Amazon, Claro e Azul. Isso não é conflito de rótulo de um mesmo destinatário; nenhum nome exato tinha rótulos conflitantes. Essas famílias permanecem juntas nos folds para evitar que a marca apareça nos dois lados.

Foram fixados cinco folds `StratifiedGroupKFold` por família. Cada candidato treinou e previu os mesmos 595 nomes nos mesmos folds. TF-IDF foi ajustado apenas nos nomes do treino de cada fold. O encoder semântico era pré-treinado e congelado; só o classificador sobre seus vetores foi ajustado em cada treino. A métrica principal foi macro-F1 por destinatário, com média e desvio padrão entre folds. A escolha usou a maior média menos um erro padrão, sem consultar o antigo holdout.

## Candidatos medidos

| Representação e classificador | Macro-F1 médio | Desvio entre folds |
| --- | ---: | ---: |
| Classe majoritária | 0,027 | 0,002 |
| TF-IDF caracteres 2–4 + LogReg C=1, configuração anterior treinada com nomes únicos | 0,487 | 0,035 |
| TF-IDF combinado + LogReg C=0,3 | 0,478 | 0,041 |
| TF-IDF caracteres 2–4 + SVM C=0,3 | 0,492 | 0,047 |
| TF-IDF caracteres 2–4 + SVM C=1 | 0,492 | 0,041 |
| TF-IDF caracteres 2–4 + SVM C=3 | 0,491 | 0,036 |
| TF-IDF caracteres 3–5 + SVM C=1 | 0,484 | 0,043 |
| TF-IDF caracteres 2–4, `min_df=1` + SVM C=1 | 0,509 | 0,033 |
| **TF-IDF combinado, `min_df=1` + SVM C=1** | **0,522** | **0,039** |
| Embeddings multilíngues congelados + LogReg C=1 | 0,496 | 0,041 |
| Embeddings multilíngues congelados + LogReg C=10 | 0,468 | 0,023 |
| Embeddings multilíngues congelados + SVM C=1 | 0,482 | 0,005 |
| Embeddings multilíngues congelados + 5 vizinhos | 0,461 | 0,027 |

Encoder usado: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, revisão `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, vetores de 384 dimensões. Os pacotes CPU foram instalados em diretórios temporários do contêiner apenas para este experimento; o encoder não entrou no modelo registrado. Todos os candidatos e seus resultados por fold, classe, matriz de confusão e erros têm runs próprios no experimento MLflow `finapp-recipient-family-evaluation`. O resumo dos embeddings está em `datasets/prepared/synthetic/tx_synth_v3/family-groups/9a5f37e63f72a9b5ec99b163d135109c89af5cfd34dbabb64f34dc21556af4fd-embeddings.json`.

A configuração anterior, **retreinada com um nome por destinatário**, marcou 0,487 nos novos folds. O escolhido marcou 0,522, diferença de **+0,035** nos mesmos folds, com diferenças positivas nos cinco: +0,044, +0,037, +0,071, +0,008 e +0,012. Essa comparação controlou os dados por destinatário, mas não reproduziu o peso das transações repetidas usado no treino original. A reprodução exata dessa receita está na verificação adicional abaixo. O 0,502 da avaliação histórica usou outra divisão e não foi usado para esta comparação.

## Verificação posterior das versões registradas

Após questionamento sobre o ganho, as versões **registradas** foram carregadas e comparadas nos mesmos 105 destinatários do holdout sintético já inspecionado. O modelo antigo `finapp-recipient-source-labels-experimental/1` marcou macro-F1 **0,535** e acurácia **0,533**; o novo `finapp-recipient-family-experimental/1` marcou macro-F1 **0,571** e acurácia **0,571**. A diferença pareada de macro-F1 foi **+0,037**. Os dois acertaram 55 nomes, o antigo acertou sozinho 1, o novo acertou sozinho 5 e ambos erraram 44. Nas 92 entidades desse holdout cujas famílias não aparecem no desenvolvimento, os macro-F1 foram 0,464 e 0,500, respectivamente.

Uma reamostragem pareada de 500 vezes por família, com seed 42, deu intervalo descritivo de 95% para a diferença de macro-F1 de **−0,007 a +0,082**. O intervalo inclui zero. O holdout já era conhecido, contém só 105 destinatários e não é um teste externo cego; portanto, o valor pontual favorece o novo modelo, mas a melhora fora desses dados permanece incerta.

Também foi reproduzida a receita do modelo antigo, ajustando os folds com **todas as transações repetidas** dos nomes de treino e avaliando uma vez por destinatário. Nos mesmos cinco folds por família, ela marcou macro-F1 médio **0,481** (folds: 0,527; 0,474; 0,446; 0,533; 0,427), contra **0,522** do novo modelo. Essa reprodução é uma comparação mais fiel do método de treino antigo. O script está em `scripts/verify_recipient_improvement.py`; o run de auditoria no MLflow é `ee33b0b0d79b4a9c85a9272664f87082` e inclui o JSON `verification/paired_comparison.json`.

## Hipóteses, erros e decisões

Na primeira rodada, o melhor candidato local tinha 82,5% de erro entre os nomes de até cinco caracteres; o grupo `OUTRAS_DESPESAS` concentrava 62 erros fora do fold. A hipótese de preservar n-gramas raros em nomes curtos levou ao teste `min_df=1`: o SVM de caracteres subiu de aproximadamente 0,492 para 0,509. A hipótese seguinte foi combinar palavras e caracteres para nomes menos informativos; o SVM combinado chegou a 0,522 e foi escolhido.

F1 fora dos folds por categoria para o escolhido: `ALIMENTACAO` 0,468; `CASA_SERVIÇOS` 0,598; `EDUCACAO` 0,580; `LAZER` 0,521; `OUTRAS_DESPESAS` 0,273; `SAUDE` 0,703; `TRANSPORTE` 0,509. O macro-F1 agregado das previsões fora dos folds foi 0,522; acurácia 0,523, precisão macro 0,523, recall macro 0,523 e F1 ponderado 0,522. Os F1 de cada fold foram 0,537, 0,534, 0,544, 0,549 e 0,445. O quinto fold mostra variação relevante.

Exemplos de erros fora dos folds: `99` e `1001` (`TRANSPORTE`) foram previstos como `OUTRAS_DESPESAS`; `Academia Gaviões` (`CASA_SERVIÇOS`) como `TRANSPORTE`; `Adidas`, `AliExpress` e `Amaro` (`OUTRAS_DESPESAS`) como outras classes; `Alura` (`EDUCACAO`) como `OUTRAS_DESPESAS`. A classe `OUTRAS_DESPESAS` reúne negócios sem semântica uniforme, o que é uma hipótese para parte dos erros, não uma causa comprovada. Não houve alteração de rótulos para elevar as métricas.

## Nomes conhecidos e híbrido

Uma tabela construída com a primeira ocorrência de cada um dos 595 nomes de desenvolvimento cobriu e acertou as 12.151 ocorrências restantes: cobertura 100% e acerto 100%. **Todas repetem exatamente os nomes sintéticos**, logo esse teste mede memorização de nomes conhecidos. Não havia aliases independentes reservados; não há evidência de que a tabela reconhecerá descrições reais de fatura. Para famílias novas, a parte classificadora do híbrido tem o mesmo desempenho do SVM selecionado (macro-F1 0,522 nos folds sem famílias compartilhadas).

A acurácia fora dos folds para famílias novas foi 0,523. Se uma mistura hipotética contivesse 25%, 50% ou 75% de nomes já conhecidos exatamente, a acurácia aritmética esperada seria aproximadamente 0,642, 0,761 ou 0,881, respectivamente. Essas proporções são cenários ilustrativos; a proporção real em produção é desconhecida, e esses valores não são estimativas operacionais.

Não foi ajustado limiar de aceitação nem calibrado score. A função de inferência marca toda categoria sugerida com `requer_revisao: true`; entrada vazia devolve `categoria: null`. Um nome desconhecido ainda pode receber sugestão, sempre para revisão.

## Artefato, verificação e limites

O modelo híbrido foi registrado no MLflow como `finapp-recipient-family-experimental`, versão **1**, run `a914002e2fcb4876930d9188b5de8652`. Ele foi carregado pelo URI de registro e testado com `Smart Fit`, `BRK`, `Xyz 123` e entrada vazia, usando somente o destinatário. Ajuste final: 0,052 s; inferência individual média de 100 chamadas: 3,16 ms; diretório do artefato: 637.478 bytes. Esses são tempos locais. Resultados e manifesto também estão em `datasets/prepared/synthetic/tx_synth_v3/family-groups/9a5f37e63f72a9b5ec99b163d135109c89af5cfd34dbabb64f34dc21556af4fd-results.json`.

As DAGs `improve_recipient_classifier` e `improve_recipient_embeddings` terminaram em `success`; 16 testes de modelagem, preparação, isolamento por família e inferência passaram. O conjunto antigo de teste já foi inspecionado, e **não havia teste verdadeiramente cego**. Portanto, não foi feita uma alegação de ganho externo. O catálogo operacional possui categorias diferentes das sete da fonte; o modelo continua isolado. Para avançar, são necessários destinatários e aliases reais rotulados, separados por família, sobretudo para `OUTRAS_DESPESAS` e nomes curtos, além de um teste novo mantido cego até a escolha do método.

## Reprodução

Com Docker ativo, o dataset v3 publicado e o contêiner Airflow atual:

```powershell
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags reserialize
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags trigger improve_recipient_classifier
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-runs -d improve_recipient_classifier
```

Para repetir o candidato opcional de embeddings em um contêiner Airflow novo, instale nele as dependências CPU isoladas antes de disparar a segunda DAG:

```powershell
docker compose -f docker-compose.yml exec -T airflow-scheduler python -m pip install --target /tmp/recipient-embedding-deps --no-deps 'torch==2.5.1+cpu' --index-url https://download.pytorch.org/whl/cpu
docker compose -f docker-compose.yml exec -T airflow-scheduler python -m pip install --target /tmp/recipient-embedding-pkgs --no-deps 'sympy==1.13.1' 'mpmath==1.3.0' 'networkx==3.4.2' 'safetensors==0.5.2' 'tokenizers==0.21.0' 'huggingface-hub==0.28.1' 'transformers==4.48.3' 'sentence-transformers==3.4.1' 'tqdm==4.67.1' 'regex==2024.11.6' 'sentencepiece==0.2.0'
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags trigger improve_recipient_embeddings
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-runs -d improve_recipient_embeddings
```

Os scripts executados estão em `shared/finapp_common/ml/improvement.py`, `shared/finapp_common/ml/embedding_experiment.py` e nas duas DAGs correspondentes. O modelo de embeddings é baixado na revisão fixada pelo repositório remoto e seus pesos ficam no cache temporário do contêiner; a avaliação só é reproduzível enquanto houver acesso a essa revisão. O pipeline registrado usa apenas dependências da imagem Airflow atual.

Para repetir a comparação pareada das duas versões registradas, copie `scripts/verify_recipient_improvement.py` para o contêiner Airflow e execute `python -u` nesse arquivo. O script valida os hashes dos dados pelo manifesto, reproduz a receita anterior nos folds por família e registra os resultados no MLflow.
