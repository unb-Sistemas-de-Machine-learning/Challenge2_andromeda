from uuid import uuid4

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration


def seed(stack, uid, values=("-5000.00", "-30.00", "800.00", "0.00")):
    """Completed Silver rows without Gold predictions, using the current schema."""
    iid = uuid4()
    ids = [uuid4() for _ in values]
    with stack["owner"].begin() as conn:
        conn.execute(
            text("""
            INSERT INTO ops.imports
                (import_id, user_id, source, file_sha256, bronze_key, status, silver_completed_at)
            VALUES (:iid, :uid, 'csv', :sha, 'test', 'silver_ready', now())
        """),
            {"iid": iid, "uid": uid, "sha": uuid4().hex},
        )
        for index, (tid, amount) in enumerate(zip(ids, values), 1):
            conn.execute(
                text("""
                INSERT INTO silver.transactions
                    (transaction_id, import_id, user_id, tx_date, description_norm,
                     description, method, amount, tx_hash)
                VALUES (:tid, :iid, :uid, '2026-12-08', 'PIX João',
                        'João', 'PIX', :amount, :hash)
            """),
                {"tid": tid, "iid": iid, "uid": uid, "amount": amount, "hash": str(tid)},
            )
            conn.execute(
                text("""
                INSERT INTO silver.import_transactions (import_id, row_number, transaction_id)
                VALUES (:iid, :row, :tid)
            """),
                {"iid": iid, "row": index, "tid": tid},
            )
    return iid, ids


def test_canonical_list_without_gold_is_paginated_and_user_scoped(stack, api):
    client, uid = api
    iid, ids = seed(stack, uid)
    seed(stack, stack["user"]())
    # The same canonical payment appears twice in statement lineage.
    with stack["owner"].begin() as conn:
        conn.execute(
            text("""INSERT INTO silver.import_transactions
            (import_id,row_number,transaction_id) VALUES (:iid,99,:tid)"""),
            {"iid": iid, "tid": ids[0]},
        )
    first = client.get("/transactions?limit=2")
    assert first.status_code == 200
    second = client.get(f"/transactions?limit=2&offset={first.json()['next_offset']}")
    rows = first.json()["items"] + second.json()["items"]
    assert second.json()["next_offset"] is None
    assert {row["transaction_id"] for row in rows} == {str(tid) for tid in ids}
    assert len(rows) == 4
    assert all(row["categoria"] is None and row["pessoa_id"] is None for row in rows)
    assert {row["valor"] for row in rows} == {"-5000.00", "-30.00", "800.00", "0.00"}
    assert client.get("/transactions?limit=501").status_code == 422
    assert client.get("/transactions?offset=-1").status_code == 422


def test_person_assignment_normalizes_name_and_persists_both_directions(stack, api):
    client, uid = api
    _, ids = seed(stack, uid)
    first = client.put(f"/transactions/{ids[0]}/person", json={"nome": "  João   Silva  "})
    assert first.status_code == 200
    second = client.put(f"/transactions/{ids[2]}/person", json={"nome": "JOÃO SILVA"})
    assert second.status_code == 200
    assert first.json()["pessoa_id"] == second.json()["pessoa_id"]
    assert first.json()["pessoa_nome"] == "João Silva"
    rows = client.get("/transactions").json()["items"]
    linked = [row for row in rows if row["pessoa_id"] == first.json()["pessoa_id"]]
    assert {row["valor"] for row in linked} == {"-5000.00", "800.00"}
    changed = client.put(f"/transactions/{ids[0]}/person", json={"nome": "Maria"})
    assert changed.status_code == 200
    assert changed.json()["pessoa_id"] != first.json()["pessoa_id"]
    assert client.delete(f"/transactions/{ids[0]}/person").status_code == 204
    assert client.delete(f"/transactions/{ids[0]}/person").status_code == 204
    rows = client.get("/transactions").json()["items"]
    assert len(rows) == 4
    assert next(row for row in rows if row["transaction_id"] == str(ids[0]))["pessoa_id"] is None


def test_cross_user_writes_are_rejected_and_names_are_validated(stack, api):
    client, uid = api
    _, own = seed(stack, uid)
    _, other = seed(stack, stack["user"]())
    assert client.put(f"/transactions/{other[0]}/person", json={"nome": "João"}).status_code == 404
    assert client.delete(f"/transactions/{other[0]}/person").status_code == 404
    for name in ("", "  \t\n ", "x" * 161):
        assert client.put(f"/transactions/{own[0]}/person", json={"nome": name}).status_code == 422
    # Person IDs cannot be injected to associate somebody else's counterparties.
    assert (
        client.put(
            f"/transactions/{own[0]}/person", json={"nome": "João", "pessoa_id": str(uuid4())}
        ).status_code
        == 422
    )


def test_all_routes_require_authentication(api):
    from app.api.dependencies import get_current_user
    from app.main import app

    client, _ = api
    app.dependency_overrides.pop(get_current_user)
    assert client.get("/transactions").status_code == 401
    assert client.put(f"/transactions/{uuid4()}/person", json={"nome": "João"}).status_code == 401
    assert client.delete(f"/transactions/{uuid4()}/person").status_code == 401


def test_unprocessed_imports_are_not_reported(stack, api):
    client, uid = api
    iid, _ = seed(stack, uid)
    with stack["owner"].begin() as conn:
        conn.execute(
            text("UPDATE ops.imports SET silver_completed_at=NULL WHERE import_id=:iid"),
            {"iid": iid},
        )
    assert client.get("/transactions").json() == {"items": [], "next_offset": None}
