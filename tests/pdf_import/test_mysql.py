"""Integration checks against a disposable MySQL database, never the configured app DB."""

import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from app.core.config import Settings
from app.database.connection import Base, make_session_factory
from app.database.models import ImportacaoExtrato, Transacao
from app.main import create_app
from app.modules.extratos.schemas import ImportacaoIn
from app.modules.extratos.service import DuplicateImport, save_import
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from test_nubank import nubank_pdf
from test_structured import CSV, expected_rows, ofx_sample

pytestmark = pytest.mark.mysql


@pytest.fixture
def mysql_engine():
    url = os.getenv("TEST_MYSQL_URL")
    if not url:
        pytest.skip("TEST_MYSQL_URL não configurada; use um banco MySQL descartável.")
    parsed = make_url(url)
    if parsed.get_backend_name() != "mysql" or not (parsed.database or "").startswith(
        "andromeda_test_"
    ):
        pytest.fail("TEST_MYSQL_URL deve usar MySQL e banco com prefixo andromeda_test_.")
    engine = create_engine(url, pool_pre_ping=True)
    if inspect(engine).get_table_names():
        pytest.fail("O banco de testes deve estar vazio.")
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def batch():
    return ImportacaoIn(
        arquivo_sha256="a" * 64,
        revisado=True,
        transacoes=[
            {"data": "2026-12-02", "destinatario": "Ônibus São João 🚍", "valor": "-1234.56"},
            {"data": "2026-12-02", "destinatario": "Padaria", "valor": "0.10"},
        ],
    )


def test_actual_mysql_upload_and_round_trip(mysql_engine, valid_pdf):
    with TestClient(create_app(Settings(_env_file=None), mysql_engine)) as client:
        preview = client.post(
            "/api/extratos/preview", files={"arquivo": ("sample.pdf", valid_pdf)}
        ).json()
        data = {
            "arquivo_sha256": preview["arquivo_sha256"],
            "transacoes": preview["transacoes"],
            "revisado": True,
        }
        saved = client.post("/api/extratos", json=data)
        assert saved.status_code == 201, saved.text
        assert client.post("/api/extratos", json=data).status_code == 409
        assert client.get(f"/api/extratos/{saved.json()['id']}").json() == saved.json()
    with make_session_factory(mysql_engine)() as db:
        rows = list(db.scalars(select(Transacao).order_by(Transacao.ordem)))
        assert rows[0].valor == Decimal("1234.56")
        assert rows[1].valor == Decimal("-5.50")
        assert rows[0].data.isoformat() == "2026-12-02"


def test_mysql_rolls_back_entire_batch_when_row_insert_fails(mysql_engine):
    def fail_insert(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO transacoes"):
            raise IntegrityError(statement, parameters, ValueError("injected test failure"))

    event.listen(mysql_engine, "before_cursor_execute", fail_insert)
    try:
        with make_session_factory(mysql_engine)() as db, pytest.raises(IntegrityError):
            save_import(db, batch())
    finally:
        event.remove(mysql_engine, "before_cursor_execute", fail_insert)
    with make_session_factory(mysql_engine)() as db:
        assert db.scalar(select(func.count()).select_from(ImportacaoExtrato)) == 0
        assert db.scalar(select(func.count()).select_from(Transacao)) == 0


def test_mysql_concurrent_duplicate_and_utf8(mysql_engine):
    factory = make_session_factory(mysql_engine)

    def save():
        with factory() as db:
            try:
                save_import(db, batch())
                return "saved"
            except DuplicateImport:
                return "duplicate"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: save(), range(2)))
    assert sorted(results) == ["duplicate", "saved"]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Transacao)) == 2
        first = db.scalar(select(Transacao).where(Transacao.ordem == 1))
        assert first.destinatario == "Ônibus São João 🚍"
        assert first.valor == Decimal("-1234.56")


def test_mysql_automatic_pdf_import(mysql_engine):
    pdf = nubank_pdf()
    with TestClient(create_app(Settings(_env_file=None), mysql_engine)) as client:
        response = client.post("/api/extratos/importar", files={"arquivo": ("fake.pdf", pdf)})
        assert response.status_code == 201
        assert response.json()["status"] == "importado"
        repeat = client.post("/api/extratos/importar", files={"arquivo": ("fake.pdf", pdf)})
        assert repeat.json()["status"] == "ja_importado"
        assert repeat.json()["importacao"] == response.json()["importacao"]
    with make_session_factory(mysql_engine)() as db:
        assert db.scalar(select(func.count()).select_from(ImportacaoExtrato)) == 1
        assert db.scalar(select(func.count()).select_from(Transacao)) == 5
        assert db.scalar(select(func.sum(Transacao.valor))) == Decimal("50.00")


@pytest.mark.parametrize(
    "filename,content",
    [("fake.csv", CSV.encode()), ("fake.ofx", ofx_sample()), ("fake.ofx", ofx_sample(sgml=True))],
)
def test_mysql_structured_import(mysql_engine, filename, content):
    with TestClient(create_app(Settings(_env_file=None), mysql_engine)) as client:
        upload = {"arquivo": (filename, content)}
        response = client.post("/api/extratos/importar", files=upload)
        assert response.status_code == 201, response.text
        repeat = client.post("/api/extratos/importar", files=upload)
        assert repeat.json()["status"] == "ja_importado"
        invalid = CSV + "06/12/2026;Não gravar;inválido;0\n"
        assert (
            client.post(
                "/api/extratos/importar", files={"arquivo": ("bad.csv", invalid.encode())}
            ).status_code
            == 422
        )
    with make_session_factory(mysql_engine)() as db:
        rows = list(db.scalars(select(Transacao).order_by(Transacao.ordem)))
        assert len(rows) == 2
        assert [
            {
                "data": row.data.isoformat(),
                "destinatario": row.destinatario,
                "valor": str(row.valor),
            }
            for row in rows
        ] == expected_rows()
