
-- Adiciona as novas colunas.
ALTER TABLE silver.transactions
    ADD COLUMN method TEXT,
    ADD COLUMN description TEXT;

-- Se já existirem registros, separa a descrição antiga
-- pelo primeiro delimitador " - ".
UPDATE silver.transactions
SET
    method = NULLIF(
        btrim(
            left(
                description_norm,
                strpos(description_norm, ' - ') - 1
            )
        ),
        ''
    ),
    description = CASE
        WHEN strpos(description_norm, ' - ') > 0
        THEN COALESCE(
            NULLIF(
                btrim(
                    substr(
                        description_norm,
                        strpos(description_norm, ' - ') + 3
                    )
                ),
                ''
            ),
            description_norm
        )
        ELSE description_norm
    END;

-- Atualiza o campo utilizado pelo classificador.
UPDATE silver.transactions
SET description_norm = description;

-- Toda transação precisa possuir uma descrição.
ALTER TABLE silver.transactions
    ALTER COLUMN description SET NOT NULL;

-- Atualiza a view, preservando as colunas existentes
-- e adicionando as duas novas ao final.
CREATE OR REPLACE VIEW silver.transactions_for_gold AS
SELECT
    transaction_id,
    user_id,
    import_id,
    account_key,
    tx_date AS data,
    description_norm AS nome,
    amount AS valor,
    NULL::TEXT AS categoria,
    source_transaction_id,
    tx_hash,
    occurrence,
    method,
    description
FROM silver.transactions;

