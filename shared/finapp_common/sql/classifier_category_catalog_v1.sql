-- FinApp: catalog aligned with transaction classifier v1.
-- Seven supported expense categories plus the GANHOS business rule.
-- Historical category rows are preserved and only deactivated.

INSERT INTO ops.categories (
    code,
    name,
    description,
    display_order,
    is_active,
    category_type
)
VALUES
    (
        'ALIMENTACAO',
        'Alimentação',
        'Supermercados, restaurantes, refeições, bebidas e delivery.',
        1, TRUE, 'EXPENSE'
    ),
    (
        'CASA_UTILIDADES',
        'Casa e utilidades',
        'Móveis, utensílios, eletrodomésticos e itens domésticos.',
        2, TRUE, 'EXPENSE'
    ),
    (
        'EDUCACAO',
        'Educação',
        'Cursos, mensalidades, materiais e serviços educacionais.',
        3, TRUE, 'EXPENSE'
    ),
    (
        'LAZER_CULTURA',
        'Lazer e cultura',
        'Entretenimento, atividades culturais e recreação.',
        4, TRUE, 'EXPENSE'
    ),
    (
        'SAUDE',
        'Saúde',
        'Consultas, exames, medicamentos e tratamentos.',
        5, TRUE, 'EXPENSE'
    ),
    (
        'TRANSPORTE',
        'Transporte',
        'Deslocamentos, transporte público, combustível e manutenção de veículos.',
        6, TRUE, 'EXPENSE'
    ),
    (
        'VIAGENS',
        'Viagens',
        'Hospedagem, passagens e despesas de viagens.',
        7, TRUE, 'EXPENSE'
    ),
    (
        'GANHOS',
        'Ganhos',
        'Receitas e ganhos financeiros recebidos.',
        30, TRUE, 'INCOME'
    )
ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    display_order = EXCLUDED.display_order,
    is_active = TRUE,
    category_type = EXCLUDED.category_type;

-- Preserve historical codes and foreign-key references.
-- Only the target taxonomy remains active.
UPDATE ops.categories
SET is_active = FALSE
WHERE code NOT IN (
    'ALIMENTACAO',
    'CASA_UTILIDADES',
    'EDUCACAO',
    'LAZER_CULTURA',
    'SAUDE',
    'TRANSPORTE',
    'VIAGENS',
    'GANHOS'
);
