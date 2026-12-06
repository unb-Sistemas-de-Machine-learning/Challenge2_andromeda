
COMPOSE = docker compose \
	-f docker-compose.yml \
	-f docker-compose.backend.yml \
	-f docker-compose.frontend.yml

.PHONY: up down build config ps logs logs-airflow logs-mlflow psql migrate keys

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
	$(COMPOSE) --profile migrations run --rm migrator upgrade

# Gera chaves para o ambiente local
keys:
	@printf 'AIRFLOW_FERNET_KEY='
	@docker run --rm --entrypoint python finapp-airflow:2.10.5 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
	@printf 'AIRFLOW_SECRET_KEY='
	@openssl rand -hex 32
	@printf 'JWT_SECRET='
	@openssl rand -hex 32
