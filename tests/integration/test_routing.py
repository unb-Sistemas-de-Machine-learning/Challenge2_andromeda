from decimal import Decimal

import pytest
from app.services.ingestion import receive_file
from finapp_common.ingestion import (
    classified_transactions_for_import,
    gold_input_for_import,
    process_import,
)
from finapp_common.routing import persist_batch, route_batch
from sqlalchemy import text
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration
CSV = (
    "Data;Descrição;Valor\n"
    "04/12/2026;João Silva;-10,00\n"
    "05/12/2026;João Silva;20,00\n"
    "06/12/2026;Empresa Aurora;30,00\n"
    "07/12/2026;Mercado Central;-40,00\n"
).encode()


class NER:
    def __call__(self, names, batch_size):
        return [
            [{"entity_group": "NOME", "start": 0, "end": len(name)}]
            if name == "João Silva" else []
            for name in names
        ]


class Classifier:
    def predict(self, frame):
        assert frame.to_dict(orient="list") == {"description_norm": ["Mercado Central"]}
        return ["ALIMENTACAO"]


def test_persists_all_routes_and_reuses_person_with_nullable_expense(stack, api):
    client, user = api
    with Session(stack["backend"]) as db:
        record, _ = receive_file(db, stack["storage"], user, "statement.csv", CSV, "checking", None)
        import_id = record.import_id
    assert process_import(stack["pipeline"], stack["storage"], import_id)["status"] == "silver_ready"
    with stack["pipeline"].begin() as conn:
        transactions = gold_input_for_import(conn, import_id)
        assert len(transactions) == 4
        active = set(conn.execute(text("SELECT code FROM ops.categories WHERE is_active")).scalars())
        decisions, people = route_batch(
            transactions, NER(), Classifier(), active, "routing-test", "1", "run-1"
        )
        assert persist_batch(conn, transactions, decisions, people) == 4
    with stack["pipeline"].begin() as conn:
        assert persist_batch(conn, transactions, decisions, people) == 0
        rows = classified_transactions_for_import(conn, import_id)
        assert {row["nome"]: row["categoria"] for row in rows if row["nome"] != "João Silva"} == {
            "Empresa Aurora": "GANHOS", "Mercado Central": "ALIMENTACAO"
        }
        person_rows = [row for row in rows if row["nome"] == "João Silva"]
        assert len(person_rows) == 2
        assert {row["categoria"] for row in person_rows} == {None, "GANHOS"}
        assert all(row["classified"] for row in rows)
        assert all(row["person_counterparty_id"] == person_rows[0]["person_counterparty_id"]
                   for row in person_rows)
        assert conn.execute(text("SELECT COUNT(*) FROM ops.person_counterparties")).scalar_one() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM ops.transaction_counterparties")).scalar_one() == 2
        assert conn.execute(text("SELECT COUNT(*) FROM gold.transaction_category")).scalar_one() == 4
        assert sum(Decimal(row["valor"]) for row in rows) == Decimal("0.00")
    response = client.get(f"/imports/{import_id}/transactions")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 4
    assert all(item["classified"] for item in body)
    assert len({item["person_counterparty_id"] for item in body
                if item["person_name"] == "João Silva"}) == 1

    other_user = stack["user"]()
    with Session(stack["backend"]) as db:
        other_record, _ = receive_file(
            db, stack["storage"], other_user, "other.csv", CSV, "checking", None
        )
        other_import_id = other_record.import_id
    process_import(stack["pipeline"], stack["storage"], other_import_id)
    with stack["pipeline"].begin() as conn:
        other_transactions = gold_input_for_import(conn, other_import_id)
        other_decisions, other_people = route_batch(
            other_transactions, NER(), Classifier(), active, "routing-test", "1", "run-2"
        )
        persist_batch(conn, other_transactions, other_decisions, other_people)
        assert conn.execute(text("SELECT COUNT(*) FROM ops.person_counterparties")).scalar_one() == 2
        assert conn.execute(text("""SELECT COUNT(DISTINCT person_counterparty_id)
            FROM ops.transaction_counterparties""")).scalar_one() == 2


def test_zero_amount_is_rejected_before_silver_publish(stack):
    user = stack["user"]()
    content = "Data;Descrição;Valor\n04/12/2026;Mercado Central;0,00\n".encode()
    with Session(stack["backend"]) as db:
        record, _ = receive_file(
            db, stack["storage"], user, "zero.csv", content, "checking", None
        )
        import_id = record.import_id
    result = process_import(stack["pipeline"], stack["storage"], import_id)
    assert result["status"] == "rejected"
    with stack["pipeline"].connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM silver.transactions")).scalar_one() == 0
