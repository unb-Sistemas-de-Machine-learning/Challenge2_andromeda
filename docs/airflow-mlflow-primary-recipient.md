# Classificador principal de destinatários

O usuário selecionou o candidato sintético + CNPJ + INEP PE como modelo principal. A DAG `promote_inep_pe_recipient` registra o artefato já avaliado em `finapp-recipient-primary` e move o alias `champion` somente depois de verificar que a versão recarregada reproduz as previsões do candidato local. O identificador estável para inferência é `models:/finapp-recipient-primary@champion`; `finapp_common.ml.inference.load_primary_model()` usa esse identificador.

No extrato real rotulado, o macro-F1 das seis categorias presentes foi **0,4621** e a acurácia **0,4138**. No teste sintético de sete categorias, o macro-F1 foi **0,5499** e a acurácia **0,5524**. A seleção prioriza o macro-F1 real por decisão explícita do usuário. Os rótulos reais são exploratórios, o extrato já foi inspecionado e a categoria `EDUCACAO` não tem exemplos no teste real.

O run de avaliação de origem é `933e76393e7940c0a83bfbc4962b0fe5`. Seu registro histórico permanece preservado. A DAG de promoção grava somente métricas e JSON agregados no MLflow, sem nomes de destinatários do extrato. O modelo anterior continua disponível no registro.

Em 8 de dezembro de 2026, a execução `manual__2026-12-08T03:09:27+00:00` da DAG terminou em `success`. O run de promoção é `bb2aef8cbbe2400ea4f72b28e743a197`, versão **1** de `finapp-recipient-primary`. O alias `champion` foi verificado e o carregamento pelo alias previu `ALIMENTACAO` para `Pizzaria Central`, com revisão obrigatória.

O projeto ainda não possui DAG `silver_to_gold` que consuma o modelo para classificar transações da aplicação. O alias e o carregador compartilhado definem qual modelo essa integração deverá usar.

Para verificar a seleção no contêiner Airflow:

```powershell
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-runs -d promote_inep_pe_recipient
docker compose -f docker-compose.yml exec -T airflow-scheduler python -c "from mlflow.tracking import MlflowClient; v=MlflowClient().get_model_version_by_alias('finapp-recipient-primary','champion'); print(v.name, v.version, v.run_id)"
```
