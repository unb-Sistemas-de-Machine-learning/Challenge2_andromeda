
COMPOSE = docker compose \
	-f docker-compose.yml \
	-f docker-compose.backend.yml \
	-f docker-compose.frontend.yml

.PHONY: up down build config ps logs logs-airflow logs-mlflow psql migrate keys \
	test test-python test-integration test-frontend test-dags dags-unpause-classifier

# Sobe toda a infraestrutura e aplicação
up:
	$(COMPOSE) up -d --build

# Para os containers sem apagar os volumes
down:
	$(COMPOSE) down

# Constrói as imagens
build:
	$(COMPOSE) build

# Valida a configuração
config:
	$(COMPOSE) config -q

# Lista os serviços
ps:
	$(COMPOSE) ps

# Logs de todos os serviços
logs:
	$(COMPOSE) logs -f --tail=100

# Logs do Airflow
logs-airflow:
	$(COMPOSE) logs -f --tail=100 airflow-webserver airflow-scheduler

# Logs do MLflow
logs-mlflow:
	$(COMPOSE) logs -f --tail=100 mlflow

# Abre o PostgreSQL
psql:
	$(COMPOSE) exec db sh -lc 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

# Executa as migrações do Alembic
migrate:
	$(COMPOSE) --profile migrations run --rm migrator

# Gera chaves para o ambiente local
keys:
	@printf 'AIRFLOW_FERNET_KEY='
	@docker run --rm --entrypoint python finapp-airflow:2.10.5 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
	@printf 'AIRFLOW_SECRET_KEY='
	@openssl rand -hex 32
	@printf 'JWT_SECRET='
	@openssl rand -hex 32

# Testes unitários e verificação de tipos do frontend, sem serviços externos.
test: test-python test-frontend

test-python:
	uv run --frozen pytest -q tests --ignore=tests/integration

# Requer PostgreSQL e SILO descartáveis e as variáveis TEST_* / S3_*.
test-integration:
	@test -n "$$TEST_ADMIN_URL" || { echo "TEST_ADMIN_URL is required"; exit 1; }
	@test -n "$$TEST_BACKEND_PASSWORD" || { echo "TEST_BACKEND_PASSWORD is required"; exit 1; }
	@test -n "$$TEST_PIPELINE_PASSWORD" || { echo "TEST_PIPELINE_PASSWORD is required"; exit 1; }
	@test -n "$$S3_ENDPOINT_URL" || { echo "S3_ENDPOINT_URL is required"; exit 1; }
	@test -n "$$S3_ACCESS_KEY" || { echo "S3_ACCESS_KEY is required"; exit 1; }
	@test -n "$$S3_SECRET_KEY" || { echo "S3_SECRET_KEY is required"; exit 1; }
	uv run --frozen pytest -q tests/integration

test-frontend:
	cd frontend && npm ci && npm run typecheck

# Requer o airflow-scheduler iniciado com `make up`.
test-dags:
	$(COMPOSE) exec -T airflow-scheduler python /opt/airflow/scripts/validate_airflow_dags.py

# Só necessário em instalações existentes que já tinham silver_to_gold pausada.
dags-unpause-classifier:
	$(COMPOSE) exec airflow-scheduler airflow dags unpause silver_to_gold
