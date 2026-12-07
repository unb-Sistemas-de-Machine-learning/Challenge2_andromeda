# Arquitetura do FinApp

## 1. Referência e estado atual

Este documento toma como base a branch `develop` do repositório online,
revisada no commit `412dfc0` (6 de dezembro de 2026). O backend canônico é
`backend/`; a aplicação não cria nem atualiza tabelas automaticamente ao
iniciar.

| Capacidade | Estado |
|---|---|
| Cadastro, autenticação e sessão | Implementados no backend e usados pelo frontend. |
| Upload de extratos para Bronze e registro em `ops.imports` | Implementados. |
| Processamento Bronze → Silver e linhagem | Implementados pela DAG `raw_to_silver`. |
| Catálogos de categorias e naturezas | Persistidos por migration e consultados pela API. |
| Classificação Silver → Gold | DAG e contrato implementados; eventos Silver disparam a DAG automaticamente, que ignora a execução sem modelo configurado. |
| Perfil financeiro | Questionário legado adaptado à API autenticada, com estado atual em `ops.profiles`, histórico em `ops.profile_assessments` e interface integrada. |
| Monitoramento, dashboards e alertas de produto | Modelo parcialmente preparado; fluxos de consulta/geração ainda futuros. |

O documento descreve o código e o DDL versionados, não o estado de um banco
em execução. Para conhecer o estado aplicado em um ambiente, verifique o
Alembic e as migrations desse banco.

## 2. Visão geral

```mermaid
flowchart LR
    U[Usuário] --> FE[Frontend Next.js]
    FE --> API[Backend FastAPI]
    API --> AUTH[Autenticação]
    API --> IMP[Importações]
    API --> CAT[Catálogos]
    API --> PROF[Área de perfis]
    AUTH --> OPS[(PostgreSQL finapp)]
    IMP --> OPS
    CAT --> OPS
    PROF --> OPS
    IMP --> BRONZE[(SILO / bronze)]
    BRONZE --> DAG[Airflow: raw_to_silver]
    DAG --> SILVER[(PostgreSQL / silver)]
    SILVER --> CLASSIFY[Airflow: silver_to_gold]
    CLASSIFY --> GOLD[(PostgreSQL / gold)]
    GOLD --> VIEW[transaction_category_current]
    AIR[Airflow] --> MLFLOW[MLflow]
    MLFLOW --> OBJ[(SILO / mlflow)]
```

O database `finapp` guarda os schemas da aplicação `ops`, `silver` e `gold`.
Os metadados do Airflow e do MLflow usam databases próprios. O SILO oferece
armazenamento de objetos compatível com S3, incluindo os buckets `bronze`,
`quarantine`, `datasets` e `mlflow`.

## 3. Organização do repositório

| Caminho | Responsabilidade |
|---|---|
| `backend/app/` | API FastAPI, autenticação, importações, catálogos e modelos SQLAlchemy. |
| `backend/migrations/` | Migrations Alembic do database `finapp`. |
| `frontend/` | Interface Next.js de autenticação e envio de extratos; outras áreas ainda serão construídas. |
| `airflow/dags/` | DAGs de verificação e processamento Bronze → Silver. |
| `shared/finapp_common/` | Contratos, parsers, utilitários e SQL compartilhados com API e pipelines. |
| `docker/postgres/init/` | DDL inicial e configuração de schemas/roles para ambiente novo. |
| `tests/` | Testes de integração e dos parsers. |
| `scripts/` | Inicialização e verificação de contratos/pipelines. |

`backend/` é o único backend da arquitetura descrita aqui. Este checkout
também pode conter `src/backend/`, proveniente de uma implementação anterior
de questionário de perfil. Esse código não faz parte da `develop` online nem
do backend inicializado pelo Compose. Não conecte seus modelos ou migrations
diretamente à aplicação atual: eles usam contratos distintos e precisam ser
adaptados antes de qualquer reaproveitamento.

## 4. Backend e interfaces

### 4.1 API atual

A aplicação é criada em `backend/app/main.py`. As rotas registradas hoje
atendem:

- `/auth`: cadastro, login, logout e usuário autenticado;
- `/imports`: envio e acompanhamento de importações;
- `/catalog`: consulta autenticada de categorias e naturezas de movimentação;
- `/profiles/questionnaire`: perguntas e alternativas do questionário;
- `/profiles/assessments`: envio de respostas e consulta do histórico do usuário;
- `/profiles/me`: perfil atual do usuário;
- `/health`: verificação básica da API.

A autenticação usa um cookie HTTP-only com JWT. As rotas privadas identificam
o usuário por `get_current_user`; não devem aceitar um `user_id` fornecido
pelo cliente como autoridade para selecionar dados do usuário.

O backend recebe o arquivo original, registra sua localização Bronze e
metadados em `ops.imports`, e aciona o fluxo do Airflow. O processamento de
linhas e a escrita na Silver pertencem ao pipeline, não à API.

### 4.2 Interface atual e futura

O frontend contempla cadastro/login, envio de extratos e questionário de perfil
na área autenticada. Dashboards e consulta/correção de transações continuam
futuros. O frontend acessa os dados somente pela API, nunca diretamente o
PostgreSQL, o Airflow ou o SILO.

### 4.3 Perfil financeiro

O fluxo adapta o questionário legado de 20 perguntas, exige pelo menos 10
respostas válidas e armazena cada avaliação em `ops.profile_assessments`;
`ops.profiles.data` mantém o resultado mais recente. Toda consulta e gravação
privada usa a identidade da sessão autenticada. A interface chama a API para
carregar as perguntas, enviar respostas e consultar o histórico.

O código legado em `src/backend/` pode servir como referência de regras ou
perguntas, mas não como implementação plugável: ele pertence a outra
aplicação, com esquema, autenticação e identificadores diferentes. Qualquer
regra reaproveitada deve ser portada para `backend/` e validada contra o
contrato UUID da `develop`.

## 5. Persistência

### 5.1 Schemas e responsabilidades

| Schema | Conteúdo principal | Escrita principal |
|---|---|---|
| `ops` | Usuários, perfis, histórico de avaliações, importações, correções, estado de alertas e catálogos. | Backend; o pipeline atualiza apenas campos autorizados de importação. |
| `silver` | Transações normalizadas e relação entre linhas importadas e transações canônicas. | Airflow/pipeline. |
| `gold` | Predições, resultados analíticos e monitoramento. | Pipeline; a DAG de classificação grava predições idempotentes quando o modelo estiver configurado. |

Os schemas são namespaces no database `finapp`. `airflow` e `mlflow` são
databases independentes, pertencentes às respectivas ferramentas.

### 5.2 Entidades

#### `ops`

- `users`: usuários identificados por UUID, credenciais em hash e consentimento.
- `profiles`: uma linha por usuário; `data JSONB` contém o resultado atual do
  questionário e `updated_at` registra sua atualização.
- `profile_assessments`: histórico append-only de respostas e resultados,
  com versão do questionário e data da avaliação.
- `imports`: origem, hash do arquivo, chave Bronze, estado, tentativas,
  quarentena e contagens do processamento. As origens incluem `csv`, `ofx`,
  `pdf` e `open_finance`; os estados incluem `received`, `validated`,
  `processing`, `silver_ready`, `classified`, `done`, `failed` e `rejected`.
- `category_corrections`: correções humanas e versão do modelo, quando
  disponível.
- `alert_state`: estado de interação do usuário com alertas.
- `categories` e `movement_types`: catálogos versionados por migration.
- `category_movement_types`: associação muitos-para-muitos entre categorias
  e naturezas permitidas.

Os catálogos são consultados pelas rotas autenticadas de `/catalog`.
Alterações de catálogo são realizadas por migrations, não por endpoints de
escrita da aplicação.

#### `silver`

- `transactions`: data, descrição normalizada, valor, usuário, hash e
  ocorrência para deduplicação; também registra a conta e, quando existe, o
  identificador da transação na fonte.
- `import_transactions`: associa cada linha de uma importação à transação
  canônica resultante, preservando a linhagem mesmo quando transações são
  deduplicadas entre arquivos.
- `transactions_for_gold`: view de contrato para consumidores da próxima
  etapa analítica; a categoria começa nula neste fluxo.

#### `gold`

- `transaction_category`: histórico append-only de categorias preditas e
  informações de confiança/linhagem.
- `model_monitoring`: métricas agregadas por versão do modelo.
- `transaction_category_current`: view que combina a Silver, a predição mais
  recente e a correção mais recente do usuário.

A DAG `silver_to_gold` é acionada por eventos do dataset Silver, lê transações
sem predição para o modelo/versão configurados, valida os resultados contra
categorias ativas e grava de forma idempotente. Sem URI de modelo, a tarefa é
ignorada e o Gold permanece inalterado; com modelo, nome e versão configurados,
a DAG classifica automaticamente. Correções de categoria e consulta analítica
de produto continuam fora do escopo implementado.

### 5.3 DDL e migrations

O DDL de referência é distribuído entre:

- `docker/postgres/init/02-tables.sql`, que cria a estrutura base em
  instalações novas;
- `shared/finapp_common/sql/bronze_silver_v1.sql`, aplicado pela migration
  `c8a7d9012e34`, que acrescenta metadados, linhagem e o contrato da Silver;
- `shared/finapp_common/sql/category_catalog_v1.sql`, aplicado pela migration
  `d4e6f8a0b2c4`, que cria e semeia os catálogos.

Os modelos SQLAlchemy em `backend/app/models/` representam as tabelas
utilizadas pela aplicação. As migrations/DDL são a fonte para a estrutura
efetivamente aplicada; mantenha colunas, constraints e índices coerentes
entre ambos. A aplicação não executa `alembic upgrade` no startup.

Antes de aplicar migrations a um banco com dados importantes, confirme o
ambiente e faça backup. O projeto usa PostgreSQL e recursos específicos como
UUID, JSONB e schemas.

## 6. Fluxos ponta a ponta

### Implementado: autenticação e ingestão Bronze → Silver

```text
Frontend
  -> cadastro/login e cookie de sessão
  -> envio do extrato à API
  -> objeto original no SILO / bronze
  -> registro em ops.imports
  -> DAG raw_to_silver
  -> normalização e deduplicação
  -> silver.transactions + silver.import_transactions
```

Arquivos ambíguos ou incompatíveis podem ser rejeitados ou encaminhados à
quarentena, conforme o parser e o fluxo de ingestão. O estado e as contagens
da importação permitem acompanhar o processamento.

### Implementado, condicionado a modelo: classificação

```text
silver.transactions_for_gold
  -> evento de dataset da DAG raw_to_silver
  -> DAG silver_to_gold (ativa; ignora execução sem modelo)
  -> validar contra ops.categories ativas
  -> gold.transaction_category
  -> gold.transaction_category_current
```

Configure `FINAPP_CLASSIFIER_MODEL_URI`, `FINAPP_CLASSIFIER_MODEL_NAME` e
`FINAPP_CLASSIFIER_MODEL_VERSION` para executar o fluxo. O modelo deve aceitar
um DataFrame com a coluna `nome` e produzir uma categoria por transação
(coluna `category` ou sequência de códigos), com `confidence` opcional.

### Implementado: perfil financeiro

```text
Usuário autenticado
  -> /profiles/questionnaire, /profiles/assessments, /profiles/me
  -> ops.profile_assessments (histórico) e ops.profiles.data (JSONB atual)
  -> componente ProfileQuestionnaire
```

O perfil não compartilha o esquema nem a autenticação da aplicação legada em
`src/backend/`; as regras do questionário foram portadas para a API canônica.

## 7. Segurança e privacidade

- Nunca armazenar senha em texto claro; usar os mecanismos de hash do backend.
- Derivar o usuário das credenciais autenticadas em todos os recursos privados.
- Não registrar tokens, senhas, extratos ou dados financeiros sensíveis em
  logs, exemplos ou commits.
- Restringir os grants do pipeline: ele deve atualizar somente os campos
  operacionais autorizados e escrever nas camadas de dados sob sua
  responsabilidade.
- Preservar os originais em Bronze e usar quarentena para arquivos que não
  possam ser processados com segurança.
- Definir consentimento, retenção e minimização de dados antes de usar
  correções ou atributos de perfil em treinamento.

## 8. Verificação e execução local

As migrations devem ser aplicadas explicitamente pelo processo de implantação
ou operação, após configurar as credenciais locais. Para os comandos de
inicialização e integração, consulte o README e o guia
[Bronze → Silver](./bronze-silver-handoff.md).

O CI valida testes Python, typecheck do frontend, importação/ativação de DAGs e
integração contra PostgreSQL e SILO temporários. Localmente, `make test` roda
os testes sem serviços; `make test-dags` requer o Airflow iniciado e
`make test-integration` requer credenciais e serviços descartáveis. Sucesso
local não comprova que um banco remoto foi migrado.

## 9. Próximos passos

1. Manter DDL, migrations, modelos SQLAlchemy e documentação alinhados.
2. Registrar e configurar um modelo MLflow compatível para habilitar
   classificação Silver → Gold.
3. Implementar consultas, correções humanas e dashboards com autorização por
   usuário.
4. Definir política de retenção para histórico de avaliações do perfil.
