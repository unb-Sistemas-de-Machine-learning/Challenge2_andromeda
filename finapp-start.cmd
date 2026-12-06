@echo off
cd /d "%~dp0"
set COMPOSE_PARALLEL_LIMIT=1

uv sync --locked
if errorlevel 1 goto failed

uv run --locked python scripts/init_dev_env.py
if errorlevel 1 goto failed

docker compose up -d db minio
if errorlevel 1 goto failed

docker compose -f docker-compose.yml -f docker-compose.backend.yml --profile migrations run --rm --build migrator
if errorlevel 1 goto failed

docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml up -d --build db minio silo-init airflow-init airflow-webserver airflow-scheduler backend frontend mlflow pgadmin
if errorlevel 1 goto failed

echo FinApp iniciado. Abra http://localhost:3000 e entre ou crie sua conta.
echo Airflow: http://localhost:8080
echo MLflow: http://localhost:5000
echo pgAdmin: http://localhost:5050
echo O primeiro inicio pode levar alguns minutos. Consulte os logs se necessario.
pause
exit /b 0

:failed
echo Nao foi possivel iniciar. Verifique Docker Desktop e uv.
pause
exit /b 1