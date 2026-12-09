
-- Adiciona a natureza diretamente ao catálogo de categorias.
ALTER TABLE ops.categories
    ADD COLUMN category_type TEXT;

-- Todas as categorias são despesas, exceto GANHOS.
UPDATE ops.categories
SET category_type = CASE
    WHEN code = 'GANHOS' THEN 'INCOME'
    ELSE 'EXPENSE'
END;

ALTER TABLE ops.categories
    ALTER COLUMN category_type SET NOT NULL;

ALTER TABLE ops.categories
    ADD CONSTRAINT categories_category_type_check
    CHECK (category_type IN ('EXPENSE', 'INCOME'));


-- Expõe também a natureza na view de classificação atual.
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
    cat.category_type

FROM silver.transactions t

LEFT JOIN LATERAL (
    SELECT
        g.prediction_id,
        g.transaction_id,
        g.category,
        g.confidence,
        g.model_name,
        g.model_version,
        g.label_source,
        g.pipeline_run_id,
        g.predicted_at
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
) c ON TRUE

LEFT JOIN ops.categories cat
    ON cat.code = COALESCE(c.new_category, p.category);

