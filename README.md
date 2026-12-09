# Universidade de Brasília – UnB <br>Faculdade de Ciências e Tecnologias em Engenharia – FCTE <br> Tópicos Especiais de Engenharia de Software (FGA0134)<br> Semestre 2026.2 <br> <br> <div align="center">Challenge 2 - Equipe Andromeda</div>


Consulte a [documentação detalhada da arquitetura](docs/arquitetura.md) para
entender os componentes, os fluxos de dados e o estado atual das integrações.

Veja também as [telas de receitas, pessoas e questionário no perfil](docs/receitas-e-pessoas.md).

## 1. Resumo

O **FinApp** é uma aplicação web acadêmica para gestão e análise financeira pessoal. O sistema recebe extratos bancários em CSV, OFX e PDF, padroniza as transações e prepara os dados para classificação por regras e técnicas de Machine Learning e apresentação em dashboards.

O projeto também prevê um ciclo de vida de Machine Learning: preparação e versionamento de datasets, treinamento, avaliação, registro e promoção de modelos, reclassificação de transações e monitoramento. As correções de categorias realizadas pelos usuários poderão ser utilizadas como feedback para novos treinamentos, respeitando o consentimento e os cuidados previstos para dados financeiros pessoais.

**Estado atual desta branch:** upload autenticado para Bronze/SILO, acompanhamento pela interface e DAG `raw_to_silver` implementados. A Silver fica no PostgreSQL, com datas, nomes e valores normalizados, rastreabilidade, deduplicação e `categoria = NULL`. O questionário financeiro está integrado ao backend e à área autenticada, com histórico persistido. A DAG `silver_to_gold` é acionada por eventos da Silver e grava classificações de forma idempotente quando um modelo MLflow compatível é configurado; sem modelo, a tarefa é ignorada sem escrever resultados.

**Entrega para quem fará a Gold:** consulte o [guia Bronze → Silver e contrato de integração](docs/bronze-silver-handoff.md). Ele contém os comandos de inicialização e teste, migração de instalações existentes, a consulta dos dados e o evento do Airflow. No Windows, `Iniciar Medallion.cmd` prepara as credenciais locais e inicia os serviços necessários com Docker Desktop aberto.

## 2. Tecnologias Utilizadas

<div align="center">

| Tecnologia | Versão / configuração | Responsabilidade |
|:---:|:---:|---|
| **Python** | 3.12 nas imagens de Airflow e MLflow | Linguagem utilizada no backend, nas tarefas de dados e no treinamento de modelos. |
| **FastAPI** | Conforme `backend/requirements.txt` | API da aplicação, autenticação, acesso aos dados operacionais e comunicação com os serviços. |
| **Next.js** | Conforme `frontend/package.json` | Interface web da aplicação. |
| **PostgreSQL** | 16 | Banco relacional que armazena os dados da aplicação e os metadados das ferramentas. |
| **Apache Airflow** | 2.10.5 – LocalExecutor | Orquestração, agendamento e execução dos pipelines por meio de DAGs. |
| **MLflow** | 2.20.3 | Rastreamento de experimentos, métricas, parâmetros, artefatos e registro de modelos. |
| **SILO** | `pgsty/silo` | Armazenamento de objetos compatível com a API S3. |
| **boto3** | Dependência Python | Cliente utilizado para acessar os buckets S3 a partir do backend e do Airflow. |
| **Docker** | Docker Engine | Empacotamento e execução dos serviços em containers. |
| **Docker Compose** | Compose v2 | Orquestração dos serviços e definição das dependências entre containers. |
| **pgAdmin** | `dpage/pgadmin4` | Interface gráfica para administração do PostgreSQL. |

<div align="center">Tabela 1 – Tecnologias utilizadas</div>

</div>

**Observação sobre o armazenamento:** o serviço do Compose permanece nomeado `minio` para preservar as configurações existentes, mas a imagem utilizada é o **SILO** (`docker.io/pgsty/silo`). Não se trata da imagem original do MinIO. O endpoint S3 interno da rede Docker é `http://minio:9000`.

## 3. Arquitetura do Sistema

O projeto utiliza uma arquitetura com separação entre interface, API, orquestração de dados, armazenamento e ciclo de vida de Machine Learning.

```text
                           Usuário
                              |
                              v
                    Frontend – Next.js
                       localhost:3000
                              |
                              v
                     Backend – FastAPI
                       localhost:8000
                       /            \
                      v              v
             PostgreSQL / finapp   SILO / S3
             schemas ops           bucket bronze
             silver e gold         bucket quarantine
                      ^              ^
                      |              |
                      +------ Airflow 2.10.5 ------+
                              LocalExecutor       |
                         /                       \
                        v                         v
               Processamento de dados       Ciclo de vida de ML
               bronze -> silver -> gold     datasets -> treino
                        |                         |
                        +-----------+-------------+
                                    |
                                    v
                              MLflow 2.20.3
                           Tracking / Registry
                                    |
                       +------------+------------+
                       v                         v
                PostgreSQL / mlflow        SILO / bucket mlflow

          PostgreSQL / airflow: metadados internos do Airflow
          SILO / datasets: dados públicos, sintéticos e preparados
```

### 3.1. Frontend – Next.js

O frontend oferece cadastro, login, envio de extratos e questionário de perfil
na área autenticada. Dashboard e visualização/correção de transações ainda
serão construídos. O frontend se comunica com o backend por HTTP e não acessa
diretamente o PostgreSQL, Airflow ou SILO.

### 3.2. Backend – FastAPI

Responsável pela API, autenticação, dados operacionais e comunicação com os serviços de infraestrutura. No fluxo de importação, o backend recebe os arquivos aceitos, armazena o original no bucket `bronze`, registra a importação em `ops.imports` e dispara uma DAG do Airflow. O processamento dos extratos fica a cargo dos pipelines.

### 3.3. Apache Airflow – LocalExecutor

Responsável por orquestrar os processos de engenharia de dados e Machine Learning. O `LocalExecutor` executa tarefas como subprocessos associados ao Scheduler. Não há Redis nem containers independentes de workers nesta configuração. O paralelismo foi limitado para reduzir o consumo de memória no ambiente local.

Serviços do Compose:

- `airflow-init`: aplica as migrações do banco de metadados e cria o usuário administrador, caso ainda não exista.
- `airflow-webserver`: disponibiliza a interface web na porta 8080.
- `airflow-scheduler`: agenda e executa as DAGs e gerencia o processamento dos arquivos de DAG.

### 3.4. MLflow

Responsável pelo rastreamento de experimentos e pelo registro de modelos. Os metadados são armazenados no database `mlflow` do PostgreSQL. Os artefatos, como arquivos de modelos e resultados de treinamento, são armazenados no bucket `mlflow` do SILO. O Tracking Server intermedeia o acesso aos artefatos por meio de `--serve-artifacts`.

### 3.5. PostgreSQL

Uma única instância PostgreSQL 16 contém três databases independentes:

- `finapp`: dados da aplicação, organizados nos schemas `ops`, `silver` e `gold`.
- `airflow`: metadados internos do Airflow.
- `mlflow`: experimentos, execuções, métricas e registro de modelos do MLflow.

A separação em databases evita que as ferramentas alterem as tabelas internas umas das outras. Os schemas `ops`, `silver` e `gold` permanecem no mesmo database `finapp` porque a aplicação utiliza uma view que relaciona dados desses schemas.

## 4. Estrutura do Banco de Dados

### 4.1. Organização dos databases e schemas

<div align="center">

| Database | Schema | Finalidade | Principal responsável pela escrita |
|:---:|:---:|---|---|
| `finapp` | `ops` | Dados operacionais: usuários, perfis, importações, correções e estado de alertas. | Backend |
| `finapp` | `silver` | Transações financeiras padronizadas e deduplicadas. | Airflow (`pipeline`) |
| `finapp` | `gold` | Classificações, linhagem de modelos e métricas de monitoramento. | Airflow (`pipeline`) |
| `airflow` | `public` | Tabelas internas de DAGs, tarefas, execuções e configurações do Airflow. | Airflow (`airflow`) |
| `mlflow` | `public` | Experimentos, runs, parâmetros, métricas, tags e versões de modelos. | MLflow (`mlflow`) |

<div align="center">Tabela 2 – Organização lógica do PostgreSQL</div>

</div>

Os schemas `ops`, `silver` e `gold` pertencem ao database `finapp`. Os databases `airflow` e `mlflow` são administrados pelas próprias ferramentas; suas tabelas internas não fazem parte do modelo relacional da aplicação.

### 4.2. Visão geral das tabelas de `finapp`

```text
finapp
├── ops
│   ├── users
│   ├── profiles
│   ├── imports
│   ├── category_corrections
│   ├── categories
│   ├── movement_types
│   ├── alert_state
│   └── category_movement_types
│
├── silver
│   ├── transactions
│   └── import_transactions
│
└── gold
    ├── transaction_category
    ├── model_monitoring
    └── transaction_category_current  (VIEW)
```

<div align="center">Figura 1 – Organização das tabelas e view do database finapp</div>

### 4.3. Schema `ops` – dados operacionais

O schema `ops` concentra os dados de responsabilidade do backend e as ações realizadas pelos usuários. O pipeline tem acesso de leitura e permissões específicas para atualizar o andamento das importações.

#### 4.3.1. Tabela `ops.users`

Armazena os usuários cadastrados e informações necessárias à autenticação e ao consentimento para utilização de correções no treinamento.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `user_id` | `UUID` | Chave primária; gerada por `gen_random_uuid()`. |
| `email` | `TEXT` | Obrigatório e único. |
| `password_hash` | `TEXT` | Hash da senha; obrigatório. |
| `consent_training` | `BOOLEAN` | Obrigatório; padrão `false`. Indica consentimento para utilizar correções no treinamento. |
| `failed_attempts` | `INTEGER` | Obrigatório; padrão `0`. Contador de tentativas de autenticação malsucedidas. |
| `locked_until` | `TIMESTAMPTZ` | Opcional. Data/hora até a qual a conta permanece bloqueada. |
| `created_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |

#### 4.3.2. Tabela `ops.profiles`

Mantém o resultado mais recente do questionário financeiro do usuário em
JSONB. A API autenticada atualiza essa linha quando uma avaliação é enviada.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `user_id` | `UUID` | Chave primária e chave estrangeira para `ops.users.user_id`; exclusão em cascata. |
| `data` | `JSONB` | Obrigatório. Contém os dados do perfil financeiro. |
| `updated_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |

O histórico completo de respostas e resultados fica em `ops.profile_assessments`,
criado pela migration `e6f7a8b9c0d1`. A API publica `GET /profiles/questionnaire`,
`POST /profiles/assessments`, `GET /profiles/assessments` e `GET /profiles/me`.
O questionário tem 20 perguntas, aceita respostas não respondidas e exige pelo
menos 10 respostas válidas para classificar.

#### 4.3.3. Tabela `ops.imports`

Registra cada importação de extrato e mantém a referência ao arquivo original armazenado no bucket `bronze`.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `import_id` | `UUID` | Chave primária; gerada por `gen_random_uuid()`. |
| `user_id` | `UUID` | Obrigatório; FK para `ops.users.user_id`, com exclusão em cascata. |
| `source` | `TEXT` | Obrigatório; valores permitidos: `csv`, `ofx`, `pdf`, `open_finance`. |
| `file_sha256` | `TEXT` | Obrigatório; hash SHA-256 utilizado na deduplicação do arquivo. |
| `bronze_key` | `TEXT` | Obrigatório; chave do objeto no bucket `bronze`. |
| `account_key` | `TEXT` | Obrigatório; padrão `legacy`; identifica a conta de origem nesta versão do contrato. |
| `reference_year` | `INTEGER` | Opcional; ano de referência, limitado a 1900–2100. |
| `attempt` | `INTEGER` | Obrigatório; padrão `0`; contador de tentativas não negativo. |
| `quarantine_key` | `TEXT` | Opcional; localização do objeto rejeitado/quarentenado. |
| `silver_completed_at` | `TIMESTAMPTZ` | Opcional; instante em que o processamento Silver terminou. |
| `status` | `TEXT` | Obrigatório; padrão `received`. Estados permitidos: `received`, `validated`, `processing`, `silver_ready`, `classified`, `done`, `failed`, `rejected`. |
| `error_code` | `TEXT` | Opcional; código associado a falhas ou rejeições. |
| `rows_total` | `INTEGER` | Opcional; quantidade total de linhas analisadas. |
| `rows_inserted` | `INTEGER` | Opcional; quantidade de transações inseridas. |
| `rows_duplicate` | `INTEGER` | Opcional; quantidade de transações duplicadas. |
| `rows_invalid` | `INTEGER` | Opcional; quantidade de linhas inválidas. |
| `period_start` | `DATE` | Opcional; início do período encontrado no extrato. |
| `period_end` | `DATE` | Opcional; fim do período encontrado no extrato. |
| `created_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |
| `updated_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |

**Restrições principais:** `UNIQUE (user_id, file_sha256)` impede a repetição da mesma importação pelo mesmo usuário. O campo `source` possui `CHECK` com os valores permitidos, assim como `status`.

#### 4.3.4. Tabela `ops.category_corrections`

Registra as correções de categoria feitas pelos usuários. Essa tabela preserva a categoria anterior, a nova categoria e, quando disponível, a versão do modelo que gerou a predição corrigida.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `correction_id` | `BIGSERIAL` | Chave primária, autoincrementada. |
| `transaction_id` | `UUID` | Obrigatório; identifica a transação corrigida. |
| `user_id` | `UUID` | Obrigatório; FK para `ops.users.user_id`, com exclusão em cascata. |
| `old_category` | `TEXT` | Opcional; categoria anterior. |
| `new_category` | `TEXT` | Obrigatório; categoria escolhida pelo usuário. |
| `model_version` | `TEXT` | Opcional; versão do modelo cuja predição foi corrigida. |
| `corrected_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |

Índice: `(transaction_id, corrected_at DESC)`, para recuperar as correções mais recentes de uma transação.

#### 4.3.5. Tabela `ops.alert_state`

Armazena o estado de leitura ou resolução de alertas gerados pelo pipeline. O conteúdo analítico do alerta pertence à camada `gold`; esta tabela registra a interação do usuário.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `alert_id` | `UUID` | Chave primária; identifica o alerta correspondente na camada `gold`. |
| `user_id` | `UUID` | Obrigatório; FK para `ops.users.user_id`, com exclusão em cascata. |
| `status` | `TEXT` | Obrigatório; padrão `pending`. Valores permitidos: `pending`, `expected`, `resolved`. |
| `updated_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |

#### 4.3.6. Catálogos de categorias e naturezas

`ops.categories` e `ops.movement_types` mantêm os catálogos controlados pelo
produto. `ops.category_movement_types` relaciona cada categoria às naturezas
permitidas, com chaves estrangeiras e chave primária composta. A migration
semeia os valores iniciais e a API autenticada os consulta por `/catalog`.
Alterações no catálogo devem ser feitas por migration, não por escrita direta
da aplicação.

### 4.4. Schema `silver` – dados padronizados

#### 4.4.1. Tabela `silver.transactions`

Armazena as transações extraídas dos arquivos, após validação, padronização e deduplicação. É a camada intermediária que alimenta as classificações da camada `gold`.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `transaction_id` | `UUID` | Chave primária; gerada por `gen_random_uuid()`. |
| `import_id` | `UUID` | Obrigatório; identifica a importação de origem. |
| `user_id` | `UUID` | Obrigatório; identifica o proprietário da transação. |
| `tx_date` | `DATE` | Obrigatório; data da transação. |
| `description_norm` | `TEXT` | Obrigatório; descrição normalizada. |
| `amount` | `NUMERIC(14,2)` | Obrigatório; receita positiva e despesa negativa. |
| `account_key` | `TEXT` | Obrigatório; padrão `legacy`; identifica a conta de origem. |
| `source_transaction_id` | `TEXT` | Opcional; identificador da transação na fonte, quando disponível. |
| `tx_hash` | `TEXT` | Obrigatório; hash dos dados normalizados da transação. |
| `occurrence` | `INTEGER` | Obrigatório; padrão `1`; diferencia ocorrências legítimas de transações idênticas. |

**Restrição de deduplicação:** `UNIQUE (user_id, tx_hash, occurrence)`. Índices adicionais em `(user_id, tx_date)` e `import_id`.

#### 4.4.2. Tabela `silver.import_transactions`

Preserva a linhagem entre cada linha processada de um arquivo e a transação
canônica resultante. A chave primária é `(import_id, row_number)`, permitindo
que transações deduplicadas continuem associadas a várias importações.
`row_number` deve ser positivo.

### 4.5. Schema `gold` – dados analíticos e resultados de ML

A camada `gold` contém os resultados gerados pelo pipeline. As classificações são append-only: uma reclassificação gera um novo registro, preservando o histórico de predições.

#### 4.5.1. Tabela `gold.transaction_category`

Armazena a categoria atribuída a cada transação, juntamente com informações de confiança e linhagem.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `prediction_id` | `BIGSERIAL` | Chave primária, autoincrementada. |
| `transaction_id` | `UUID` | Obrigatório; identifica a transação classificada. |
| `category` | `TEXT` | Obrigatório; categoria atribuída. |
| `confidence` | `REAL` | Opcional; confiança da classificação. |
| `model_name` | `TEXT` | Obrigatório; nome do modelo ou identificador da regra. |
| `model_version` | `TEXT` | Obrigatório; versão do modelo/regra utilizada. |
| `label_source` | `TEXT` | Obrigatório; valores permitidos: `model` ou `rule`. |
| `pipeline_run_id` | `TEXT` | Obrigatório; identifica a execução do pipeline que produziu a classificação. |
| `predicted_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |

Índice: `(transaction_id, predicted_at DESC)`, utilizado para localizar a predição mais recente.
A combinação `(transaction_id, model_name, model_version)` é única para tornar
as gravações da DAG idempotentes.

#### 4.5.2. Tabela `gold.model_monitoring`

Armazena métricas de monitoramento dos modelos em produção, incluindo a taxa de correção pelos usuários e a proporção de classificações com baixa confiança.

| Coluna | Tipo | Restrições / descrição |
|---|---|---|
| `id` | `BIGSERIAL` | Chave primária, autoincrementada. |
| `computed_at` | `TIMESTAMPTZ` | Obrigatório; padrão `now()`. |
| `model_version` | `TEXT` | Obrigatório; versão monitorada. |
| `n_predictions` | `INTEGER` | Obrigatório; quantidade de predições consideradas. |
| `n_corrected` | `INTEGER` | Obrigatório; quantidade de predições corrigidas. |
| `correction_rate` | `REAL` | Obrigatório; taxa de correção. |
| `low_conf_share` | `REAL` | Obrigatório; proporção de predições com baixa confiança. |
| `breached` | `BOOLEAN` | Obrigatório; padrão `false`; indica violação do limite definido. |

#### 4.5.3. View `gold.transaction_category_current`

A view apresenta uma linha por transação, combinando os dados de `silver.transactions`, a predição mais recente de `gold.transaction_category` e a correção mais recente de `ops.category_corrections`.

A regra central é:

```text
Categoria exibida = correção mais recente do usuário, se existir;
                    caso contrário, predição mais recente da gold.
```

Assim, uma correção feita pelo usuário prevalece sobre a classificação do modelo sem modificar a tabela `gold`. A view também expõe informações de linhagem, confiança, versão do modelo e execução do pipeline.

### 4.6. Relacionamentos principais

```text
ops.users
  │
  ├── 1:N ── ops.imports
  │             │
  │             └── import_id ── silver.transactions
  │
  ├── 1:1 ── ops.profiles
  │
  ├── 1:N ── ops.category_corrections
  │                         │
  │                         └── transaction_id ── silver.transactions
  │
  └── 1:N ── ops.alert_state

silver.transactions
  │
  ├── 1:N ── gold.transaction_category
  │
  └── 1:1 na view ── gold.transaction_category_current
```

**Observação:** `silver.transactions.import_id`, `silver.transactions.user_id`, `gold.transaction_category.transaction_id` e `ops.category_corrections.transaction_id` são identificadores de relacionamento definidos no modelo. Nem todos possuem uma constraint de chave estrangeira no DDL atual. A relação da view é construída por esses identificadores.

### 4.7. Regras de responsabilidade e permissões

| Papel | Permissões principais |
|---|---|
| `backend_app` | Lê e escreve em `ops`; somente consulta `silver` e `gold`. |
| `pipeline` | Consulta `ops`; atualiza somente colunas de andamento de `ops.imports`; lê e escreve em `silver` e `gold`. |
| `airflow` | Proprietário e administrador do database `airflow`. |
| `mlflow` | Proprietário e administrador do database `mlflow`. |
| `finapp` | Usuário administrador utilizado na inicialização da instância e dos schemas. |

A regra de negócio é: **o backend não escreve em `gold`; a camada `gold` é produzida pelo pipeline.** As ações dos usuários ficam em `ops`, e a view `gold.transaction_category_current` combina as correções com as predições.

## 5. Armazenamento de Objetos – SILO

O SILO disponibiliza armazenamento compatível com S3. Os quatro buckets são criados pelo serviço pontual `silo-init`, que verifica se cada bucket já existe antes de criá-lo.

| Bucket | Conteúdo previsto |
|---|---|
| `bronze` | Arquivos originais de extratos enviados pelos usuários, sem alteração pelo pipeline. |
| `quarantine` | Arquivos inválidos ou que não puderam ser processados. |
| `datasets` | Dados sintéticos, públicos, dados da equipe, feedback pseudonimizado, datasets limpos e datasets curados/versionados. |
| `mlflow` | Artefatos de experimentos, arquivos de modelos treinados e resultados registrados pelo MLflow. |

<div align="center">Tabela 3 – Buckets do armazenamento de objetos</div>

O endpoint interno utilizado pelos containers é `http://minio:9000`. O console administrativo fica disponível em `http://localhost:9001`.

## 6. Como Executar o Projeto

### 6.1. Requisitos

- Git.
- Docker Engine com Docker Compose v2, ou Docker Desktop com integração WSL habilitada.
- `make` disponível no terminal Linux/WSL.
- OpenSSL, utilizado pelo comando `make keys`.
- Memória suficiente para executar simultaneamente PostgreSQL, Airflow, MLflow, backend e frontend. Durante treinamentos, recomenda-se evitar outros serviços pesados.

### 6.2. Clonar o repositório

```bash
git clone <URL_DO_REPOSITORIO>
cd Challenge2_andromeda
```

### 6.3. Configurar as variáveis de ambiente

Copie o arquivo de exemplo:

```bash
cp .env.example .env
```

Edite o `.env` e substitua todos os valores `CHANGE_ME` por credenciais locais fortes. No Linux/WSL, configure `AIRFLOW_UID` com o resultado de:

```bash
id -u
```

Gere as chaves de desenvolvimento após construir a imagem do Airflow:

```bash
make build
make keys
```

Copie os valores gerados para `AIRFLOW_FERNET_KEY`, `AIRFLOW_SECRET_KEY` e `JWT_SECRET` no `.env`. Gere essas chaves uma vez para o ambiente e mantenha-as estáveis. A Fernet key protege informações criptografadas pelo Airflow; substituí-la sem procedimento de rotação pode impedir a descriptografia de valores já armazenados.

O comando `make keys` não gera as senhas do PostgreSQL, pgAdmin, SILO ou administrador do Airflow. Defina esses valores manualmente no `.env`.

### 6.4. Validar a configuração

```bash
make config
```

Esse comando combina e valida `docker-compose.yml`, `docker-compose.backend.yml` e `docker-compose.frontend.yml`, sem iniciar os containers.

### 6.5. Subir o ambiente completo

```bash
make up
```

O comando constrói as imagens necessárias e inicia todos os serviços: PostgreSQL, pgAdmin, SILO, inicialização dos buckets, MLflow, Airflow, backend e frontend.

Os serviços `silo-init` e `airflow-init` são tarefas de inicialização. É esperado que terminem com código de saída `0`; eles não precisam permanecer em execução.

Antes de usar os endpoints de perfil em uma instalação, aplique as migrations:

```bash
make migrate
```

Para classificar automaticamente após o processamento Silver, defina
`FINAPP_CLASSIFIER_MODEL_URI`, `FINAPP_CLASSIFIER_MODEL_NAME` e
`FINAPP_CLASSIFIER_MODEL_VERSION` no `.env`.
O modelo MLflow deve receber um DataFrame com a coluna `nome` e produzir uma
categoria ativa por transação (coluna `category` ou sequência de códigos);
`confidence` é opcional. A DAG fica ativa, mas não gera predições sem a URI do
modelo. Em instalações que já tinham a DAG pausada, execute uma vez
`make dags-unpause-classifier` após atualizar o código.

### 6.6. Conferir os serviços

```bash
make ps
```

Acesse os endereços indicados na seção [Portas e endereços locais](#7-portas-e-enderecos-locais). Para o Airflow, utilize `AIRFLOW_ADMIN_USERNAME` e `AIRFLOW_ADMIN_PASSWORD`. Para pgAdmin, utilize `PGADMIN_EMAIL` e `PGADMIN_PASSWORD`. O SILO utiliza `S3_ACCESS_KEY` e `S3_SECRET_KEY`.

### 6.7. Executar a DAG de integração

A DAG `00_smoke_test` valida a conexão entre Airflow, PostgreSQL, SILO e MLflow. Para habilitá-la e disparar uma execução manual:

```bash
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml"

$COMPOSE exec airflow-scheduler airflow dags unpause 00_smoke_test
$COMPOSE exec airflow-scheduler airflow dags trigger 00_smoke_test
$COMPOSE exec airflow-scheduler airflow dags list-runs -d 00_smoke_test
```

As três tarefas (`check_postgres`, `check_silo` e `check_mlflow_artifacts`) devem terminar em `success`. A interface também permite acompanhar execuções e logs em `http://localhost:8080`.

### 6.8. Testes automatizados

O workflow do GitHub Actions executa testes Python, typecheck do frontend,
validação de importação/ativação das DAGs e testes de integração com PostgreSQL
e SILO temporários em cada pull request para `develop`.

Para executar localmente:

```bash
make test
```

Esse comando roda os testes Python sem serviços externos e o typecheck do
frontend. Com `make up` ativo, valide também a descoberta das DAGs:

```bash
make test-dags
```

Para executar os testes que criam um banco isolado e usam buckets de teste,
inicie PostgreSQL e SILO com `make up`, configure `TEST_ADMIN_URL`,
`TEST_BACKEND_PASSWORD`, `TEST_PIPELINE_PASSWORD` e as variáveis `S3_*` no
terminal e rode:

```bash
make test-integration
```

Use somente credenciais e serviços descartáveis; a fixture cria e remove um
banco `finapp_test_<UUID>` e limpa os objetos S3 do usuário de teste.

## 7. Portas e Endereços Locais

| Serviço | Endereço | Descrição |
|---|---|---|
| Frontend | <http://localhost:3000> | Aplicação web. |
| Backend | <http://localhost:8000> | API FastAPI. |
| Swagger | <http://localhost:8000/docs> | Documentação interativa da API. |
| Airflow | <http://localhost:8080> | Interface de DAGs e execuções. |
| MLflow | <http://localhost:5000> | Tracking Server e Model Registry. |
| pgAdmin | <http://localhost:5050> | Administração do PostgreSQL. |
| SILO API | <http://localhost:9000> | Endpoint S3. |
| SILO Console | <http://localhost:9001> | Console do armazenamento. |
| PostgreSQL | `localhost:5432` | Conexão SQL. |

As portas do Airflow, MLflow e SILO estão vinculadas ao loopback no Compose atual. O ambiente é destinado ao desenvolvimento local; antes de expor serviços a outras máquinas ou redes, revise os mapeamentos de portas, autenticação e firewall.

## 8. Comandos do Makefile

| Comando | Função |
|---|---|
| `make config` | Valida a configuração combinada do Docker Compose. |
| `make build` | Constrói as imagens dos serviços. |
| `make up` | Constrói e inicia todos os serviços em segundo plano. |
| `make down` | Para e remove containers e redes do Compose, preservando os volumes nomeados. |
| `make ps` | Lista os serviços e estados dos containers. |
| `make logs` | Acompanha os logs de todos os serviços. |
| `make logs-airflow` | Acompanha os logs do Webserver e Scheduler. |
| `make logs-mlflow` | Acompanha os logs do MLflow. |
| `make psql` | Abre um terminal `psql` no database definido em `POSTGRES_DB`. |
| `make migrate` | Executa `alembic upgrade` pelo serviço `migrator`; usar somente quando as migrações estiverem alinhadas ao schema existente. |
| `make keys` | Gera chaves de desenvolvimento para Airflow e JWT. |
| `make test` | Executa testes Python sem serviços externos e o typecheck do frontend. |
| `make test-integration` | Executa testes de integração; requer `TEST_*` e S3 descartável. |
| `make test-dags` | Confere importação e ativação automática das DAGs; requer Airflow iniciado. |
| `make dags-unpause-classifier` | Reativa `silver_to_gold` em instalações já existentes que a mantinham pausada. |

**Persistência:** `make down` preserva os volumes. Não utilize `docker compose down -v` ou `docker volume rm` para resolver problemas comuns, pois esses comandos podem apagar dados do PostgreSQL, pgAdmin e SILO.

## 9. Estrutura de Diretórios

```text
Challenge2_andromeda/
├── backend/                    # API FastAPI, autenticação, modelos e serviços
│   └── app/
│       ├── api/                # Rotas e dependências HTTP
│       ├── core/               # Segurança e integração com armazenamento
│       ├── models/             # Modelos SQLAlchemy
│       ├── schemas/            # Schemas de entrada e saída
│       └── services/           # Regras e serviços da aplicação
│
├── frontend/                   # Aplicação Next.js
│
├── airflow/
│   ├── dags/                   # DAGs de orquestração
│   ├── logs/                   # Logs locais do Airflow
│   ├── plugins/                # Plugins customizados
│   └── config/                 # Configurações adicionais
│
├── shared/
│   └── finapp_common/          # Código Python compartilhado
│
├── ml/
│   ├── training/               # Código de treinamento
│   ├── evaluation/             # Avaliação de modelos
│   └── datasets/               # Área local de trabalho com datasets
│
├── docker/
│   ├── postgres/init/          # Scripts de inicialização do PostgreSQL
│   ├── airflow/                # Dockerfile, dependências e init do Airflow
│   ├── mlflow/                 # Dockerfile do MLflow
│   └── silo/                   # Inicialização dos buckets S3
│
├── docs/                       # Documentação do projeto
├── docker-compose.yml          # Infraestrutura compartilhada
├── docker-compose.backend.yml  # Backend e migrações
├── docker-compose.frontend.yml # Frontend
├── Makefile                    # Comandos padronizados
├── .env.example                # Modelo das variáveis de ambiente
└── README.md                   # Documentação principal
```

## 10. Variáveis de Ambiente e Segurança

As variáveis são definidas localmente no arquivo `.env`, que não deve ser versionado. O arquivo `.env.example` apresenta os nomes das variáveis necessárias sem credenciais reais.

Principais grupos:

- **PostgreSQL:** `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` e senhas das roles `AIRFLOW_DB_PASSWORD`, `MLFLOW_DB_PASSWORD`, `BACKEND_DB_PASSWORD` e `PIPELINE_DB_PASSWORD`.
- **pgAdmin:** `PGADMIN_EMAIL` e `PGADMIN_PASSWORD`.
- **SILO/S3:** `S3_ACCESS_KEY` e `S3_SECRET_KEY`.
- **Airflow:** `AIRFLOW_UID`, `AIRFLOW_ADMIN_USERNAME`, `AIRFLOW_ADMIN_EMAIL`, `AIRFLOW_ADMIN_PASSWORD`, `AIRFLOW_FERNET_KEY` e `AIRFLOW_SECRET_KEY`.
- **Backend:** `JWT_SECRET`.

Não compartilhe o `.env`, senhas, tokens, extratos bancários ou datasets com dados financeiros reais. Utilize apenas dados sintéticos, públicos ou adequadamente anonimizados nos ambientes de desenvolvimento e treinamento.

**Atenção aos volumes existentes:** as variáveis de senha do PostgreSQL são utilizadas na criação inicial do volume. Alterar `POSTGRES_PASSWORD` ou `*_DB_PASSWORD` no `.env` não altera automaticamente as senhas das roles já existentes. Em volumes inicializados, sincronize as senhas no PostgreSQL com `ALTER ROLE` e atualize o `.env` correspondente.

## 11. Desenvolvimento e Colaboração

- Crie branches por funcionalidade ou etapa de implementação.
- Não versione `.env`, logs, caches, `node_modules`, `.next`, arquivos de modelo ou datasets privados.
- Coloque funções reutilizáveis de parsing, taxonomia e classificação em `shared/finapp_common` quando forem compartilhadas entre backend e pipelines.
- O backend é responsável pela API e pelos dados operacionais do schema `ops`.
- Os pipelines executados pelo Airflow processam os dados e escrevem nas camadas `silver` e `gold`.
- Utilize MLflow para registrar parâmetros, métricas, execuções, artefatos e versões de modelos.
- Preserve a separação de permissões entre `backend_app` e `pipeline`.

## 12. Estado do Desenvolvimento

### Implementado e validado

- Ambiente Docker Compose modular para infraestrutura, backend e frontend.
- PostgreSQL 16 com databases `finapp`, `airflow` e `mlflow`.
- Schemas `ops`, `silver` e `gold`, tabelas e permissões da aplicação.
- SILO compatível com S3 e buckets `bronze`, `quarantine`, `datasets` e `mlflow`.
- Imagens de desenvolvimento do Airflow 2.10.5 e MLflow 2.20.3.
- Airflow com LocalExecutor, Scheduler e Webserver.
- MLflow Tracking Server com metadados no PostgreSQL e artefatos no SILO.
- Backend FastAPI e frontend Next.js integrados ao ambiente Docker.
- Serviços de inicialização dos buckets e do banco de metadados do Airflow.
- DAG `00_smoke_test`, com duas execuções bem-sucedidas, validando PostgreSQL, permissões, SILO, experimento MLflow e ciclo de upload/download de artefato.

### Em desenvolvimento / próximas etapas

- Entregue nesta branch: endpoint de importação integrado ao disparo de DAGs, tela de acompanhamento, parsing, normalização e deduplicação pela `raw_to_silver`. Consulte o [contrato de entrega para Gold](docs/bronze-silver-handoff.md).
- Implementados nesta branch: questionário de perfil com histórico e DAG `silver_to_gold`, com persistência idempotente condicionada a um modelo MLflow configurado.
- Preparação e versionamento de datasets de treinamento.
- Treinamento, avaliação, registro e promoção de modelos.
- Backfill de classificações e monitoramento dos modelos.
- Funcionalidades completas de dashboard, consulta de transações e correção de categorias.
- Documentação complementar dos fluxos e onboarding da equipe.

Consulte [`CHANGELOG.md`](CHANGELOG.md) para o resumo das alterações recentes.
