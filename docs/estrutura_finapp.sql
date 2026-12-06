--
-- PostgreSQL database dump
--

\restrict b94SeXZ6tcqUKabnu2tv4YdkWwYZvrZGX1qIl7i4jCDB9GfO7hwc7bqo9LQrTFe

-- Dumped from database version 16.16 (Debian 16.16-1.pgdg13+1)
-- Dumped by pg_dump version 16.16 (Debian 16.16-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: gold; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA gold;


--
-- Name: ops; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA ops;


--
-- Name: silver; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA silver;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: model_monitoring; Type: TABLE; Schema: gold; Owner: -
--

CREATE TABLE gold.model_monitoring (
    id bigint NOT NULL,
    computed_at timestamp with time zone DEFAULT now() NOT NULL,
    model_version text NOT NULL,
    n_predictions integer NOT NULL,
    n_corrected integer NOT NULL,
    correction_rate real NOT NULL,
    low_conf_share real NOT NULL,
    breached boolean DEFAULT false NOT NULL
);


--
-- Name: model_monitoring_id_seq; Type: SEQUENCE; Schema: gold; Owner: -
--

CREATE SEQUENCE gold.model_monitoring_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: model_monitoring_id_seq; Type: SEQUENCE OWNED BY; Schema: gold; Owner: -
--

ALTER SEQUENCE gold.model_monitoring_id_seq OWNED BY gold.model_monitoring.id;


--
-- Name: transaction_category; Type: TABLE; Schema: gold; Owner: -
--

CREATE TABLE gold.transaction_category (
    prediction_id bigint NOT NULL,
    transaction_id uuid NOT NULL,
    category text NOT NULL,
    confidence real,
    model_name text NOT NULL,
    model_version text NOT NULL,
    label_source text NOT NULL,
    pipeline_run_id text NOT NULL,
    predicted_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT transaction_category_label_source_check CHECK ((label_source = ANY (ARRAY['model'::text, 'rule'::text])))
);


--
-- Name: category_corrections; Type: TABLE; Schema: ops; Owner: -
--

CREATE TABLE ops.category_corrections (
    correction_id bigint NOT NULL,
    transaction_id uuid NOT NULL,
    user_id uuid NOT NULL,
    old_category text,
    new_category text NOT NULL,
    model_version text,
    corrected_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: transactions; Type: TABLE; Schema: silver; Owner: -
--

CREATE TABLE silver.transactions (
    transaction_id uuid DEFAULT gen_random_uuid() NOT NULL,
    import_id uuid NOT NULL,
    user_id uuid NOT NULL,
    tx_date date NOT NULL,
    description_norm text NOT NULL,
    amount numeric(14,2) NOT NULL,
    tx_hash text NOT NULL,
    occurrence integer DEFAULT 1 NOT NULL,
    account_key text DEFAULT 'legacy'::text NOT NULL,
    source_transaction_id text
);


--
-- Name: transaction_category_current; Type: VIEW; Schema: gold; Owner: -
--

CREATE VIEW gold.transaction_category_current AS
 SELECT t.transaction_id,
    t.user_id,
    t.import_id,
    t.tx_date,
    t.description_norm,
    t.amount,
    COALESCE(c.new_category, p.category) AS category,
        CASE
            WHEN (c.new_category IS NOT NULL) THEN 'user'::text
            ELSE p.label_source
        END AS label_source,
    p.confidence,
    p.model_name,
    p.model_version,
    p.pipeline_run_id,
    p.predicted_at
   FROM ((silver.transactions t
     LEFT JOIN LATERAL ( SELECT g.prediction_id,
            g.transaction_id,
            g.category,
            g.confidence,
            g.model_name,
            g.model_version,
            g.label_source,
            g.pipeline_run_id,
            g.predicted_at
           FROM gold.transaction_category g
          WHERE (g.transaction_id = t.transaction_id)
          ORDER BY g.predicted_at DESC, g.prediction_id DESC
         LIMIT 1) p ON (true))
     LEFT JOIN LATERAL ( SELECT cc.new_category
           FROM ops.category_corrections cc
          WHERE (cc.transaction_id = t.transaction_id)
          ORDER BY cc.corrected_at DESC, cc.correction_id DESC
         LIMIT 1) c ON (true));


--
-- Name: transaction_category_prediction_id_seq; Type: SEQUENCE; Schema: gold; Owner: -
--

CREATE SEQUENCE gold.transaction_category_prediction_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: transaction_category_prediction_id_seq; Type: SEQUENCE OWNED BY; Schema: gold; Owner: -
--

ALTER SEQUENCE gold.transaction_category_prediction_id_seq OWNED BY gold.transaction_category.prediction_id;


--
-- Name: alembic_version; Type: TABLE; Schema: ops; Owner: -
--

CREATE TABLE ops.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: alert_state; Type: TABLE; Schema: ops; Owner: -
--

CREATE TABLE ops.alert_state (
    alert_id uuid NOT NULL,
    user_id uuid NOT NULL,
    status text DEFAULT 'pending'::text NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT alert_state_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'expected'::text, 'resolved'::text])))
);


--
-- Name: category_corrections_correction_id_seq; Type: SEQUENCE; Schema: ops; Owner: -
--

CREATE SEQUENCE ops.category_corrections_correction_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: category_corrections_correction_id_seq; Type: SEQUENCE OWNED BY; Schema: ops; Owner: -
--

ALTER SEQUENCE ops.category_corrections_correction_id_seq OWNED BY ops.category_corrections.correction_id;


--
-- Name: imports; Type: TABLE; Schema: ops; Owner: -
--

CREATE TABLE ops.imports (
    import_id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    source text NOT NULL,
    file_sha256 text NOT NULL,
    bronze_key text NOT NULL,
    status text DEFAULT 'received'::text NOT NULL,
    error_code text,
    rows_total integer,
    rows_inserted integer,
    rows_duplicate integer,
    rows_invalid integer,
    period_start date,
    period_end date,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    account_key text DEFAULT 'legacy'::text NOT NULL,
    reference_year integer,
    attempt integer DEFAULT 0 NOT NULL,
    quarantine_key text,
    silver_completed_at timestamp with time zone,
    CONSTRAINT imports_attempt_check CHECK ((attempt >= 0)),
    CONSTRAINT imports_reference_year_check CHECK (((reference_year >= 1900) AND (reference_year <= 2100))),
    CONSTRAINT imports_source_check CHECK ((source = ANY (ARRAY['csv'::text, 'ofx'::text, 'pdf'::text, 'open_finance'::text]))),
    CONSTRAINT imports_status_check CHECK ((status = ANY (ARRAY['received'::text, 'validated'::text, 'processing'::text, 'silver_ready'::text, 'classified'::text, 'done'::text, 'failed'::text, 'rejected'::text])))
);


--
-- Name: profiles; Type: TABLE; Schema: ops; Owner: -
--

CREATE TABLE ops.profiles (
    user_id uuid NOT NULL,
    data jsonb NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: ops; Owner: -
--

CREATE TABLE ops.users (
    user_id uuid DEFAULT gen_random_uuid() NOT NULL,
    email text NOT NULL,
    password_hash text NOT NULL,
    consent_training boolean DEFAULT false NOT NULL,
    failed_attempts integer DEFAULT 0 NOT NULL,
    locked_until timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: import_transactions; Type: TABLE; Schema: silver; Owner: -
--

CREATE TABLE silver.import_transactions (
    import_id uuid NOT NULL,
    row_number integer NOT NULL,
    transaction_id uuid NOT NULL,
    CONSTRAINT import_transactions_row_number_check CHECK ((row_number > 0))
);


--
-- Name: transactions_for_gold; Type: VIEW; Schema: silver; Owner: -
--

CREATE VIEW silver.transactions_for_gold AS
 SELECT transaction_id,
    user_id,
    import_id,
    account_key,
    tx_date AS data,
    description_norm AS nome,
    amount AS valor,
    NULL::text AS categoria,
    source_transaction_id,
    tx_hash,
    occurrence
   FROM silver.transactions;


--
-- Name: model_monitoring id; Type: DEFAULT; Schema: gold; Owner: -
--

ALTER TABLE ONLY gold.model_monitoring ALTER COLUMN id SET DEFAULT nextval('gold.model_monitoring_id_seq'::regclass);


--
-- Name: transaction_category prediction_id; Type: DEFAULT; Schema: gold; Owner: -
--

ALTER TABLE ONLY gold.transaction_category ALTER COLUMN prediction_id SET DEFAULT nextval('gold.transaction_category_prediction_id_seq'::regclass);


--
-- Name: category_corrections correction_id; Type: DEFAULT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.category_corrections ALTER COLUMN correction_id SET DEFAULT nextval('ops.category_corrections_correction_id_seq'::regclass);


--
-- Name: model_monitoring model_monitoring_pkey; Type: CONSTRAINT; Schema: gold; Owner: -
--

ALTER TABLE ONLY gold.model_monitoring
    ADD CONSTRAINT model_monitoring_pkey PRIMARY KEY (id);


--
-- Name: transaction_category transaction_category_pkey; Type: CONSTRAINT; Schema: gold; Owner: -
--

ALTER TABLE ONLY gold.transaction_category
    ADD CONSTRAINT transaction_category_pkey PRIMARY KEY (prediction_id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: alert_state alert_state_pkey; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.alert_state
    ADD CONSTRAINT alert_state_pkey PRIMARY KEY (alert_id);


--
-- Name: category_corrections category_corrections_pkey; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.category_corrections
    ADD CONSTRAINT category_corrections_pkey PRIMARY KEY (correction_id);


--
-- Name: imports imports_pkey; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.imports
    ADD CONSTRAINT imports_pkey PRIMARY KEY (import_id);


--
-- Name: imports imports_user_id_file_sha256_key; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.imports
    ADD CONSTRAINT imports_user_id_file_sha256_key UNIQUE (user_id, file_sha256);


--
-- Name: profiles profiles_pkey; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.profiles
    ADD CONSTRAINT profiles_pkey PRIMARY KEY (user_id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- Name: import_transactions import_transactions_pkey; Type: CONSTRAINT; Schema: silver; Owner: -
--

ALTER TABLE ONLY silver.import_transactions
    ADD CONSTRAINT import_transactions_pkey PRIMARY KEY (import_id, row_number);


--
-- Name: transactions transactions_pkey; Type: CONSTRAINT; Schema: silver; Owner: -
--

ALTER TABLE ONLY silver.transactions
    ADD CONSTRAINT transactions_pkey PRIMARY KEY (transaction_id);


--
-- Name: transactions transactions_user_id_tx_hash_occurrence_key; Type: CONSTRAINT; Schema: silver; Owner: -
--

ALTER TABLE ONLY silver.transactions
    ADD CONSTRAINT transactions_user_id_tx_hash_occurrence_key UNIQUE (user_id, tx_hash, occurrence);


--
-- Name: idx_gold_transaction_category; Type: INDEX; Schema: gold; Owner: -
--

CREATE INDEX idx_gold_transaction_category ON gold.transaction_category USING btree (transaction_id, predicted_at DESC);


--
-- Name: idx_category_corrections_transaction; Type: INDEX; Schema: ops; Owner: -
--

CREATE INDEX idx_category_corrections_transaction ON ops.category_corrections USING btree (transaction_id, corrected_at DESC);


--
-- Name: idx_import_transactions_transaction; Type: INDEX; Schema: silver; Owner: -
--

CREATE INDEX idx_import_transactions_transaction ON silver.import_transactions USING btree (transaction_id);


--
-- Name: idx_silver_transactions_import; Type: INDEX; Schema: silver; Owner: -
--

CREATE INDEX idx_silver_transactions_import ON silver.transactions USING btree (import_id);


--
-- Name: idx_silver_transactions_user_date; Type: INDEX; Schema: silver; Owner: -
--

CREATE INDEX idx_silver_transactions_user_date ON silver.transactions USING btree (user_id, tx_date);


--
-- Name: alert_state alert_state_user_id_fkey; Type: FK CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.alert_state
    ADD CONSTRAINT alert_state_user_id_fkey FOREIGN KEY (user_id) REFERENCES ops.users(user_id) ON DELETE CASCADE;


--
-- Name: category_corrections category_corrections_user_id_fkey; Type: FK CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.category_corrections
    ADD CONSTRAINT category_corrections_user_id_fkey FOREIGN KEY (user_id) REFERENCES ops.users(user_id) ON DELETE CASCADE;


--
-- Name: imports imports_user_id_fkey; Type: FK CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.imports
    ADD CONSTRAINT imports_user_id_fkey FOREIGN KEY (user_id) REFERENCES ops.users(user_id) ON DELETE CASCADE;


--
-- Name: profiles profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: ops; Owner: -
--

ALTER TABLE ONLY ops.profiles
    ADD CONSTRAINT profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES ops.users(user_id) ON DELETE CASCADE;


--
-- Name: import_transactions import_transactions_import_id_fkey; Type: FK CONSTRAINT; Schema: silver; Owner: -
--

ALTER TABLE ONLY silver.import_transactions
    ADD CONSTRAINT import_transactions_import_id_fkey FOREIGN KEY (import_id) REFERENCES ops.imports(import_id);


--
-- Name: import_transactions import_transactions_transaction_id_fkey; Type: FK CONSTRAINT; Schema: silver; Owner: -
--

ALTER TABLE ONLY silver.import_transactions
    ADD CONSTRAINT import_transactions_transaction_id_fkey FOREIGN KEY (transaction_id) REFERENCES silver.transactions(transaction_id);


--
-- PostgreSQL database dump complete
--

\unrestrict b94SeXZ6tcqUKabnu2tv4YdkWwYZvrZGX1qIl7i4jCDB9GfO7hwc7bqo9LQrTFe

