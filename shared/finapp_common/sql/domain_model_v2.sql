
-- ==========================================================
-- FINAPP - NOVO MODELO DE CATEGORIAS E CONTRAPARTES
-- Migration: domain_model_v2
-- ==========================================================

-- 1. Verificar se não existem registros antigos dependentes
-- da estrutura que será substituída.

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM silver.transactions)
       OR EXISTS (SELECT 1 FROM gold.transaction_category)
       OR EXISTS (SELECT 1 FROM ops.category_corrections)
    THEN
        RAISE EXCEPTION
            'A migration exige Silver, Gold e correções vazios.';
    END IF;
END
$$;


-- ==========================================================
-- 2. CATÁLOGO DE TIPOS DE MOVIMENTAÇÃO
-- ==========================================================

INSERT INTO ops.movement_types (
    code, name, description, display_order, is_active
)
VALUES
    ('EXPENSE', 'Despesa',
     'Saída financeira relacionada a consumo, serviço ou obrigação.', 1, TRUE),

    ('INCOME', 'Receita',
     'Entrada financeira que representa ganho ou rendimento.', 2, TRUE),

    ('TRANSFER', 'Transferência',
     'Movimentação entre contas ou pessoas, sem presumir receita ou despesa.', 3, TRUE),

    ('INVESTMENT', 'Investimento',
     'Aplicação ou resgate de recursos investidos.', 4, TRUE),

    ('DEBT_PAYMENT', 'Pagamento de dívida',
     'Pagamento de empréstimos, financiamentos ou outras obrigações.', 5, TRUE),

    ('UNKNOWN', 'Não identificada',
     'Natureza ainda não identificada com evidência suficiente.', 99, TRUE)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    display_order = EXCLUDED.display_order,
    is_active = TRUE;


-- ==========================================================
-- 3. SUBSTITUIR O CATÁLOGO DE CATEGORIAS
-- ==========================================================

DELETE FROM ops.category_movement_types;
DELETE FROM ops.categories;

INSERT INTO ops.categories (
    code, name, description, display_order, is_active
)
VALUES
    (
        'ALIMENTACAO',
        'Alimentação',
        'Supermercados, restaurantes, refeições, bebidas e delivery.',
        1,
        TRUE
    ),
    (
        'TRANSPORTE',
        'Transporte',
        'Combustível, transporte público, aplicativos, estacionamentos e deslocamentos.',
        2,
        TRUE
    ),
    (
        'CASA_SERVICOS',
        'Casa e serviços',
        'Moradia, contas de consumo, internet, telefonia, manutenção e serviços domésticos.',
        3,
        TRUE
    ),
    (
        'LAZER',
        'Lazer',
        'Entretenimento, atividades culturais, viagens, hobbies e recreação.',
        4,
        TRUE
    ),
    (
        'EDUCACAO',
        'Educação',
        'Cursos, mensalidades, materiais e serviços educacionais.',
        5,
        TRUE
    ),
    (
        'SAUDE',
        'Saúde',
        'Consultas, exames, medicamentos, tratamentos e serviços de saúde.',
        6,
        TRUE
    ),
    (
        'OUTRAS_DESPESAS',
        'Outras despesas',
        'Despesas que não se enquadram nas demais categorias.',
        7,
        TRUE
    ),
    (
        'GANHOS',
        'Ganhos',
        'Receitas e ganhos financeiros recebidos.',
        8,
        TRUE
    );


-- ==========================================================
-- 4. ASSOCIAR CATEGORIAS AOS TIPOS DE MOVIMENTAÇÃO
-- ==========================================================

INSERT INTO ops.category_movement_types (
    category_code, movement_type_code
)
VALUES
    ('ALIMENTACAO', 'EXPENSE'),
    ('TRANSPORTE', 'EXPENSE'),
    ('CASA_SERVICOS', 'EXPENSE'),
    ('LAZER', 'EXPENSE'),
    ('EDUCACAO', 'EXPENSE'),
    ('SAUDE', 'EXPENSE'),
    ('OUTRAS_DESPESAS', 'EXPENSE'),
    ('GANHOS', 'INCOME');


-- ==========================================================
-- 5. CHAVE COMPOSTA PARA GARANTIR A PROPRIEDADE DA TRANSAÇÃO
-- ==========================================================

ALTER TABLE silver.transactions
    ADD CONSTRAINT uq_silver_transaction_user
    UNIQUE (transaction_id, user_id);


-- ==========================================================
-- 6. CONTRAPARTES: PESSOAS FÍSICAS
-- ==========================================================

CREATE TABLE ops.person_counterparties (
    person_counterparty_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES ops.users(user_id) ON DELETE CASCADE,

    display_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT person_counterparties_display_name_check
        CHECK (btrim(display_name) <> ''),

    CONSTRAINT person_counterparties_normalized_name_check
        CHECK (btrim(normalized_name) <> ''),

    CONSTRAINT uq_person_counterparty_user_name
        UNIQUE (user_id, normalized_name),

    CONSTRAINT uq_person_counterparty_id_user
        UNIQUE (person_counterparty_id, user_id)
);


-- ==========================================================
-- 7. RELACIONAR TRANSAÇÕES ÀS PESSOAS
-- ==========================================================

CREATE TABLE ops.transaction_counterparties (
    transaction_id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    person_counterparty_id UUID NOT NULL,

    identification_method TEXT NOT NULL DEFAULT 'manual'
        CHECK (
            identification_method IN ('manual', 'rule', 'model')
        ),

    confidence NUMERIC(5, 4)
        CHECK (
            confidence IS NULL OR confidence BETWEEN 0 AND 1
        ),

    review_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (
            review_status IN ('pending', 'confirmed', 'rejected')
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_transaction_counterparty_transaction
        FOREIGN KEY (transaction_id, user_id)
        REFERENCES silver.transactions(transaction_id, user_id)
        ON DELETE CASCADE,

    CONSTRAINT fk_transaction_counterparty_person
        FOREIGN KEY (person_counterparty_id, user_id)
        REFERENCES ops.person_counterparties(
            person_counterparty_id, user_id
        )
        ON DELETE CASCADE
);

CREATE INDEX idx_transaction_counterparties_user_person
    ON ops.transaction_counterparties(user_id, person_counterparty_id);


-- ==========================================================
-- 8. GOLD: NATUREZA DA MOVIMENTAÇÃO E CATEGORIA OPCIONAL
-- ==========================================================

ALTER TABLE gold.transaction_category
    ALTER COLUMN category DROP NOT NULL;

ALTER TABLE gold.transaction_category
    ADD COLUMN movement_type_code TEXT;

UPDATE gold.transaction_category
SET movement_type_code = 'UNKNOWN'
WHERE movement_type_code IS NULL;

ALTER TABLE gold.transaction_category
    ALTER COLUMN movement_type_code SET NOT NULL;

ALTER TABLE gold.transaction_category
    ADD CONSTRAINT fk_gold_transaction_movement_type
    FOREIGN KEY (movement_type_code)
    REFERENCES ops.movement_types(code)
    ON UPDATE CASCADE
    ON DELETE RESTRICT;

ALTER TABLE gold.transaction_category
    ADD CONSTRAINT fk_gold_transaction_category_movement
    FOREIGN KEY (category, movement_type_code)
    REFERENCES ops.category_movement_types(
        category_code, movement_type_code
    )
    ON UPDATE CASCADE
    ON DELETE RESTRICT;


-- ==========================================================
-- 9. GARANTIR QUE CORREÇÕES UTILIZEM O NOVO CATÁLOGO
-- ==========================================================

ALTER TABLE ops.category_corrections
    ADD CONSTRAINT fk_category_correction_new_category
    FOREIGN KEY (new_category)
    REFERENCES ops.categories(code)
    ON UPDATE CASCADE
    ON DELETE RESTRICT;


-- ==========================================================
-- 10. ATUALIZAR VIEW DE CLASSIFICAÇÃO ATUAL
-- ==========================================================

CREATE OR REPLACE VIEW gold.transaction_category_current AS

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
    p.predicted_at,
    p.movement_type_code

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
-- 11. PERMISSÕES
-- ==========================================================

GRANT SELECT
ON ops.categories, ops.movement_types, ops.category_movement_types
TO backend_app, pipeline;

REVOKE INSERT, UPDATE, DELETE
ON ops.categories, ops.movement_types, ops.category_movement_types
FROM PUBLIC, backend_app, pipeline;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ops.person_counterparties, ops.transaction_counterparties
TO backend_app;

GRANT SELECT, INSERT, UPDATE
ON ops.person_counterparties, ops.transaction_counterparties
TO pipeline;

-- ==========================================================
-- FIM DA MIGRATION
-- ==========================================================

