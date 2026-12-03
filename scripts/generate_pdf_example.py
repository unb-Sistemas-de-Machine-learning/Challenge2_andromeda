"""Generate the fictional, shareable PDF used to demonstrate the importer."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]


def main():
    destination = ROOT / "examples/extrato_ficticio.pdf"
    destination.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    rows = [
        ["Data", "Destinatário", "Valor (R$)", "Saldo"],
        ["01/12/2026", "Mercado Aurora Fictício", "89,90 D", "2.910,10"],
        ["02/12/2026", "Transporte Central Fictício", "42,00 D", "2.868,10"],
        ["02/12/2026", "Reembolso Loja Fictícia", "19,95 C", "2.888,05"],
        ["03/12/2026", "Padaria Jardim Fictícia", "15,50 D", "2.872,55"],
        ["03/12/2026", "Saldo final", "2.872,55", "2.872,55"],
    ]
    table = Table(rows, colWidths=[78, 220, 88, 82], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#165d4b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#b7cdc3")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
            ]
        )
    )
    SimpleDocTemplate(str(destination), title="Extrato fictício Andrômeda").build(
        [
            Paragraph("ANDRÔMEDA | EXTRATO FICTÍCIO", styles["Title"]),
            Spacer(1, 12),
            Paragraph(
                "Exemplo de teste. Todos os nomes e valores são inventados. Não representa uma conta bancária.",
                styles["BodyText"],
            ),
            Spacer(1, 24),
            table,
            Spacer(1, 20),
            Paragraph(
                "Resultado esperado: 4 transações. D = débito (negativo); C = crédito (positivo). O saldo final não deve ser importado.",
                styles["BodyText"],
            ),
        ]
    )
    print(destination)


if __name__ == "__main__":
    main()
