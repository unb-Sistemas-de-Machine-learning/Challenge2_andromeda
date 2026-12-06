-- FinApp category and movement-type catalogs, version 1.
-- Safe to execute more than once. The catalog is managed by Alembic migrations.

CREATE TABLE IF NOT EXISTS ops.categories (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    display_order INTEGER NOT NULL CHECK (display_order >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT categories_code_format_check
        CHECK (code ~ '^[A-Z][A-Z0-9_]*$')
);

CREATE TABLE IF NOT EXISTS ops.movement_types (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    display_order INTEGER NOT NULL CHECK (display_order >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT movement_types_code_format_check
        CHECK (code ~ '^[A-Z][A-Z0-9_]*$')
);

CREATE TABLE IF NOT EXISTS ops.category_movement_types (
    category_code TEXT NOT NULL
        REFERENCES ops.categories(code) ON UPDATE CASCADE ON DELETE RESTRICT,
    movement_type_code TEXT NOT NULL
        REFERENCES ops.movement_types(code) ON UPDATE CASCADE ON DELETE RESTRICT,
    PRIMARY KEY (category_code, movement_type_code)
);

CREATE INDEX IF NOT EXISTS idx_category_movement_types_movement_type
    ON ops.category_movement_types (movement_type_code);

INSERT INTO ops.movement_types (code, name, description, display_order)
VALUES
    ('EXPENSE', 'Despesa', 'Saída relacionada a consumo, serviço ou obrigação.', 1),
    ('INCOME', 'Receita', 'Entrada que representa renda ou rendimento.', 2),
    ('TRANSFER', 'Transferência', 'Movimentação entre contas ou pessoas, sem presumir receita ou despesa.', 3),
    ('INVESTMENT', 'Investimento', 'Aplicação ou resgate de recursos investidos.', 4),
    ('DEBT_PAYMENT', 'Pagamento de dívida', 'Pagamento de empréstimo, financiamento ou outra obrigação financeira.', 5),
    ('UNKNOWN', 'Não identificada', 'Natureza ainda não identificada com evidência suficiente.', 99)
ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    display_order = EXCLUDED.display_order,
    is_active = TRUE;

INSERT INTO ops.categories (code, name, description, display_order)
VALUES
    ('ALIMENTACAO', 'Alimentação', 'Compras de alimentos, refeições e bebidas não alcoólicas.', 1),
    ('MORADIA', 'Moradia', 'Aluguel, condomínio e despesas diretamente relacionadas à habitação.', 2),
    ('TRANSPORTE', 'Transporte', 'Deslocamentos, transporte público, combustível e manutenção de veículos.', 3),
    ('SAUDE', 'Saúde', 'Consultas, exames, medicamentos e tratamentos.', 4),
    ('EDUCACAO', 'Educação', 'Cursos, mensalidades, materiais e serviços educacionais.', 5),
    ('VESTUARIO', 'Vestuário', 'Roupas, calçados e acessórios.', 6),
    ('LAZER_CULTURA', 'Lazer e cultura', 'Entretenimento, atividades culturais e recreação.', 7),
    ('VIAGENS', 'Viagens', 'Hospedagem, passagens e despesas de viagens.', 8),
    ('CASA_UTILIDADES', 'Casa e utilidades', 'Móveis, utensílios, eletrodomésticos e itens domésticos.', 9),
    ('FAMILIA_DEPENDENTES', 'Família e dependentes', 'Despesas e transferências destinadas a familiares ou dependentes.', 10),
    ('ANIMAIS_ESTIMACAO', 'Animais de estimação', 'Alimentação, higiene, cuidados e serviços para animais.', 11),
    ('SEGUROS', 'Seguros', 'Prêmios e pagamentos de apólices de seguro.', 12),
    ('IMPOSTOS_TRIBUTOS', 'Impostos e tributos', 'Impostos, taxas públicas e tributos.', 13),
    ('TARIFAS_FINANCEIRAS', 'Tarifas e encargos financeiros', 'Tarifas bancárias, juros e encargos financeiros.', 14),
    ('DIVIDAS_EMPRESTIMOS', 'Dívidas e empréstimos', 'Parcelas e pagamentos de empréstimos ou financiamentos.', 15),
    ('OUTRAS_DESPESAS', 'Outras despesas', 'Despesas não enquadradas nas demais categorias.', 16),
    ('SALARIO', 'Salário e remuneração', 'Salários, remunerações e pagamentos por vínculo de trabalho.', 30),
    ('TRABALHO_AUTONOMO', 'Trabalho autônomo', 'Receitas de serviços ou trabalhos realizados de forma autônoma.', 31),
    ('ATIVIDADE_EMPRESARIAL', 'Atividade empresarial', 'Receitas provenientes de atividade empresarial.', 32),
    ('BENEFICIOS_PREVIDENCIA', 'Benefícios e previdência', 'Benefícios, aposentadorias e pensões recebidos.', 33),
    ('ALUGUEIS_RECEBIDOS', 'Aluguéis recebidos', 'Receitas provenientes de aluguel de bens ou imóveis.', 34),
    ('RENDIMENTOS_INVESTIMENTOS', 'Rendimentos de investimentos', 'Juros, dividendos e outros rendimentos de investimentos.', 35),
    ('OUTRAS_RECEITAS', 'Outras receitas', 'Receitas não enquadradas nas demais categorias.', 36),
    ('INVESTIMENTOS', 'Investimentos', 'Aplicações e movimentações de recursos destinados a investimentos.', 50)
ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    display_order = EXCLUDED.display_order,
    is_active = TRUE;

-- Despesas comuns.
INSERT INTO ops.category_movement_types (category_code, movement_type_code)
SELECT code, 'EXPENSE'
FROM ops.categories
WHERE code IN (
    'ALIMENTACAO', 'MORADIA', 'TRANSPORTE', 'SAUDE', 'EDUCACAO',
    'VESTUARIO', 'LAZER_CULTURA', 'VIAGENS', 'CASA_UTILIDADES',
    'FAMILIA_DEPENDENTES', 'ANIMAIS_ESTIMACAO', 'SEGUROS',
    'IMPOSTOS_TRIBUTOS', 'TARIFAS_FINANCEIRAS', 'OUTRAS_DESPESAS'
)
ON CONFLICT DO NOTHING;

-- Família e dependentes pode representar tanto uma despesa quanto uma transferência.
INSERT INTO ops.category_movement_types (category_code, movement_type_code)
VALUES ('FAMILIA_DEPENDENTES', 'TRANSFER')
ON CONFLICT DO NOTHING;

-- Pagamentos de empréstimos e financiamentos têm natureza própria.
INSERT INTO ops.category_movement_types (category_code, movement_type_code)
VALUES ('DIVIDAS_EMPRESTIMOS', 'DEBT_PAYMENT')
ON CONFLICT DO NOTHING;

-- Categorias de receita.
INSERT INTO ops.category_movement_types (category_code, movement_type_code)
SELECT code, 'INCOME'
FROM ops.categories
WHERE code IN (
    'SALARIO', 'TRABALHO_AUTONOMO', 'ATIVIDADE_EMPRESARIAL',
    'BENEFICIOS_PREVIDENCIA', 'ALUGUEIS_RECEBIDOS',
    'RENDIMENTOS_INVESTIMENTOS', 'OUTRAS_RECEITAS'
)
ON CONFLICT DO NOTHING;

-- Aplicações e resgates ficam na categoria de investimentos; o detalhe da operação
-- (aplicação/resgate) será registrado separadamente em Gold numa etapa posterior.
INSERT INTO ops.category_movement_types (category_code, movement_type_code)
VALUES ('INVESTIMENTOS', 'INVESTMENT')
ON CONFLICT DO NOTHING;

-- Catalogs are read-only for application and pipeline roles; changes go through migrations.
GRANT SELECT ON ops.categories, ops.movement_types, ops.category_movement_types
    TO backend_app, pipeline;
REVOKE INSERT, UPDATE, DELETE ON ops.categories, ops.movement_types,
    ops.category_movement_types FROM PUBLIC, backend_app, pipeline;
