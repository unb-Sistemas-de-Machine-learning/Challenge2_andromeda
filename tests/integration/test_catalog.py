import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

pytestmark = pytest.mark.integration


def test_catalog_requires_authentication(api):
    """O catálogo exige um usuário autenticado."""

    from app.api.dependencies import get_current_user
    from app.main import app

    client, _ = api

    # Remove temporariamente a autenticação simulada pela fixture.
    app.dependency_overrides.pop(get_current_user)

    response = client.get("/catalog/categories")

    assert response.status_code == 401


def test_list_categories(api):
    """Retorna todas as 24 categorias ativas na ordem definida."""

    client, _ = api

    response = client.get("/catalog/categories")

    assert response.status_code == 200

    categories = response.json()

    expected_codes = {
        "ALIMENTACAO",
        "MORADIA",
        "TRANSPORTE",
        "SAUDE",
        "EDUCACAO",
        "VESTUARIO",
        "LAZER_CULTURA",
        "VIAGENS",
        "CASA_UTILIDADES",
        "FAMILIA_DEPENDENTES",
        "ANIMAIS_ESTIMACAO",
        "SEGUROS",
        "IMPOSTOS_TRIBUTOS",
        "TARIFAS_FINANCEIRAS",
        "DIVIDAS_EMPRESTIMOS",
        "OUTRAS_DESPESAS",
        "SALARIO",
        "TRABALHO_AUTONOMO",
        "ATIVIDADE_EMPRESARIAL",
        "BENEFICIOS_PREVIDENCIA",
        "ALUGUEIS_RECEBIDOS",
        "RENDIMENTOS_INVESTIMENTOS",
        "OUTRAS_RECEITAS",
        "INVESTIMENTOS",
    }

    assert len(categories) == 24
    assert {item["code"] for item in categories} == expected_codes
    assert all(item["is_active"] for item in categories)

    orders = [item["display_order"] for item in categories]
    assert orders == sorted(orders)


def test_list_movement_types(api):
    """Retorna as seis naturezas ativas."""

    client, _ = api

    response = client.get("/catalog/movement-types")

    assert response.status_code == 200

    movement_types = response.json()

    expected_codes = [
        "EXPENSE",
        "INCOME",
        "TRANSFER",
        "INVESTMENT",
        "DEBT_PAYMENT",
        "UNKNOWN",
    ]

    assert [item["code"] for item in movement_types] == expected_codes
    assert all(item["is_active"] for item in movement_types)


@pytest.mark.parametrize(
    ("category_code", "expected"),
    [
        ("ALIMENTACAO", ["EXPENSE"]),
        ("FAMILIA_DEPENDENTES", ["EXPENSE", "TRANSFER"]),
        ("DIVIDAS_EMPRESTIMOS", ["DEBT_PAYMENT"]),
        ("SALARIO", ["INCOME"]),
        ("INVESTIMENTOS", ["INVESTMENT"]),
    ],
)
def test_category_movement_type_associations(api, category_code, expected):
    """Retorna somente as naturezas associadas à categoria."""

    client, _ = api

    response = client.get(
        f"/catalog/categories/{category_code}/movement-types"
    )

    assert response.status_code == 200

    actual = [item["code"] for item in response.json()]

    assert actual == expected


def test_nonexistent_category_returns_404(api):
    """Categoria inexistente retorna HTTP 404."""

    client, _ = api

    response = client.get(
        "/catalog/categories/CODIGO_INVALIDO/movement-types"
    )

    assert response.status_code == 404


def test_inactive_catalog_items_are_not_returned(stack, api):
    """Categorias e naturezas inativas não aparecem nas consultas."""

    client, _ = api

    # Altera os registros usando a conexão administrativa do banco de teste.
    with stack["owner"].begin() as conn:
        conn.execute(
            text("""
                UPDATE ops.categories
                SET is_active = FALSE
                WHERE code = 'VIAGENS'
            """)
        )

        conn.execute(
            text("""
                UPDATE ops.movement_types
                SET is_active = FALSE
                WHERE code IN ('TRANSFER', 'UNKNOWN')
            """)
        )

    categories = client.get("/catalog/categories").json()
    movement_types = client.get("/catalog/movement-types").json()

    category_codes = {item["code"] for item in categories}
    movement_codes = {item["code"] for item in movement_types}

    assert "VIAGENS" not in category_codes
    assert "TRANSFER" not in movement_codes
    assert "UNKNOWN" not in movement_codes

    # Família continua disponível como despesa, mas não como transferência.
    response = client.get(
        "/catalog/categories/FAMILIA_DEPENDENTES/movement-types"
    )

    assert response.status_code == 200
    assert [item["code"] for item in response.json()] == ["EXPENSE"]

    # Uma categoria inativa também deve ser considerada indisponível.
    response = client.get(
        "/catalog/categories/VIAGENS/movement-types"
    )

    assert response.status_code == 404


def test_catalog_is_read_only_for_application_roles(stack):
    """Backend e pipeline não podem alterar os catálogos."""

    for engine in (stack["backend"], stack["pipeline"]):
        with pytest.raises(SQLAlchemyError):
            with engine.begin() as conn:
                conn.execute(
                    text("""
                        UPDATE ops.categories
                        SET name = name
                        WHERE code = 'ALIMENTACAO'
                    """)
                )