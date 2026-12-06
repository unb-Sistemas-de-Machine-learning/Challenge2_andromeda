from datetime import date
from decimal import Decimal

import pytest
from finapp_common.parsers.parser import ExtractionError, extract_pdf, parse_money

from tests.parsers.conftest import table_pdf, text_pdf


def test_extracts_selectable_text_and_preserves_exact_cents(valid_pdf):
    result = extract_pdf(valid_pdf)
    assert [(r.destinatario, r.valor, r.data) for r in result.transacoes] == [
        ("Mercado São João", Decimal("1234.56"), date(2026, 12, 2)),
        ("Ônibus Central", Decimal("-5.50"), date(2026, 12, 3)),
    ]


def test_table_uses_value_not_balance_and_preserves_wrapped_description():
    result = extract_pdf(table_pdf())
    assert [(r.destinatario, r.valor) for r in result.transacoes] == [
        ("Mercado São João", Decimal("-1234.56")),
        ("Padaria Central", Decimal("12.30")),
    ]


def test_multipage_repeated_headers_and_legitimate_duplicate_transactions():
    lines = ["Data Descrição Valor", "02/12/2026 Padaria Central 5,00"]
    result = extract_pdf(text_pdf(lines, extra_pages=[lines]))
    assert result.paginas == 2
    assert len(result.transacoes) == 2
    assert result.transacoes[0] == result.transacoes[1]


def test_missing_year_requires_explicit_input_and_warns_about_year_boundary():
    pdf = text_pdf(["31/12 Mercado 20,00", "01/01 Padaria 10,00"])
    with pytest.raises(ExtractionError, match="ano de referência"):
        extract_pdf(pdf)
    result = extract_pdf(pdf, reference_year=2026)
    assert all(r.data.year == 2026 for r in result.transacoes)
    assert any("dezembro/janeiro" in w for w in result.avisos)


def test_bad_rows_and_ambiguous_balance_are_not_silently_accepted():
    result = extract_pdf(
        text_pdf(
            [
                "02/12/2026 Correto 10,00",
                "31/02/2026 Data Inválida 20,00",
                "02/12/2026 Com Saldo 30,00 9.999,00",
            ]
        )
    )
    assert len(result.transacoes) == 1
    assert len(result.avisos) == 3


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("R$ 1.234,56", "1234.56"),
        ("0,10", "0.10"),
        ("-99,90", "-99.90"),
        ("100,00 D", "-100.00"),
        ("100,00 C", "100.00"),
        ("-100,00 D", "-100.00"),
    ],
)
def test_money_conventions(raw, expected):
    assert parse_money(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["1,234.56", "NaN", "10,001", "1.23,45", "-10,00 C", "+10,00 D"])
def test_rejects_ambiguous_money(raw):
    with pytest.raises(ValueError):
        parse_money(raw)


def test_rejects_bad_scanned_encrypted_and_oversized_page_count(valid_pdf):
    for content in (b"not a pdf", b"%PDF-1.4\nbroken", text_pdf([])):
        with pytest.raises(ExtractionError):
            extract_pdf(content)
    with pytest.raises(ExtractionError, match="senha"):
        extract_pdf(text_pdf(["02/12/2026 Loja 10,00"], encrypt="test-password"))
    with pytest.raises(ExtractionError, match="páginas"):
        extract_pdf(text_pdf(["a"], extra_pages=[["b"]]), max_pages=1)


def test_mixed_image_and_text_pages_warns(valid_pdf):
    result = extract_pdf(text_pdf(["02/12/2026 Loja 10,00"], extra_pages=[[]]))
    assert any("Página 2: sem texto" in w for w in result.avisos)


def test_summary_word_in_merchant_name_is_preserved_and_malformed_amount_is_rejected():
    result = extract_pdf(
        text_pdf(
            [
                "02/12/2026 Total Atacado 100,00",
                "02/12/2026 Valor Malformado 1.23,45",
                "02/12/2026 Saldo final 1.000,00",
            ]
        )
    )
    assert [(r.destinatario, r.valor) for r in result.transacoes] == [
        ("Total Atacado", Decimal("100.00"))
    ]
    assert any("ambíguas" in w for w in result.avisos)
