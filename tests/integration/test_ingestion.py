from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from app.services.ingestion import receive_file
from finapp_common.ingestion import gold_input_for_import, process_import
from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration
CSV = "Data;Descrição;Valor\n04/12/2026;Mercado Fictício;-10,50\n04/12/2026;Mercado Fictício;-10,50\n05/12/2026;Pix recebido;100,00\n".encode()


def receive(stack, uid, content=CSV, account="conta-principal", filename="test.csv"):
    with Session(stack["backend"]) as db:
        record, created = receive_file(db, stack["storage"], uid, filename, content, account, None)
        return record.import_id, created


def test_original_immutable_and_silver_gold_contract(stack):
    uid = stack["user"]()
    iid, _ = receive(stack, uid)
    with stack["owner"].connect() as conn:
        key = conn.execute(
            text("SELECT bronze_key FROM ops.imports WHERE import_id=:id"), {"id": iid}
        ).scalar_one()
        assert conn.execute(text("SELECT COUNT(*) FROM silver.transactions")).scalar_one() == 0
    assert stack["storage"].get_object(Bucket="bronze", Key=key)["Body"].read() == CSV
    first = process_import(stack["pipeline"], stack["storage"], iid)
    assert first["status"] == "silver_ready" and first["rows_inserted"] == 3
    assert process_import(stack["pipeline"], stack["storage"], iid) == first
    with stack["pipeline"].connect() as conn:
        rows = gold_input_for_import(conn, iid)
        assert len(rows) == 3 and all(r.categoria is None for r in rows)
        assert sum(r.valor for r in rows) == Decimal("79.00")
        assert (
            conn.execute(text("SELECT COUNT(*) FROM gold.transaction_category")).scalar_one() == 0
        )


def test_overlap_preserves_occurrences_account_and_user_scope(stack):
    uid = stack["user"]()
    other = stack["user"]()
    first, _ = receive(stack, uid)
    process_import(stack["pipeline"], stack["storage"], first)
    second, _ = receive(stack, uid, CSV + b"06/12/2026;Outro;-5,00\n")
    result = process_import(stack["pipeline"], stack["storage"], second)
    assert (result["rows_inserted"], result["rows_duplicate"]) == (1, 3)
    third, _ = receive(stack, uid, CSV + b"\n", account="outro-cartao")
    assert process_import(stack["pipeline"], stack["storage"], third)["rows_inserted"] == 3
    fourth, _ = receive(stack, other)
    assert process_import(stack["pipeline"], stack["storage"], fourth)["rows_inserted"] == 3
    with stack["pipeline"].connect() as conn:
        assert len(gold_input_for_import(conn, second)) == 4


def test_invalid_file_quarantined_without_partial_rows(stack):
    uid = stack["user"]()
    iid, _ = receive(stack, uid, CSV + b"06/12/2026;Bad;not-money\n")
    assert process_import(stack["pipeline"], stack["storage"], iid)["status"] == "rejected"
    with stack["owner"].connect() as conn:
        row = (
            conn.execute(text("SELECT * FROM ops.imports WHERE import_id=:id"), {"id": iid})
            .mappings()
            .one()
        )
        assert row["error_code"] == "INVALID_OR_UNSUPPORTED_FILE"
        assert row["quarantine_key"]
        assert conn.execute(text("SELECT COUNT(*) FROM silver.transactions")).scalar_one() == 0
    assert (
        stack["storage"].head_object(Bucket="quarantine", Key=row["quarantine_key"])[
            "ContentLength"
        ]
        > 0
    )


def test_source_id_conflict_rolls_back_prior_rows(stack):
    uid = stack["user"]()
    original = b"Data;Descricao;Valor;Identificador\n04/12/2026;Loja;-10;one\n"
    iid, _ = receive(stack, uid, original)
    process_import(stack["pipeline"], stack["storage"], iid)
    conflicting = (
        b"Data;Descricao;Valor;Identificador\n04/12/2026;Nova;-7;two\n04/12/2026;Loja;-999;one\n"
    )
    second, _ = receive(stack, uid, conflicting)
    assert process_import(stack["pipeline"], stack["storage"], second)["status"] == "rejected"
    with stack["owner"].connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM silver.transactions")).scalar_one() == 1
        assert (
            conn.execute(text("SELECT COUNT(*) FROM silver.import_transactions")).scalar_one() == 1
        )


def test_database_failure_rollback_and_retry(stack):
    uid = stack["user"]()
    iid, _ = receive(stack, uid)
    calls = 0

    def fail(conn, cursor, statement, parameters, context, executemany):
        nonlocal calls
        if "INSERT INTO silver.transactions" in statement:
            calls += 1
            if calls == 2:
                raise RuntimeError("simulated transient failure")

    event.listen(stack["pipeline"], "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError):
            process_import(stack["pipeline"], stack["storage"], iid)
    finally:
        event.remove(stack["pipeline"], "before_cursor_execute", fail)
    with stack["owner"].connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM silver.transactions")).scalar_one() == 0
    assert process_import(stack["pipeline"], stack["storage"], iid)["rows_inserted"] == 3


def test_concurrent_imports_and_repeated_upload(stack):
    uid = stack["user"]()
    with ThreadPoolExecutor(2) as pool:
        uploads = list(pool.map(lambda _: receive(stack, uid), range(2)))
    assert uploads[0][0] == uploads[1][0] and sum(created for _, created in uploads) == 1
    first = uploads[0][0]
    second, _ = receive(stack, uid, CSV + b"\n")
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda iid: process_import(stack["pipeline"], stack["storage"], iid),
                [first, second],
            )
        )
    assert sum(r["rows_inserted"] for r in results) == 3
    assert sum(r["rows_duplicate"] for r in results) == 3


def test_api_upload_pending_recovery_and_owner_isolation(stack, api):
    client, uid = api
    r = client.post(
        "/imports", files={"arquivo": ("test.csv", CSV)}, data={"account_key": "Conta Principal"}
    )
    assert r.status_code == 202, r.text
    iid = r.json()["import_id"]
    assert r.json()["dispatch"] == "pending"
    assert client.get(f"/imports/{iid}/transactions").json() == []
    process_import(stack["pipeline"], stack["storage"], iid)
    rows = client.get(f"/imports/{iid}/transactions").json()
    assert len(rows) == 3 and all(row["categoria"] is None for row in rows)
    other, _ = receive(stack, stack["user"]())
    assert client.get(f"/imports/{other}").status_code == 404
    assert client.get(f"/imports/{other}/transactions").status_code == 404
    assert client.post(f"/imports/{other}/retry", json={}).status_code == 404
    assert len(client.get("/imports").json()) == 1
    assert client.post(f"/imports/{iid}/retry", json={}).status_code == 409


def test_api_retry_year_and_hash_metadata_conflict(stack, api):
    client, _ = api
    content = b"Data;Descricao;Valor\n04/12;Loja;-2\n"
    payload = {"arquivo": ("test.csv", content)}
    r = client.post("/imports", files=payload, data={"account_key": "main"})
    iid = r.json()["import_id"]
    assert process_import(stack["pipeline"], stack["storage"], iid)["status"] == "rejected"
    assert client.post("/imports", files=payload, data={"account_key": "other"}).status_code == 409
    assert client.post(f"/imports/{iid}/retry", json={"reference_year": 2026}).status_code == 202
    assert process_import(stack["pipeline"], stack["storage"], iid)["status"] == "silver_ready"


def test_roles_cannot_cross_write_boundaries(stack):
    with pytest.raises(SQLAlchemyError), stack["backend"].begin() as conn:
        conn.execute(text("DELETE FROM silver.transactions"))
    with pytest.raises(SQLAlchemyError), stack["pipeline"].begin() as conn:
        conn.execute(text("UPDATE ops.imports SET user_id=user_id"))

def test_method_and_description_are_persisted_in_silver(stack):
    uid = stack["user"]()

    content = (
        "Data;Descrição;Valor\n"
        "04/12/2026;Pagamento de boleto efetuado - VERAXS EAGLE FUNDO DE INVESTIM;-90,00\n"
        "05/12/2026;Transferência enviada pelo Pix - JOAO PEDRO PELLEGRINI "
        "DE ALMEIDA - •••.948.901-•• - CLOUDWALK IP LTDA;-12,00\n"
    ).encode("utf-8")

    iid, _ = receive(stack, uid, content)
    result = process_import(stack["pipeline"], stack["storage"], iid)

    assert result["status"] == "silver_ready"
    assert result["rows_inserted"] == 2

    with stack["pipeline"].connect() as conn:
        rows = conn.execute(
            text("""
                SELECT method, description, description_norm
                FROM silver.transactions
                WHERE user_id = :uid
            """),
            {"uid": uid},
        ).mappings().all()

    assert len(rows) == 2

    by_description = {row["description"]: row for row in rows}

    boleto = by_description["VERAXS EAGLE FUNDO DE INVESTIM"]
    assert boleto["method"] == "Pagamento de boleto efetuado"
    assert boleto["description_norm"] == "VERAXS EAGLE FUNDO DE INVESTIM"

    pix_description = (
        "JOAO PEDRO PELLEGRINI DE ALMEIDA - •••.948.901-•• "
        "- CLOUDWALK IP LTDA"
    )
    pix = by_description[pix_description]

    assert pix["method"] == "Transferência enviada pelo Pix"
    assert pix["description_norm"] == pix_description
