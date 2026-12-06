from decimal import Decimal

import pytest
from finapp_common.ingestion import gold_input_for_import, process_import
from sqlalchemy import text

from tests.integration.test_ingestion import receive
from tests.parsers.conftest import text_pdf
from tests.parsers.test_nubank import nubank_pdf
from tests.parsers.test_structured import ofx_sample

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("kind", ["ofx", "pdf"])
def test_supported_formats_reach_gold_contract(stack, kind):
    content = ofx_sample(sgml=True, card=True) if kind == "ofx" else nubank_pdf()
    iid, _ = receive(stack, stack["user"](), content, filename=f"sample.{kind}")
    result = process_import(stack["pipeline"], stack["storage"], iid)
    assert result["status"] == "silver_ready"
    with stack["pipeline"].connect() as conn:
        rows = gold_input_for_import(conn, iid)
    assert len(rows) == (2 if kind == "ofx" else 5)
    assert sum(r.valor for r in rows) == Decimal("-1034.46" if kind == "ofx" else "50.00")
    assert all(r.categoria is None for r in rows)


def test_ambiguous_pdf_never_reaches_silver(stack):
    content = text_pdf(["Data Descricao Valor", "04/12/2026 Loja 10,00"])
    iid, _ = receive(stack, stack["user"](), content, filename="sample.pdf")
    assert process_import(stack["pipeline"], stack["storage"], iid)["status"] == "rejected"
    with stack["owner"].connect() as conn:
        assert (
            conn.execute(text("SELECT error_code FROM ops.imports")).scalar_one()
            == "PDF_REQUIRES_REVIEW"
        )
        assert conn.execute(text("SELECT COUNT(*) FROM silver.transactions")).scalar_one() == 0


def test_checksum_corruption_is_quarantined(stack):
    iid, _ = receive(stack, stack["user"]())
    with stack["owner"].begin() as conn:
        # Corrupt test metadata rather than modifying any Bronze original.
        conn.execute(
            text("UPDATE ops.imports SET file_sha256=:hash WHERE import_id=:id"),
            {"hash": "0" * 64, "id": iid},
        )
    assert process_import(stack["pipeline"], stack["storage"], iid)["status"] == "rejected"
    with stack["owner"].connect() as conn:
        assert (
            conn.execute(text("SELECT error_code FROM ops.imports")).scalar_one()
            == "CHECKSUM_MISMATCH"
        )


def test_unauthenticated_requests_are_denied(stack):
    from app.main import app
    from fastapi.testclient import TestClient

    with TestClient(app) as client:
        assert client.get("/imports").status_code == 401
