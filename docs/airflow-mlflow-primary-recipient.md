# Classificador principal de destinatários

O usuário selecionou o candidato sintético + CNPJ + INEP PE como modelo principal. A DAG `promote_inep_pe_recipient` registra o artefato já avaliado em `finapp-recipient-primary` e move o alias `champion` somente depois de verificar que a versão recarregada reproduz as previsões do candidato local. O identificador estável para inferência é `models:/finapp-recipient-primary@champion`; `finapp_common.ml.inference.load_primary_model()` usa esse identificador.

No extrato real rotulado, o macro-F1 das seis categorias presentes foi **0,4621** e a acurácia **0,4138**. No teste sintético de sete categorias, o macro-F1 foi **0,5499** e a acurácia **0,5524**. A seleção prioriza o macro-F1 real por decisão explícita do usuário. Os rótulos reais são exploratórios, o extrato já foi inspecionado e a categoria `EDUCACAO` não tem exemplos no teste real.

O run de avaliação de origem é `933e76393e7940c0a83bfbc4962b0fe5`. Seu registro histórico permanece preservado. A DAG de promoção grava somente métricas e JSON agregados no MLflow, sem nomes de destinatários do extrato. O modelo anterior continua disponível no registro.

Em 8 de dezembro de 2026, a execução `manual__2026-12-08T03:09:27+00:00` da DAG terminou em `success`. O run de promoção é `bb2aef8cbbe2400ea4f72b28e743a197`, versão **1** de `finapp-recipient-primary`. O alias `champion` foi verificado e o carregamento pelo alias previu `ALIMENTACAO` para `Pizzaria Central`, com revisão obrigatória.

A DAG `silver_to_gold` consome o evento Silver v2 e resolve o alias `champion` para uma versão fixa do MLflow em cada execução. Após separar ganhos e despesas pelo valor, executa o PII-BR local para identificar destinatários pessoa física. Ganhos recebem `GANHOS`; despesas de pessoas físicas são persistidas com categoria `NULL` e vínculo em `ops.person_counterparties`/`ops.transaction_counterparties`; as demais despesas passam pelo classificador de sete categorias com a coluna `description_norm`. A versão gravada na Gold combina a versão concreta do classificador, o SHA-256 dos pesos PII-BR e a versão da regra de roteamento.

O Airflow monta `models/` em `/opt/airflow/candidate-models`. Os quatro arquivos do PII-BR ficam em `models/pii_br/`: `PII-BR.safetensors`, `config.json`, `tokenizer.json` e `tokenizer_config.json`. O arquivo de pesos está configurado para Git LFS ao ser adicionado ao Git, sem regra de ignore. A configuração oficial `config.json` foi obtida da revisão `42f9202e1431c0daf8f1a8e7ab98db9097a3c280` de `brennocm/PII-BR`. O modelo de despesas continua no MLflow, indicado por `FINAPP_CLASSIFIER_MODEL_URI`, cujo padrão é `models:/finapp-recipient-primary@champion`.

O valor zero é rejeitado na validação Silver, pois não pertence a ganhos nem despesas. A regra de pessoa física exige entidade `NOME` que cubra nome e sobrenome; primeiro nome isolado e razão social são tratados como não pessoa física. A API distingue despesa de pessoa física sem categoria de transação pendente pelo campo `classified`.

O PDF real de abril de 2026 foi testado com a DAG `silver_to_gold` em banco descartável: 46 transações, 5 ganhos, 41 despesas e 15 vínculos de pessoa física. O usuário conferiu e aprovou as 15 identificações. Uma segunda execução da DAG no mesmo banco manteve 46 previsões Gold, sem duplicatas. O arquivo de revisão por transação permanece somente em `dadossensiveis/revisao_pii_abril_2026.csv`.

Para verificar a seleção no contêiner Airflow:

```powershell
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-runs -d promote_inep_pe_recipient
docker compose -f docker-compose.yml exec -T airflow-scheduler python -c "from mlflow.tracking import MlflowClient; v=MlflowClient().get_model_version_by_alias('finapp-recipient-primary','champion'); print(v.name, v.version, v.run_id)"
```
