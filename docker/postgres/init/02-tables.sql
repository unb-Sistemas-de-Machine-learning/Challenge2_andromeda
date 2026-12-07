
-- ==========================================================
-- FINAPP - ESTRUTURA INICIAL DO BANCO
-- Executado como POSTGRES_USER no database finapp
-- ==========================================================


-- ==========================================================
-- 1. SCHEMA OPS
-- Dados operacionais: responsabilidade do Backend
-- ==========================================================

CREATE TABLE ops.users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    consent_training BOOLEAN NOT NULL DEFAULT FALSE,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE ops.profiles (
    user_id UUID PRIMARY KEY
        REFERENCES ops.users(user_id) ON DELETE CASCADE,
    data JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE ops.imports (
    import_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL
        REFERENCES ops.users(user_id) ON DELETE CASCADE,
    source TEXT NOT NULL
        CHECK (source IN ('csv', 'ofx', 'open_finance')),
    file_sha256 TEXT NOT NULL,
    bronze_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received'
        CHECK (
            status IN (
                'received',
                'validated',
                'processing',
                'classified',
                'done',
                'failed',
                'rejected'
            )
        ),
    error_code TEXT,
    rows_total INTEGER,
    rows_inserted INTEGER,
    rows_duplicate INTEGER,
    rows_invalid INTEGER,
    period_start DATE,
    period_end DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (user_id, file_sha256)
);


CREATE TABLE ops.category_corrections (
    correction_id BIGSERIAL PRIMARY KEY,
    transaction_id UUID NOT NULL,
    user_id UUID NOT NULL
        REFERENCES ops.users(user_id) ON DELETE CASCADE,
    old_category TEXT,
    new_category TEXT NOT NULL,
    model_version TEXT,
    corrected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_category_corrections_transaction
    ON ops.category_corrections (transaction_id, corrected_at DESC);


CREATE TABLE ops.alert_state (
    alert_id UUID PRIMARY KEY,
    user_id UUID NOT NULL
        REFERENCES ops.users(user_id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'expected', 'resolved')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================================
-- 2. SCHEMA SILVER
-- Transações padronizadas: responsabilidade do Airflow
-- ==========================================================

CREATE TABLE silver.transactions (
    transaction_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    import_id UUID NOT NULL,
    user_id UUID NOT NULL,
    tx_date DATE NOT NULL,
    description_norm TEXT NOT NULL,
    amount NUMERIC(14,2) NOT NULL,
    tx_hash TEXT NOT NULL,
    occurrence INTEGER NOT NULL DEFAULT 1,

    UNIQUE (user_id, tx_hash, occurrence)
);

CREATE INDEX idx_silver_transactions_user_date
    ON silver.transactions (user_id, tx_date);

CREATE INDEX idx_silver_transactions_import
    ON silver.transactions (import_id);


-- ==========================================================
-- 3. SCHEMA GOLD
-- Resultados do pipeline: responsabilidade do Airflow
-- ==========================================================

CREATE TABLE gold.transaction_category (
    prediction_id BIGSERIAL PRIMARY KEY,
    transaction_id UUID NOT NULL,
    category TEXT NOT NULL,
    confidence REAL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    label_source TEXT NOT NULL
        CHECK (label_source IN ('model', 'rule')),
    pipeline_run_id TEXT NOT NULL,
    predicted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_gold_transaction_category
    ON gold.transaction_category (transaction_id, predicted_at DESC);


CREATE TABLE gold.model_monitoring (
    id BIGSERIAL PRIMARY KEY,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    model_version TEXT NOT NULL,
    n_predictions INTEGER NOT NULL,
    n_corrected INTEGER NOT NULL,
    correction_rate REAL NOT NULL,
    low_conf_share REAL NOT NULL,
    breached BOOLEAN NOT NULL DEFAULT FALSE
);


-- ==========================================================
-- 4. VIEW DE CATEGORIA ATUAL
--
-- A correção do usuário tem prioridade sobre a predição.
-- A predição mais recente é utilizada quando não existe
-- correção manual.
-- ==========================================================

CREATE VIEW gold.transaction_category_current AS

SELECT
    t.transaction_id,
    t.user_id,
    t.import_id,
    t.tx_date,
    t.description_norm,
    t.amount,

    COALESCE(c.new_category, p.category) AS category,

    CASE
        WHEN c.new_category IS NOT NULL THEN 'user'
        ELSE p.label_source
    END AS label_source,

    p.confidence,
    p.model_name,
    p.model_version,
    p.pipeline_run_id,
    p.predicted_at

FROM silver.transactions t

LEFT JOIN LATERAL (
    SELECT *
    FROM gold.transaction_category g
    WHERE g.transaction_id = t.transaction_id
    ORDER BY g.predicted_at DESC, g.prediction_id DESC
    LIMIT 1
) p ON TRUE

LEFT JOIN LATERAL (
    SELECT new_category
    FROM ops.category_corrections cc
    WHERE cc.transaction_id = t.transaction_id
    ORDER BY cc.corrected_at DESC, cc.correction_id DESC
    LIMIT 1
) c ON TRUE;


-- ==========================================================
-- 5. PERMISSÕES ESPECÍFICAS DO PIPELINE
--
-- O pipeline pode atualizar somente os campos de
-- acompanhamento das importações.
-- ==========================================================

GRANT UPDATE (
    status,
    error_code,
    rows_total,
    rows_inserted,
    rows_duplicate,
    rows_invalid,
    period_start,
    period_end,
    updated_at
)
ON ops.imports TO pipeline;


-- ==========================================================
-- FIM DA ESTRUTURA INICIAL
-- ==========================================================
