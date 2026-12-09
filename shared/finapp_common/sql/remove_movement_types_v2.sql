
-- Remove a view antiga, que ainda expõe movement_type_code.
DROP VIEW gold.transaction_category_current;

-- Recria a view sem a natureza da movimentação.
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
) c ON TRUE;


-- Remove as dependências do antigo catálogo de naturezas.
ALTER TABLE gold.transaction_category
    DROP CONSTRAINT fk_gold_transaction_movement_type;

ALTER TABLE gold.transaction_category
    DROP CONSTRAINT fk_gold_transaction_category_movement;

ALTER TABLE gold.transaction_category
    DROP COLUMN movement_type_code;


-- A categoria Gold passa a referenciar diretamente o catálogo.
-- A coluna category pode ser NULL.
ALTER TABLE gold.transaction_category
    ADD CONSTRAINT fk_gold_transaction_category_code
    FOREIGN KEY (category)
    REFERENCES ops.categories(code)
    ON UPDATE CASCADE
    ON DELETE RESTRICT;


-- Remove as tabelas que não serão mais utilizadas.
DROP TABLE ops.category_movement_types;
DROP TABLE ops.movement_types;

