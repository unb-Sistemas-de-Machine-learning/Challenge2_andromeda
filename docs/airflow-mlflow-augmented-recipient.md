# Modelo sintético + CNPJ no Airflow e MLflow

Este documento registra o estado do candidato em 7 de dezembro de 2026. A seleção posterior do modelo principal com INEP PE está em `docs/airflow-mlflow-primary-recipient.md`.

O modelo candidato `models/recipient_synthetic_plus_cnpj/model.joblib` foi registrado no MLflow por meio da DAG `register_augmented_recipient`. O Airflow monta `models/` somente para leitura. A DAG valida os metadados, registra parâmetros e métricas exploratórias, publica o modelo como `finapp-recipient-synthetic-cnpj-candidate` e recarrega a versão para verificar a inferência. Nenhuma versão anterior foi removida ou promovida e o classificador padrão da aplicação não foi alterado.

Em 7 de dezembro de 2026, a execução `manual__2026-12-07T23:21:48+00:00` terminou em `success`. O run MLflow é `46a86b5d8bb74967b1da1149e82dadf7`, versão registrada **1**. O recarregamento por `models:/finapp-recipient-synthetic-cnpj-candidate/1` previu `ALIMENTACAO` para `Pizzaria Central` com `requer_revisao: true`.

As métricas registradas com o run são exploratórias: no mesmo extrato real de 232 lançamentos, a acurácia do treino anterior reproduzido foi 0,3405 e a do candidato combinado 0,4440; macro-F1 das seis classes presentes foi 0,3061 e 0,3427. O extrato já havia sido inspecionado e não serve como teste cego para futuras escolhas. Os dados privados e as previsões permanecem em `dadossensiveis/`, fora do Git e do contêiner Airflow.

## Comandos executados

```powershell
docker compose -f docker-compose.yml up -d airflow-scheduler airflow-webserver
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-import-errors
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags trigger register_augmented_recipient
docker compose -f docker-compose.yml exec -T airflow-scheduler airflow dags list-runs -d register_augmented_recipient
```

Para reproduzir o treino local antes do registro:

```powershell
$env:PYTHONPATH = 'shared;.'
.venv/Scripts/python.exe scripts/train_augmented_recipient.py
.venv/Scripts/python.exe scripts/predict_augmented_recipient.py 'Pizzaria Central'
```
