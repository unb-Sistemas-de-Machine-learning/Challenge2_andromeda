
#!/usr/bin/env bash

set -Eeuo pipefail

# Verifica se as variáveis necessárias foram definidas
: "${POSTGRES_DB:?POSTGRES_DB não definido}"
: "${POSTGRES_USER:?POSTGRES_USER não definido}"
: "${AIRFLOW_DB_PASSWORD:?AIRFLOW_DB_PASSWORD não definido}"
: "${MLFLOW_DB_PASSWORD:?MLFLOW_DB_PASSWORD não definido}"
: "${BACKEND_DB_PASSWORD:?BACKEND_DB_PASSWORD não definido}"
: "${PIPELINE_DB_PASSWORD:?PIPELINE_DB_PASSWORD não definido}"

echo "Criando roles, databases e schemas..."

psql \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    -v ON_ERROR_STOP=1 \
    -v POSTGRES_DB="$POSTGRES_DB" \
    -v POSTGRES_USER="$POSTGRES_USER" \
    -v AIRFLOW_DB_PASSWORD="$AIRFLOW_DB_PASSWORD" \
    -v MLFLOW_DB_PASSWORD="$MLFLOW_DB_PASSWORD" \
    -v BACKEND_DB_PASSWORD="$BACKEND_DB_PASSWORD" \
    -v PIPELINE_DB_PASSWORD="$PIPELINE_DB_PASSWORD" <<'SQL'

-- ==========================================
-- 1. ROLES E DATABASES DAS FERRAMENTAS
-- ==========================================

CREATE ROLE airflow
    LOGIN PASSWORD :'AIRFLOW_DB_PASSWORD';

CREATE DATABASE airflow OWNER airflow;

CREATE ROLE mlflow
    LOGIN PASSWORD :'MLFLOW_DB_PASSWORD';

CREATE DATABASE mlflow OWNER mlflow;


-- ==========================================
-- 2. ROLES DA APLICAÇÃO
-- ==========================================

CREATE ROLE backend_app
    LOGIN PASSWORD :'BACKEND_DB_PASSWORD';

CREATE ROLE pipeline
    LOGIN PASSWORD :'PIPELINE_DB_PASSWORD';

GRANT CONNECT ON DATABASE :"POSTGRES_DB"
    TO backend_app, pipeline;


-- ==========================================
-- 3. SCHEMAS DO DATABASE FINAPP
-- ==========================================

CREATE SCHEMA ops;
CREATE SCHEMA silver;
CREATE SCHEMA gold;

GRANT USAGE ON SCHEMA ops, silver, gold
    TO backend_app, pipeline;


-- ==========================================
-- 4. PERMISSÕES DO BACKEND
-- ==========================================

-- Backend pode ler e escrever em ops.
ALTER DEFAULT PRIVILEGES
    FOR ROLE :"POSTGRES_USER"
    IN SCHEMA ops
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO backend_app;

-- Backend só pode consultar silver e gold.
ALTER DEFAULT PRIVILEGES
    FOR ROLE :"POSTGRES_USER"
    IN SCHEMA silver, gold
    GRANT SELECT ON TABLES TO backend_app;


-- ==========================================
-- 5. PERMISSÕES DO PIPELINE (AIRFLOW)
-- ==========================================

-- Pipeline pode ler, inserir, atualizar e excluir em silver e gold.
ALTER DEFAULT PRIVILEGES
    FOR ROLE :"POSTGRES_USER"
    IN SCHEMA silver, gold
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO pipeline;

-- Pipeline só pode consultar ops.
ALTER DEFAULT PRIVILEGES
    FOR ROLE :"POSTGRES_USER"
    IN SCHEMA ops
    GRANT SELECT ON TABLES TO pipeline;


-- ==========================================
-- 6. PERMISSÕES DE SEQUENCES
-- ==========================================

ALTER DEFAULT PRIVILEGES
    FOR ROLE :"POSTGRES_USER"
    GRANT USAGE, SELECT ON SEQUENCES TO backend_app, pipeline;

SQL

echo "Roles, databases e schemas criados com sucesso."
