from app.database.models import Transacao
from sqlalchemy import func, select


def preview(client, content):
    return client.post(
        "/api/extratos/preview", files={"arquivo": ("extrato.pdf", content, "application/pdf")}
    )


def payload(result):
    return {
        "arquivo_sha256": result["arquivo_sha256"],
        "transacoes": result["transacoes"],
        "revisado": True,
    }


def test_upload_review_save_read_and_duplicate(client, valid_pdf):
    response = preview(client, valid_pdf)
    assert response.status_code == 200
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Transacao)) == 0
    data = payload(response.json())
    data["transacoes"][0]["destinatario"] = "Mercado corrigido pelo usuário"
    data["transacoes"][0]["valor"] = "1234.57"
    saved = client.post("/api/extratos", json=data)
    assert saved.status_code == 201, saved.text
    result = saved.json()
    assert result["transacoes"][0]["valor"] == "1234.57"
    assert result["transacoes"][0]["destinatario"] == "Mercado corrigido pelo usuário"
    fetched = client.get(f"/api/extratos/{result['id']}")
    assert fetched.json() == result
    assert client.post("/api/extratos", json=data).status_code == 409
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Transacao)) == 2


def test_invalid_batch_never_partially_saved(client, valid_pdf):
    data = payload(preview(client, valid_pdf).json())
    data["transacoes"][1]["data"] = "2026-02-31"
    assert client.post("/api/extratos", json=data).status_code == 422
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Transacao)) == 0


def test_empty_description_fractional_cent_and_confirmation_validation(client, valid_pdf):
    original = payload(preview(client, valid_pdf).json())
    for field, value in [
        ("destinatario", "   "),
        ("valor", "0.001"),
        ("valor", 1.23),
        ("data", "1800-01-01"),
    ]:
        row = {**original["transacoes"][0], field: value}
        result = client.post("/api/extratos", json={**original, "transacoes": [row]})
        assert result.status_code == 422
        assert "input" not in result.json()["detail"][0]
    for change in ({"transacoes": []}, {"revisado": False}, {"arquivo_sha256": "fake"}):
        assert client.post("/api/extratos", json={**original, **change}).status_code == 422


def test_file_validation_year_limit_and_unavailable_db(client, valid_pdf):
    assert preview(client, b"fake").status_code == 422
    client.app.state.settings.max_upload_bytes = 10
    assert preview(client, valid_pdf).status_code == 413
    assert client.get("/api/extratos/12345").status_code == 404
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/health").json() == {"status": "ok", "service": "andromeda-extratos"}
    assert client.get("/api/status").json() == {"banco_disponivel": True}
