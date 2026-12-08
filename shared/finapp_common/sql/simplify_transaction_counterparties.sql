
ALTER TABLE ops.transaction_counterparties
    DROP COLUMN identification_method,
    DROP COLUMN confidence,
    DROP COLUMN review_status;

