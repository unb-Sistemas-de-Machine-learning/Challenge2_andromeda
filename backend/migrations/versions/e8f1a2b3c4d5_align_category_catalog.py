"""Align category catalog with canonical ML taxonomy."""

from alembic import op


revision = "e8f1a2b3c4d5"
down_revision = "c3272dc70d80"
branch_labels = None
depends_on = None


def upgrade():
    # Fail rather than silently create an incomplete catalog.
    op.execute("""
        DO $$
        DECLARE
            missing_codes TEXT;
        BEGIN
            SELECT string_agg(required.code, ', ' ORDER BY required.code)
            INTO missing_codes
            FROM (
                VALUES
                    ('ALIMENTACAO'),
                    ('TRANSPORTE'),
                    ('CASA_SERVICOS'),
                    ('LAZER'),
                    ('EDUCACAO'),
                    ('SAUDE'),
                    ('OUTRAS_DESPESAS'),
                    ('GANHOS')
            ) AS required(code)
            LEFT JOIN ops.categories AS category
                ON category.code = required.code
            WHERE category.code IS NULL;

            IF missing_codes IS NOT NULL THEN
                RAISE EXCEPTION
                    'Categorias obrigatórias ausentes em ops.categories: %',
                    missing_codes;
            END IF;
        END
        $$;
    """)

    # Preserve every historical row and foreign-key reference.
    # Only the canonical taxonomy remains active.
    op.execute("""
        UPDATE ops.categories
        SET is_active = code IN (
            'ALIMENTACAO',
            'TRANSPORTE',
            'CASA_SERVICOS',
            'LAZER',
            'EDUCACAO',
            'SAUDE',
            'OUTRAS_DESPESAS',
            'GANHOS'
        );
    """)

    # Align canonical names, descriptions, display order and type.
    op.execute("""
        UPDATE ops.categories AS category
        SET
            name = target.name,
            description = target.description,
            display_order = target.display_order,
            category_type = target.category_type
        FROM (
            VALUES
                (
                    'ALIMENTACAO',
                    'Alimentação',
                    'Supermercados, restaurantes, refeições, bebidas e delivery.',
                    1,
                    'EXPENSE'
                ),
                (
                    'TRANSPORTE',
                    'Transporte',
                    'Deslocamentos, transporte público, combustível e manutenção de veículos.',
                    2,
                    'EXPENSE'
                ),
                (
                    'CASA_SERVICOS',
                    'Casa e serviços',
                    'Moradia, contas de consumo, internet, telefonia, manutenção e serviços domésticos.',
                    3,
                    'EXPENSE'
                ),
                (
                    'LAZER',
                    'Lazer',
                    'Entretenimento, atividades culturais, passeios, hobbies e recreação.',
                    4,
                    'EXPENSE'
                ),
                (
                    'EDUCACAO',
                    'Educação',
                    'Cursos, mensalidades, materiais e serviços educacionais.',
                    5,
                    'EXPENSE'
                ),
                (
                    'SAUDE',
                    'Saúde',
                    'Consultas, exames, medicamentos e tratamentos.',
                    6,
                    'EXPENSE'
                ),
                (
                    'OUTRAS_DESPESAS',
                    'Outras despesas',
                    'Despesas que não se enquadram nas demais categorias.',
                    7,
                    'EXPENSE'
                ),
                (
                    'GANHOS',
                    'Ganhos',
                    'Receitas e ganhos financeiros recebidos.',
                    30,
                    'INCOME'
                )
        ) AS target(
            code,
            name,
            description,
            display_order,
            category_type
        )
        WHERE category.code = target.code;
    """)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do catálogo."
    )
