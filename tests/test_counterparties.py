import pytest
from finapp_common.counterparties import normalized_person_key, person_name


def entities(text, name=None, document=None):
    result = []
    if name:
        start = text.index(name)
        result.append({"entity_group": "NOME", "start": start, "end": start + len(name)})
    if document:
        result.append({"entity_group": document})
    return result


@pytest.mark.parametrize(
    ("text", "name", "document", "expected"),
    [
        ("João Silva", "João Silva", None, "João Silva"),
        ("Maria de Souza", "Maria de Souza", None, "Maria de Souza"),
        ("João", "João", None, None),
        ("Silva", "Silva", None, None),
        ("Mercado Bom Preço", None, None, None),
        ("João Silva Comércio LTDA", "João Silva", None, None),
        ("João Silva 12.345.678/0001-99", "João Silva", "CNPJ", None),
        ("João Silva", "João Silva", "CNPJ", None),
        ("João Silva CPF 123.456.789-09", "João Silva", "CPF", "João Silva"),
        ("João Silva", None, None, None),
    ],
)
def test_person_decision(text, name, document, expected):
    assert person_name(text, entities(text, name, document)) == expected


def test_person_key_is_user_independent_and_stable():
    assert normalized_person_key("  JOÃO  Silva ") == "joão silva"


@pytest.mark.parametrize(
    ("text", "name", "expected"),
    [
        (
            "Transferencia para Maria Silva",
            "Maria Silva",
            "Maria Silva",
        ),
        (
            "Pix recebido de Joao Oliveira",
            "Joao Oliveira",
            "Joao Oliveira",
        ),
        (
            "JOAO PEDRO PELLEGRINI DE ALMEIDA - "
            "•••.948.901-•• - CLOUDWALK IP LTDA",
            "JOAO PEDRO PELLEGRINI DE ALMEIDA",
            "JOAO PEDRO PELLEGRINI DE ALMEIDA",
        ),
        (
            "Transferencia para Joao Silva Comercio LTDA",
            "Joao Silva",
            None,
        ),
        (
            "JOAO SILVA - CPF 123.456.789-09 - BANCO EXEMPLO LTDA",
            "JOAO SILVA",
            "JOAO SILVA",
        ),
    ],
)
def test_person_name_in_banking_descriptions(text, name, expected):
    assert person_name(text, entities(text, name)) == expected
