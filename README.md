# Challenge2_andromeda
Challenge 2 - Equipe Andrômeda - Sistemas de Machine Learning 2026/02

Documentação: [como funciona a importação de PDF, OFX e CSV](docs/funcionamento-importacao-extratos.md).

## Importação de extratos PDF, OFX e CSV para MySQL

Envie um **extrato bancário ou fatura de cartão em PDF, OFX ou CSV**. O sistema extrai
**destinatário, valor e data**. OFX e CSV com campos reconhecidos são validados e gravados
automaticamente em MySQL. Para o layout PDF de extrato de conta Nubank reconhecido, confere
os totais de cada grupo, as entradas/saídas do período e os saldos, e **grava automaticamente
no MySQL**. A tela mostra os registros persistidos; reenviar o mesmo arquivo recupera a importação
existente sem duplicar. Outros layouts PDF reconhecidos pelo leitor genérico exigem revisão;
nesses casos, a tela permite corrigir, adicionar e remover lançamentos antes de salvar.
Esta funcionalidade não classifica despesas nem implementa autenticação.

### Executar localmente (PowerShell)

**Para abrir a aplicação no Windows, dê dois cliques em `Iniciar Andromeda.cmd`.**
Ele prepara as tabelas, inicia o servidor em segundo plano e abre `http://127.0.0.1:8000`.
Não abra `src/backend/app/static/index.html` para operar o sistema: o upload depende da API.
Se MySQL Server já estiver instalado e não existir `.env` nem `DATABASE_URL` no ambiente,
o iniciador cria uma instância exclusiva do projeto em `127.0.0.1`, na primeira porta
disponível de 3307 a 3327, e o banco `andromeda_pdf`. A senha é gerada localmente e a conexão
é escrita no `.env` (ignorado pelo Git). O MySQL existente na porta 3306 não é alterado.
Os dados persistem em `data/private/local-mysql/data`; não apague essa pasta para reiniciar.
Os dados e as credenciais não devem ser enviados ao GitHub nem compartilhados.
Uma configuração própria em `.env` ou `DATABASE_URL` tem prioridade: use os passos abaixo
para conectar a outro servidor ou ao Docker. Sem conexão com o banco, a gravação retorna erro;
a aplicação não informa sucesso sem persistir os dados.
O iniciador exige `uv` instalado, registra logs em `artifacts/local-server/server.log` e
reutiliza o servidor se já estiver ativo na porta 8000. O comando de terminal abaixo
continua disponível para executar em primeiro plano e encerrar com Ctrl+C.

Requisitos: Python 3.12+, [uv](https://docs.astral.sh/uv/) e MySQL 8.4 (instalado ou Docker).
Para configurar manualmente, copie o exemplo **somente se ainda não existir `.env`**:

```powershell
uv sync --locked
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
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

- Todos os formatos: até 10 MiB e 5.000 transações. Para PDF, texto selecionável e até
  50 páginas por padrão. Limites de bytes e páginas configuráveis no `.env`.
- **OFX:** formatos 1.x (SGML) e 2.x (XML) de conta bancária ou cartão em BRL. Lê
  `DTPOSTED`, `TRNAMT` e `NAME` (ou `MEMO` quando não há nome). Preserva a data do banco,
  sem converter o dia pelo fuso, e o sinal de `TRNAMT`. Saldos não viram transações.
  `FITID` é obrigatório; repetição dentro da conta no mesmo extrato é rejeitada.
  OFX de investimentos, correções de transações e conversões de moeda não são suportados.
- **CSV:** cabeçalho na primeira linha não vazia (ou após `sep=;`, `sep=,` ou `sep=` + tab).
  Aceita UTF-8 com/sem BOM, Windows-1252 e UTF-16 com BOM; separadores vírgula, ponto e
  vírgula ou tabulação, campos entre aspas e descrições em várias linhas.
  Cabeçalhos reconhecidos incluem `Data`, `Descrição`/`Destinatário`/`Histórico`/`Favorecido`
  e `Valor`, além de `date`, `title`/`description`/`payee` e `amount`.
  Também aceita `Débito` e `Crédito` separados (magnitudes não negativas; somente um
  valor diferente de zero por linha). Uma coluna `Saldo` não substitui `Valor`.
  Valores como `-1.234,56`, `-1234.56`, `12,30 D`, `12.30 C` e `(12,30)` são aceitos.
  `Tipo` opcional aceita C/D, Crédito/Débito ou credit/debit; sem indicador, preserva o sinal.
  Os valores são tratados como reais; se houver coluna `Moeda`/`Currency`, deve ser BRL ou R$.
  Cabeçalhos duplicados, datas inválidas, centavos fracionários, campos ausentes e linhas
  inconsistentes interrompem o arquivo inteiro, sem gravação parcial.
- CSV com metadados antes do cabeçalho ou nomes de coluna diferentes pode exigir adaptação.
  OFX/CSV validam os campos estruturados, mas não fazem conciliação de saldo como o PDF Nubank.
- **Extrato de conta Nubank:** data herdada do grupo diário, colunas posicionadas, descrição
  e operação em múltiplas linhas, destinatário continuado na página seguinte. Entradas são
  positivas e saídas negativas. CPF/CNPJ e dados bancários após o nome são retirados.
  Só há gravação automática quando todos os grupos, os totais e o saldo final conferem.
  Se houver divergência, nenhum registro é gravado. Esse adaptador não é de fatura de cartão Nubank.
- **Leitor genérico (com revisão):** os formatos a seguir são reconhecidos sem garantir
  cobertura completa de um PDF de extrato ou fatura de outro banco.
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
- Até 5.000 lançamentos por lote. Layouts bancários variam: não há garantia de reconhecer
  todo lançamento de qualquer banco. Novos bancos precisam de amostras para adaptar e validar a leitura.
- PDFs de imagem, protegidos por senha, colunas de débito/crédito separadas, múltiplas moedas
  e descrições em várias linhas fora de tabelas (exceto o layout Nubank acima) não têm
  adaptadores específicos nesta versão.
  OCR não está implementado. Nenhum modelo externo recebe o PDF.

Exemplo CSV (duas transações, valores em reais):

```csv
Data;Descrição;Valor
04/12/2026;Mercado fictício;-89,90
05/12/2026;Pix recebido;200,00
```

Em CSV separado por vírgula, coloque valores com vírgula decimal entre aspas ou use
ponto decimal. Datas aceitam `DD/MM/AAAA`, `AAAA-MM-DD` e `DD/MM` com ano informado na tela.

### API

| Método | Rota | Comportamento |
|---|---|---|
| POST | `/api/extratos/importar` | Multipart `arquivo` PDF/OFX/CSV e `ano_referencia` opcional. Grava OFX/CSV validados e PDF Nubank conciliado. Retorna `importado` (201), `ja_importado` (200) ou `revisao_necessaria` (200, PDF genérico sem gravação). |
| POST | `/api/extratos/preview` | Multipart `arquivo` e `ano_referencia` opcional. Retorna SHA-256, páginas, lançamentos e avisos; não grava no banco. |
| POST | `/api/extratos` | Recebe os lançamentos revisados em JSON e salva o lote completo. |
| GET | `/api/extratos/{id}` | Consulta a importação e suas transações persistidas. |
| GET | `/health` | Verifica o processo HTTP, sem testar o banco. |
| GET | `/api/status` | Informa se a conexão e as duas tabelas estão disponíveis para gravação. |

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

`/importar` retorna `extracao` (incluindo `parser`, `conciliado` e `importacao_automatica`)
e `importacao` com os IDs e registros persistidos, ou `null` quando é necessária revisão.
OFX/CSV têm `paginas: 0`, `importacao_automatica: true` e `conciliado: false`; conciliação
se refere à conferência dos totais do PDF Nubank. A decisão de gravar automaticamente vem
do leitor no servidor, não de um campo enviado pelo cliente. O arquivo deve ter extensão
`.ofx` ou `.csv`; PDF é reconhecido também pela assinatura do conteúdo.

Valores no JSON são **strings decimais com ponto**, para preservar centavos sem usar float.
Na tela, pode-se usar vírgula, sem separador de milhar. `201` indica gravação, `409` indica
arquivo já importado na confirmação manual, `413` excesso de tamanho, `422` entrada inválida ou extração impossível,
`503` indisponibilidade/configuração do banco. Falhas na gravação revertem todo o lote.

### Banco e integração com as demais branches

`transacoes` contém `id`, `importacao_id`, `ordem`, **`destinatario VARCHAR(255)`**,
**`valor DECIMAL(15,2)`** e **`data DATE`**. `importacoes_extrato` contém o hash único do
arquivo e a data de criação. As tabelas usam InnoDB e utf8mb4. O arquivo original e seu nome
não são arquivados pela aplicação; o upload pode passar pelo spool temporário do framework.

Para consultar em um cliente MySQL, use host/porta/banco/usuário do `.env` local:

```sql
SELECT data, destinatario, valor
FROM transacoes
ORDER BY importacao_id, ordem;
```

O hash bloqueia a reimportação dos mesmos bytes, inclusive requisições concorrentes.
Não elimina compras legítimas iguais dentro de um extrato. Arquivos diferentes com períodos
sobrepostos podem duplicar transações, inclusive exportações do mesmo extrato em PDF e OFX/CSV.
Não existe deduplicação por transação entre documentos; `FITID` não é persistido nesta versão.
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
uv run ruff check src/backend scripts tests/pdf_import
uv run ruff format --check src/backend scripts tests/pdf_import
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

Sem essa variável, os sete testes de integração MySQL são marcados como não executados.
Os PDFs dos testes são fictícios, incluindo grupos Nubank, quebras de página e divergências
de totais. O fluxo também foi validado localmente com um extrato real de conta Nubank de
10 páginas: 71 lançamentos conciliados, gravados e consultados no MySQL, incluindo reenvio
sem duplicação. O documento real, seus dados e as credenciais não fazem parte do repositório.
Outros bancos/cartões ainda precisam de PDFs de exemplo para validação específica.
OFX e CSV foram testados com arquivos fictícios, incluindo encodings, datas, centavos,
erros de linha e limites. O fluxo pela tela foi verificado com gravação/consulta em MySQL
descartável, proteção contra reenvio e preservação do fluxo PDF.

Referências de implementação: [UploadFile / FastAPI](https://fastapi.tiangolo.com/tutorial/request-files/),
[extração com pdfplumber](https://github.com/jsvine/pdfplumber),
[leitura OFX com ofxparse](https://github.com/jseutter/ofxparse) e
[dialeto MySQL do SQLAlchemy](https://docs.sqlalchemy.org/en/20/dialects/mysql.html).
