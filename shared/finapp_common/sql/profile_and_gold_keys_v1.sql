CREATE TABLE IF NOT EXISTS ops.profile_assessments (
    assessment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL
        REFERENCES ops.users(user_id) ON DELETE CASCADE,
    questionnaire_version TEXT NOT NULL,
    answers JSONB NOT NULL,
    result JSONB NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_profile_assessments_user_date
    ON ops.profile_assessments (user_id, completed_at DESC);

DO $$
DECLARE
    expected_columns INTEGER;
BEGIN
    SELECT COUNT(*)
    INTO expected_columns
    FROM information_schema.columns
    WHERE table_schema = 'ops'
      AND table_name = 'profile_assessments'
      AND (
          (column_name = 'assessment_id' AND udt_name = 'uuid')
          OR (column_name = 'user_id' AND udt_name = 'uuid')
          OR (column_name = 'questionnaire_version' AND udt_name = 'text')
          OR (column_name = 'answers' AND udt_name = 'jsonb')
          OR (column_name = 'result' AND udt_name = 'jsonb')
          OR (column_name = 'completed_at' AND udt_name = 'timestamptz')
      );

    IF expected_columns <> 6 THEN
        RAISE EXCEPTION
            'ops.profile_assessments has an incompatible schema; reconcile it before migrating';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'uq_gold_transaction_model_version'
          AND conrelid = 'gold.transaction_category'::regclass
    ) THEN
        ALTER TABLE gold.transaction_category
            ADD CONSTRAINT uq_gold_transaction_model_version
            UNIQUE (transaction_id, model_name, model_version);
    END IF;
END
$$;

GRANT SELECT, INSERT, UPDATE, DELETE ON ops.profile_assessments TO backend_app;
