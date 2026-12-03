from io import BytesIO

import pytest
from app.core.config import Settings
from app.database.connection import Base
from app.main import create_app
from fastapi.testclient import TestClient
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool


def text_pdf(lines, *, extra_pages=None, encrypt=None):
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=(595, 842), encrypt=encrypt)
    for page in [lines, *(extra_pages or [])]:
        pdf.setFont("Helvetica", 11)
        for n, line in enumerate(page):
            pdf.drawString(40, 790 - n * 22, line)
        pdf.showPage()
    pdf.save()
    return output.getvalue()


def table_pdf():
    output = BytesIO()
    table = Table(
        [
            ["Data", "Descrição", "Valor (R$)", "Saldo"],
            ["02/12/2026", "Mercado São João", "1.234,56 D", "9.000,00"],
            ["03/12/2026", "Padaria\nCentral", "12,30", "8.987,70"],
            ["03/12/2026", "Saldo final", "9.000,00", "9.000,00"],
        ],
        colWidths=[90, 175, 100, 90],
    )
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    SimpleDocTemplate(output).build([table])
    return output.getvalue()


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with TestClient(create_app(Settings(_env_file=None), engine)) as test_client:
        yield test_client
    engine.dispose()


@pytest.fixture
def valid_pdf():
    return text_pdf(
        [
            "EXTRATO FICTÍCIO - SOMENTE PARA TESTES",
            "Data Destinatário Valor",
            "02/12/2026 Mercado São João 1.234,56",
            "03/12/2026 Ônibus Central 5,50 D",
            "03/12/2026 Saldo final 8.759,94",
        ]
    )
