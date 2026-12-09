import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

pytestmark = pytest.mark.integration


def test_catalog_requires_authentication(api):
    """O catálogo exige um usuário autenticado."""

    from app.api.dependencies import get_current_user
    from app.main import app

    client, _ = api
    app.dependency_overrides.pop(get_current_user)

    response = client.get("/catalog/categories")

    assert response.status_code == 401


def test_list_categories(api):
    """Retorna as oito categorias ativas com seus tipos."""

    client, _ = api

    response = client.get("/catalog/categories")

    assert response.status_code == 200

    categories = response.json()

    expected_types = {
        "ALIMENTACAO": "EXPENSE",
        "TRANSPORTE": "EXPENSE",
        "CASA_SERVICOS": "EXPENSE",
        "LAZER": "EXPENSE",
        "EDUCACAO": "EXPENSE",
        "SAUDE": "EXPENSE",
        "OUTRAS_DESPESAS": "EXPENSE",
        "GANHOS": "INCOME",
    }

    assert len(categories) == 8
    assert {item["code"] for item in categories} == set(expected_types)

    actual_types = {
        item["code"]: item["category_type"]
        for item in categories
    }

    assert actual_types == expected_types
    assert all(item["is_active"] for item in categories)

    orders = [item["display_order"] for item in categories]
    assert orders == sorted(orders)


def test_legacy_movement_type_routes_are_removed(api):
    """As antigas rotas de naturezas não fazem mais parte da API."""

    client, _ = api

    assert client.get("/catalog/movement-types").status_code == 404

    assert (
        client.get(
            "/catalog/categories/ALIMENTACAO/movement-types"
        ).status_code == 404
    )


def test_inactive_categories_are_not_returned(stack, api):
    """Categorias inativas não aparecem na consulta do catálogo."""

    client, _ = api

    with stack["owner"].begin() as conn:
        conn.execute(
            text("""
                UPDATE ops.categories
                SET is_active = FALSE
                WHERE code = 'LAZER'
            """)
        )

    response = client.get("/catalog/categories")

    assert response.status_code == 200

    categories = response.json()
    category_codes = {item["code"] for item in categories}

    assert "LAZER" not in category_codes
    assert len(categories) == 7


def test_catalog_is_read_only_for_application_roles(stack):
    """Backend e pipeline não podem alterar o catálogo."""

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

def test_catalog_migration_preserves_legacy_categories(stack):
    """Códigos antigos são preservados, mas ficam inativos."""
    with stack["owner"].connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT code, is_active
                FROM ops.categories
                WHERE code IN (
                    'CASA_UTILIDADES', 'LAZER_CULTURA', 'VIAGENS'
                )
                ORDER BY code
                """
            )
        ).mappings().all()

    assert {row["code"] for row in rows} == {
        "CASA_UTILIDADES",
        "LAZER_CULTURA",
        "VIAGENS",
    }
    assert all(row["is_active"] is False for row in rows)
