-- Shared by fresh installations and the Alembic upgrade; safe to apply again.
ALTER TABLE ops.imports DROP CONSTRAINT IF EXISTS imports_source_check;
ALTER TABLE ops.imports ADD CONSTRAINT imports_source_check
  CHECK (source IN ('csv', 'ofx', 'pdf', 'open_finance'));
ALTER TABLE ops.imports DROP CONSTRAINT IF EXISTS imports_status_check;
ALTER TABLE ops.imports ADD CONSTRAINT imports_status_check CHECK
  (status IN ('received', 'validated', 'processing', 'silver_ready', 'classified', 'done', 'failed', 'rejected'));
ALTER TABLE ops.imports ADD COLUMN IF NOT EXISTS account_key TEXT NOT NULL DEFAULT 'legacy';
ALTER TABLE ops.imports ADD COLUMN IF NOT EXISTS reference_year INTEGER CHECK (reference_year BETWEEN 1900 AND 2100);
ALTER TABLE ops.imports ADD COLUMN IF NOT EXISTS attempt INTEGER NOT NULL DEFAULT 0 CHECK (attempt >= 0);
ALTER TABLE ops.imports ADD COLUMN IF NOT EXISTS quarantine_key TEXT;
ALTER TABLE ops.imports ADD COLUMN IF NOT EXISTS silver_completed_at TIMESTAMPTZ;
ALTER TABLE silver.transactions ADD COLUMN IF NOT EXISTS account_key TEXT NOT NULL DEFAULT 'legacy';
ALTER TABLE silver.transactions ADD COLUMN IF NOT EXISTS source_transaction_id TEXT;

-- Preserve lineage even when the same transaction appeared in an earlier import.
CREATE TABLE IF NOT EXISTS silver.import_transactions (
  import_id UUID NOT NULL REFERENCES ops.imports(import_id),
  row_number INTEGER NOT NULL CHECK (row_number > 0),
  transaction_id UUID NOT NULL REFERENCES silver.transactions(transaction_id),
  PRIMARY KEY (import_id, row_number)
);
CREATE INDEX IF NOT EXISTS idx_import_transactions_transaction
  ON silver.import_transactions(transaction_id);

CREATE OR REPLACE VIEW silver.transactions_for_gold AS
SELECT transaction_id, user_id, import_id, account_key,
       tx_date AS data, description_norm AS nome, amount AS valor,
       NULL::TEXT AS categoria, source_transaction_id, tx_hash, occurrence
FROM silver.transactions;

GRANT SELECT ON silver.import_transactions, silver.transactions_for_gold TO backend_app, pipeline;
GRANT INSERT, UPDATE, DELETE ON silver.import_transactions TO pipeline;
GRANT UPDATE (status, error_code, rows_total, rows_inserted, rows_duplicate, rows_invalid,
  period_start, period_end, updated_at, quarantine_key, silver_completed_at)
  ON ops.imports TO pipeline;
