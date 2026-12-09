"""Pure Silver-to-Gold routing, independent of Airflow and persistence."""

import pandas as pd
from sqlalchemy import text

from .contracts import GoldPrediction
from .counterparties import normalized_person_key, person_name
from .gold import build_gold_predictions

PENDING_SQL = text("""
    SELECT t.transaction_id, t.user_id, t.account_key, t.data, t.nome, t.valor,
           t.categoria, t.description, t.method
    FROM silver.transactions_for_gold AS t
    WHERE NOT EXISTS (
        SELECT 1 FROM gold.transaction_category AS p
        WHERE p.transaction_id = t.transaction_id
          AND p.model_name = :model_name AND p.model_version = :model_version
    )
    ORDER BY t.data, t.transaction_id LIMIT :batch_size
""")
MARK_IMPORTS_CLASSIFIED_SQL = text("""
    UPDATE ops.imports AS i SET status = 'classified', updated_at = NOW()
    WHERE i.status = 'silver_ready' AND i.silver_completed_at IS NOT NULL
      AND EXISTS (SELECT 1 FROM silver.import_transactions AS m WHERE m.import_id=i.import_id)
      AND NOT EXISTS (
        SELECT 1 FROM silver.import_transactions AS m
        WHERE m.import_id=i.import_id AND NOT EXISTS (
          SELECT 1 FROM gold.transaction_category AS p
          WHERE p.transaction_id=m.transaction_id
            AND p.model_name=:model_name AND p.model_version=:model_version
        )
      )
""")
INSERT_SQL = text("""
    INSERT INTO gold.transaction_category
      (transaction_id, category, confidence, model_name, model_version,
       label_source, pipeline_run_id)
    VALUES (:transaction_id, :category, :confidence, :model_name, :model_version,
            :label_source, :pipeline_run_id)
    ON CONFLICT ON CONSTRAINT uq_gold_transaction_model_version DO NOTHING
""")
UPSERT_PERSON_SQL = text("""
    INSERT INTO ops.person_counterparties (user_id, display_name, normalized_name)
    VALUES (:user_id, :display_name, :normalized_name)
    ON CONFLICT (user_id, normalized_name)
    DO UPDATE SET updated_at = NOW()
    RETURNING person_counterparty_id
""")
LINK_PERSON_SQL = text("""
    INSERT INTO ops.transaction_counterparties
      (transaction_id, user_id, person_counterparty_id)
    VALUES (:transaction_id, :user_id, :person_counterparty_id)
    ON CONFLICT (transaction_id) DO UPDATE
    SET person_counterparty_id = EXCLUDED.person_counterparty_id,
        updated_at = NOW()
    WHERE ops.transaction_counterparties.user_id = EXCLUDED.user_id
""")


def route_batch(transactions, ner, classifier, active_categories, model_name, model_version, run_id):
    names = [tx.nome for tx in transactions]
    detected = ner(names, batch_size=32)
    if len(detected) != len(transactions):
        raise ValueError("PII-BR returned an unexpected number of results.")
    people = [person_name(name, entities) for name, entities in zip(names, detected, strict=True)]
    expenses = [
        tx for tx, person in zip(transactions, people, strict=True)
        if tx.valor < 0 and person is None
    ]
    expense_predictions = build_gold_predictions(
        transactions=expenses,
        model_output=(
            classifier.predict(pd.DataFrame({"description_norm": [tx.nome for tx in expenses]}))
            if expenses else []
        ),
        model_name=model_name, model_version=model_version,
        pipeline_run_id=run_id, active_categories=active_categories,
    )
    by_id = {item.transaction_id: item for item in expense_predictions}
    decisions = []
    for tx, person in zip(transactions, people, strict=True):
        if tx.valor == 0:
            raise ValueError("Zero-valued Silver transaction has no income/expense route.")
        if tx.valor > 0 and "GANHOS" not in active_categories:
            raise ValueError("GANHOS is not active in the category catalog.")
        decisions.append(by_id[tx.transaction_id] if tx.transaction_id in by_id else GoldPrediction(
            transaction_id=tx.transaction_id,
            category="GANHOS" if tx.valor > 0 else None,
            model_name=model_name, model_version=model_version,
            label_source="rule", pipeline_run_id=run_id,
        ))
    return decisions, people


def persist_batch(conn, transactions, decisions, people):
    """Commit this with the caller's transaction so person links and Gold agree."""
    for tx, person in zip(transactions, people, strict=True):
        if person is None:
            continue
        person_id = conn.execute(UPSERT_PERSON_SQL, {
            "user_id": tx.user_id, "display_name": person,
            "normalized_name": normalized_person_key(person),
        }).scalar_one()
        conn.execute(LINK_PERSON_SQL, {
            "transaction_id": tx.transaction_id, "user_id": tx.user_id,
            "person_counterparty_id": person_id,
        })
    result = conn.execute(INSERT_SQL, [decision.model_dump() for decision in decisions])
    return max(result.rowcount, 0)
