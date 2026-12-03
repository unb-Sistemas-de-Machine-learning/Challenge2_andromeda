"""Fictional positioned PDFs; never use real bank statements as test fixtures."""

from io import BytesIO

import pytest
from app.modules.extratos.parser import ExtractionError, extract_pdf
from reportlab.pdfgen import canvas


def nubank_pdf(*, daily="100,00", debit="150,00", closing="150,00", truncate=False):
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=(595, 842))
    pdf.setFont("Helvetica", 9)

    def line(y, operation="", description="", amount="", day=""):
        pdf.drawString(58, y, day)
        pdf.drawString(120, y, operation)
        pdf.drawString(260, y, description)
        pdf.drawRightString(533, y, amount)

    pdf.drawString(58, 810, "EXTRATO FICTÍCIO - TESTE DE LAYOUT")
    pdf.drawString(58, 790, "01 DE AGOSTO DE 2026 a 31 DE AGOSTO DE 2026 VALORES EM R$")
    for y, text in [
        (760, "Saldo inicial 100,00"),
        (745, "Total de entradas +200,00"),
        (730, f"Total de saídas -{debit}"),
        (715, f"Saldo final do período {closing}"),
        (690, "Movimentações"),
    ]:
        pdf.drawString(58, y, text)
    line(660, "Total de saídas", amount=f"- {daily}", day="01 AGO 2026")
    line(640, "Transferência enviada", "MERCADO FICTÍCIO - 00.000.000/0001-00", "40,00")
    line(625, "pelo Pix", "BANCO EXEMPLO Agência 0001 Conta 00000")
    line(605, "Pagamento de boleto", "ESCOLA FICTÍCIA", "60,00")
    pdf.drawString(58, 50, "Tem alguma dúvida? nubank.com.br")
    pdf.showPage()
    pdf.setFont("Helvetica", 9)
    pdf.drawString(58, 790, "01 DE AGOSTO DE 2026 a 31 DE AGOSTO DE 2026 VALORES EM R$")
    line(680, description="CENTRAL - 00.000.000/0001-00")
    line(665, description="BANCO EXEMPLO Agência 0001 Conta 00000")
    line(645, "Total de entradas", amount="+ 200,00", day="02 AGO 2026")
    line(625, "Transferência recebida", "EMPRESA FICTÍCIA - 00.000.000/0001-00", "140,00")
    line(610, "pelo Pix via Open Banking", "BANCO EXEMPLO")
    if not truncate:
        line(590, "Transferência recebida", "123 LOJA TESTE - 00.000.000/0001-00", "60,00")
    line(565, "Total de saídas", amount="- 50,00")
    line(545, "Transferência enviada", "PADARIA FICTÍCIA - ***.000.000-**", "50,00")
    pdf.drawString(58, 100, "O saldo líquido corresponde ao saldo final.")
    pdf.drawString(58, 50, "Tem alguma dúvida? nubank.com.br")
    pdf.save()
    return output.getvalue()


def test_groups_multiline_names_page_continuation_and_signs():
    result = extract_pdf(nubank_pdf())
    assert result.parser == "nubank_conta"
    assert result.conciliado is True
    assert result.paginas == 2
    assert [row.model_dump(mode="json") for row in result.transacoes] == [
        {"data": "2026-08-01", "destinatario": "MERCADO FICTÍCIO", "valor": "-40.00"},
        {"data": "2026-08-01", "destinatario": "ESCOLA FICTÍCIA CENTRAL", "valor": "-60.00"},
        {"data": "2026-08-02", "destinatario": "EMPRESA FICTÍCIA", "valor": "140.00"},
        {"data": "2026-08-02", "destinatario": "123 LOJA TESTE", "valor": "60.00"},
        {"data": "2026-08-02", "destinatario": "PADARIA FICTÍCIA", "valor": "-50.00"},
    ]


@pytest.mark.parametrize(
    "changes", [{"daily": "101,00"}, {"debit": "151,00"}, {"closing": "151,00"}, {"truncate": True}]
)
def test_rejects_incomplete_or_unreconciled_statement(changes):
    with pytest.raises(ExtractionError):
        extract_pdf(nubank_pdf(**changes))


def test_upload_saves_without_manual_confirmation_and_is_idempotent(client):
    pdf = nubank_pdf()
    result = client.post("/api/extratos/importar", files={"arquivo": ("fake.pdf", pdf)})
    assert result.status_code == 201, result.text
    data = result.json()
    assert data["status"] == "importado"
    assert len(data["importacao"]["transacoes"]) == 5
    duplicate = client.post("/api/extratos/importar", files={"arquivo": ("fake.pdf", pdf)})
    assert duplicate.status_code == 200
    assert duplicate.json()["status"] == "ja_importado"
    assert duplicate.json()["importacao"] == data["importacao"]
    assert client.get(f"/api/extratos/{data['importacao']['id']}").json() == data["importacao"]


def test_unreconciled_upload_writes_nothing(client):
    result = client.post(
        "/api/extratos/importar", files={"arquivo": ("fake.pdf", nubank_pdf(truncate=True))}
    )
    assert result.status_code == 422
    assert client.get("/api/extratos/1").status_code == 404


def test_generic_layout_requires_review(client, valid_pdf):
    result = client.post("/api/extratos/importar", files={"arquivo": ("fake.pdf", valid_pdf)})
    assert result.status_code == 200
    assert result.json()["status"] == "revisao_necessaria"
    assert result.json()["importacao"] is None
    assert client.get("/api/extratos/1").status_code == 404
