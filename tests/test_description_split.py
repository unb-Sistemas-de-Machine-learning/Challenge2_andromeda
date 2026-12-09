from datetime import date
from decimal import Decimal

import pytest

from finapp_common.ingestion import split_method_description
from finapp_common.parsers.schemas import TransacaoIn


@pytest.mark.parametrize(
    ("raw", "expected_method", "expected_description"),
    [
        (
            "Pagamento de boleto efetuado - VERAXS EAGLE FUNDO DE INVESTIM",
            "Pagamento de boleto efetuado",
            "VERAXS EAGLE FUNDO DE INVESTIM",
        ),
        (
            "Transferência enviada pelo Pix - JOAO PEDRO PELLEGRINI "
            "DE ALMEIDA - •••.948.901-•• - CLOUDWALK IP LTDA",
            "Transferência enviada pelo Pix",
            "JOAO PEDRO PELLEGRINI DE ALMEIDA - •••.948.901-•• "
            "- CLOUDWALK IP LTDA",
        ),
        (
            "Mercado Fictício",
            None,
            "Mercado Fictício",
        ),
    ],
)
def test_split_method_description(raw, expected_method, expected_description):
    row = TransacaoIn(
        destinatario=raw,
        valor=Decimal("-10.00"),
        data=date(2026, 12, 4),
    )

    method, description, description_norm = split_method_description(row)

    assert method == expected_method
    assert description == expected_description
    assert description_norm == " ".join(expected_description.split())


def test_explicit_parser_method_takes_precedence():
    row = TransacaoIn(
        destinatario="JOAO PEDRO - CLOUDWALK IP LTDA",
        method="Transferência enviada pelo Pix",
        valor=Decimal("-10.00"),
        data=date(2026, 12, 4),
    )

    method, description, _ = split_method_description(row)

    assert method == "Transferência enviada pelo Pix"
    assert description == "JOAO PEDRO - CLOUDWALK IP LTDA"
