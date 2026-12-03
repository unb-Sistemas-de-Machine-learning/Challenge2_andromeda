# Challenge2_andromeda
Challenge 2 - Equipe Andrômeda - Sistemas de Machine Learning 2026/02

## Importação de extratos PDF para MySQL

Envie um **extrato bancário ou fatura de cartão** com texto selecionável. O sistema extrai
**destinatário, valor e data**, apresenta os lançamentos para revisão e grava os registros
confirmados em MySQL. A tela permite corrigir, adicionar e remover lançamentos antes de salvar.
Esta funcionalidade não classifica despesas nem implementa autenticação.

### Executar localmente (PowerShell)

Requisitos: Python 3.12+, [uv](https://docs.astral.sh/uv/) e MySQL 8.4 (instalado ou Docker).

```powershell
uv sync --locked
Copy-Item .env.example .env
# Edite DATABASE_URL no .env para seu banco/usuário/senha.
```

Use um banco exclusivo `andromeda`, com charset `utf8mb4` e permissão para criar tabelas,
ler e inserir registros. Credenciais com caracteres especiais precisam ser codificadas
na URL de conexão. Não versione o `.env`.

Se preferir MySQL via Docker, configure as senhas `MYSQL_*` no `.env`, mantenha
`DATABASE_URL` consistente com elas e execute:

```powershell
docker compose up -d --wait mysql
```

Se já existir MySQL na porta 3306, use esse servidor ou configure `MYSQL_PORT=3307`
e atualize a porta em `DATABASE_URL` antes de iniciar o container.

Crie as tabelas explicitamente e inicie a aplicação:

```powershell
$env:PYTHONPATH = 'src/backend'
uv run python -m app.database.init_db
uv run uvicorn app.main:app --app-dir src/backend --host 127.0.0.1 --port 8000
```

Abra [a tela de importação](http://127.0.0.1:8000) ou [a documentação da API](http://127.0.0.1:8000/docs).
Use `examples/extrato_ficticio.pdf` para uma demonstração: devem aparecer **4 lançamentos**;
o saldo não deve aparecer como transação. Para regenerar o exemplo: `uv run python scripts/generate_pdf_example.py`.

### Formatos suportados e limites

- PDF com texto selecionável, até 10 MiB e 50 páginas por padrão; configurável no `.env`.
- Tabelas com bordas, cabeçalhos Data, Destinatário/Descrição/Histórico/Estabelecimento/Favorecido
  e Valor. Uma coluna separada de saldo é ignorada. Descrições quebradas dentro da célula são unidas.
- Linhas textuais no formato `02/12/2026 Mercado Central 1.234,56`, com data no início e
  um único valor monetário no final. Duas quantias na mesma linha, como valor e saldo sem
  tabela reconhecida, geram aviso em vez de escolher uma arbitrariamente.
- Datas `DD/MM/AAAA`, `AAAA-MM-DD` ou `DD/MM` com ano informado pelo usuário.
  O ano informado vale para todas as datas incompletas: revise faturas que cruzam o ano.
- Valores brasileiros: `1.234,56`, `R$ 12,30`, `-12,30`, `12,30 D`, `12,30 C`.
  D é negativo, C é positivo; sem marcador, o sinal original é preservado.
  O sistema não presume que todo valor positivo seja receita ou despesa.
- Saldo, total, subtotal e limite são excluídos quando identificados como resumo.
- Até 5.000 lançamentos por lote. A revisão é necessária, pois layouts bancários variam:
  não há garantia de reconhecer todo lançamento de qualquer banco.
- PDFs de imagem, protegidos por senha, colunas de débito/crédito separadas, múltiplas moedas
  e descrições em várias linhas fora de tabelas não têm adaptadores específicos nesta versão.
  OCR não está implementado. Nenhum modelo externo recebe o PDF.

### API

| Método | Rota | Comportamento |
|---|---|---|
| POST | `/api/extratos/preview` | Multipart `arquivo` e `ano_referencia` opcional. Retorna SHA-256, páginas, lançamentos e avisos; não grava no banco. |
| POST | `/api/extratos` | Recebe os lançamentos revisados em JSON e salva o lote completo. |
| GET | `/api/extratos/{id}` | Consulta a importação e suas transações persistidas. |
| GET | `/health` | Verifica o processo HTTP, sem testar o banco. |

Exemplo de confirmação (use o hash retornado pelo preview):

```json
{
  "arquivo_sha256": "<SHA-256 retornado pelo preview>",
  "revisado": true,
  "transacoes": [
    {"destinatario": "Mercado Central", "valor": "-1234.56", "data": "2026-12-02"}
  ]
}
```

Valores no JSON são **strings decimais com ponto**, para preservar centavos sem usar float.
Na tela, pode-se usar vírgula, sem separador de milhar. `201` indica gravação, `409` indica
PDF já importado, `413` excesso de tamanho, `422` entrada inválida ou extração impossível,
`503` indisponibilidade/configuração do banco. Falhas na gravação revertem todo o lote.

### Banco e integração com as demais branches

`transacoes` contém `id`, `importacao_id`, `ordem`, **`destinatario VARCHAR(255)`**,
**`valor DECIMAL(15,2)`** e **`data DATE`**. `importacoes_extrato` contém o hash único do
arquivo e a data de criação. As tabelas usam InnoDB e utf8mb4. O PDF original e seu nome
não são arquivados pela aplicação; o upload pode passar pelo spool temporário do framework.

O hash bloqueia a reimportação dos mesmos bytes, inclusive requisições concorrentes.
Não elimina compras legítimas iguais dentro de um extrato. PDFs diferentes com períodos
sobrepostos exigem revisão: não existe deduplicação por transação entre documentos.
O hash enviado na confirmação identifica o lote informado pelo cliente; não é assinatura
nem comprovação de origem. A API aceita registros corrigidos/adicionados manualmente.

A branch parte de `develop`, que só continha README. O módulo está em
`src/backend/app/modules/extratos`, seguindo a organização de `feat/cadastro_login`.
Ao integrar, mantenha um único `Base`, engine e provedor de sessão; registre o router de
extratos no `app.main` compartilhado. Reconcilie `core/config.py`, `database/connection.py`
e `database/models/__init__.py`; a autenticação não foi copiada nem reparada nesta branch.

**Uso local:** mantenha o servidor em `127.0.0.1`. Antes de disponibilizar a múltiplos usuários,
integre autenticação e associação de cada importação ao usuário, filtre consultas e ajuste
a unicidade do hash por usuário. O armazenamento adaptativo de ML também precisará desse
escopo. Não publique este protótipo sem esse isolamento: os endpoints atuais não têm login.
`init_db` só cria tabelas ausentes; evolução de esquema existente deve usar migrações.

### Verificação

```powershell
uv run pytest -q
uv run ruff check src/backend scripts/generate_pdf_example.py tests/pdf_import
uv run ruff format --check src/backend scripts/generate_pdf_example.py tests/pdf_import
```

Os testes comuns usam SQLite em memória apenas para o contrato HTTP. Os testes MySQL
exercitam upload/gravação/consulta, DECIMAL/DATE/Unicode, rollback e duplicação concorrente.
Para executá-los, forneça um **banco vazio e descartável**, com nome iniciado por
`andromeda_test_`. As tabelas de teste são removidas ao final:

```powershell
$env:TEST_MYSQL_URL = 'mysql+pymysql://usuario:senha@127.0.0.1:3306/andromeda_test_pdf?charset=utf8mb4'
uv run pytest -q
Remove-Item Env:TEST_MYSQL_URL
```

Sem essa variável, apenas os três testes de integração MySQL são marcados como não executados.
Os PDFs dos testes são fictícios. Validação com um PDF real anonimizado do banco/cartão
alvo ainda é necessária antes de afirmar compatibilidade com seu layout.

Referências de implementação: [UploadFile / FastAPI](https://fastapi.tiangolo.com/tutorial/request-files/),
[extração com pdfplumber](https://github.com/jsvine/pdfplumber) e
[dialeto MySQL do SQLAlchemy](https://docs.sqlalchemy.org/en/20/dialects/mysql.html).
