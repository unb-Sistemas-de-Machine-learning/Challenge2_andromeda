# FinApp

Aplicação web acadêmica de finanças pessoais da equipe Andromeda (UnB/FCTE, 2026.2). Recebe extratos CSV, OFX e PDF, mantém o original em armazenamento S3 compatível, normaliza transações no PostgreSQL e encaminha dados para classificação. Este documento descreve o código deste checkout e distingue a stack de desenvolvimento da demonstração local com ngrok.

## Estado e funcionalidades

- Cadastro, login, sessão, perfil financeiro e histórico do questionário; importação autenticada, acompanhamento e retry; consulta de transações, associação de pessoas e detecção/estado de alertas. Fontes: `backend/app/main.py`, `backend/app/api/routes/`, `frontend/app/(app)/`.
- Dashboard, transações e alertas possuem caminhos de dados reais. Parâmetros `?estado=` ativam estados demonstrativos em algumas telas; economia, objetivos e recorrentes ainda dependem de dados de protótipo. Fontes: `frontend/app/(app)/dashboard/page.tsx`, `frontend/app/(app)/transacoes/page.tsx`, `frontend/app/(app)/alertas/page.tsx`, `frontend/app/(app)/economia/page.tsx`, `frontend/app/(app)/objetivos/page.tsx`, `frontend/app/(app)/recorrentes/page.tsx`.
- Bronze → Silver e Silver → Gold estão implementados. A demonstração registra o classificador no MLflow isolado e monta os artefatos PII-BR em modo leitura; uma execução Gold foi concluída em 09/12/2026. Fontes: `airflow/dags/raw_to_silver.py`, `airflow/dags/silver_to_gold.py`, `docker-compose.yml`.

## Tecnologias e versões

| Camada | Tecnologia | Versão declarada / origem |
|---|---|---|
| Interface | Next.js, React, Node.js | Next `16.4.6`, React `19.3.1`, Node `>=20.9.0` (`frontend/package.json`) |
| API | Python, FastAPI, Uvicorn | Python `3.12` na imagem; FastAPI `0.165.0`, Uvicorn `0.55.0` (`backend/Dockerfile`, `backend/requirements.txt`) |
| Banco | PostgreSQL | imagem `postgres:16` (`docker-compose.yml`) |
| Orquestração | Apache Airflow | `2.10.5`, `LocalExecutor`, Python `3.12` (`docker-compose.yml`, `docker/airflow/Dockerfile`) |
| ML | MLflow | `2.20.3` (`docker/mlflow/Dockerfile`) |
| Objetos | SILO | imagem `pgsty/silo:RELEASE.2026-11-12T00-00-00Z`; serviço Compose chamado `minio` (`docker-compose.yml`) |
| Gateway da demonstração | Nginx | `1.27-alpine` (`docker-compose.demo.yml`) |

Outras dependências Python estão em `backend/requirements.txt`, `docker/airflow/requirements.txt`, `shared/pyproject.toml` e `pyproject.toml`. Versões em intervalos não representam uma versão única instalada.

## Arquitetura

![Arquitetura da demonstração local](docs/arquitetura-finapp.png)

[Fonte editável Mermaid](docs/arquitetura-finapp.mmd) · [versão vetorial SVG](docs/arquitetura-finapp.svg). O diagrama mostra a **demonstração**, pois nela existe o gateway. O desenvolvimento normal usa os três arquivos `docker-compose.yml`, `docker-compose.backend.yml` e `docker-compose.frontend.yml`: navegador → Next.js em `:3000` e chamadas diretas à API na porta configurada por `BACKEND_PORT` (padrão `8000`); não há gateway. Em ambos, a API conversa com PostgreSQL, SILO e API do Airflow; o Scheduler executa as DAGs; o MLflow usa PostgreSQL para metadados e SILO para artefatos. Fontes: os quatro arquivos Compose, `docker/demo/nginx.conf`, `frontend/lib/api.ts`, `backend/app/services/ingestion.py`.

No desenvolvimento, frontend `3000` é publicado em todas as interfaces; backend, banco, SILO, Airflow e MLflow são publicados em `127.0.0.1` (portas padrão `8000`, `5432`, `9000/9001`, `8080` e `5000`; `.env` pode alterá-las). O pgAdmin `:5050` também é publicado em todas as interfaces pelo Compose base, mas **não estava ativo** na consulta de 09/12/2026. Na demonstração isolada (`finapp_demo`), **somente** o gateway `127.0.0.1:3001→8080` tem porta no host; os outros serviços ficam na rede Docker. `docker-compose.demo.yml` não deve ser combinado com os arquivos da stack normal. Fontes: arquivos Compose.

### Fluxo de importação e classificação

1. A API autentica o usuário, limita o upload a 10 MiB, aceita CSV, OFX ou PDF, calcula SHA-256, grava o original no bucket `bronze` e cria `ops.imports`. Upload repetido do mesmo conteúdo por usuário é idempotente. Fontes: `backend/app/api/routes/imports.py`, `backend/app/services/ingestion.py`, `shared/finapp_common/contracts.py`.
2. A API tenta criar uma execução `raw_to_silver` via REST do Airflow. A DAG também procura importações pendentes a cada dois minutos. Ela lê Bronze, faz parsing, normalização, deduplicação e grava `silver.transactions` e `silver.import_transactions`; arquivos rejeitados podem ir a `quarantine`. A API expõe estado, contagens e retry. Fontes: `airflow/dags/raw_to_silver.py`, `shared/finapp_common/ingestion.py`.
3. Uma publicação do dataset Silver agenda `silver_to_gold`. A DAG resolve uma versão de modelo registrada no MLflow, carrega o classificador e os artefatos locais PII-BR, roteia transações, valida categorias ativas e persiste resultados Gold de forma idempotente. Falta do alias/modelo ou dos artefatos causa falha. Ambos os Compose usam por padrão `models:/finapp-recipient-primary@champion`; na demonstração, `scripts/demo.ps1 -Action up` monta apenas o PII-BR e o candidato selecionado em modo leitura e executa `scripts/register_demo_classifier.py` para registrar o candidato já selecionado, sem treinar com transações da demo. Transferências para pessoa física podem receber uma linha Gold com categoria nula por regra do roteamento. Fontes: `airflow/dags/silver_to_gold.py`, `shared/finapp_common/routing.py`, arquivos Compose.

### Modelo de dados principal

Uma instância PostgreSQL tem databases independentes `finapp`, `airflow` e `mlflow`. Em `finapp`, `ops` contém usuários, perfis, avaliações, importações, categorias, pessoas e alertas; `silver` contém transações normalizadas e linhagem por importação; `gold` contém classificações e a view `transaction_category_current`. Os originais e a quarentena ficam no SILO, não no banco. O MLflow guarda metadados em seu database e artefatos no bucket `mlflow`; também há bucket `datasets`. Fontes: `docker/postgres/init/01-roles-and-schemas.sh`, `docker/postgres/init/02-tables.sql`, `shared/finapp_common/sql/`, `docker/silo/init_buckets.py`, `docker-compose.yml`.

As migrations Alembic estão em `backend/migrations/versions/`. A aplicação não as aplica ao iniciar; `migrator` é um serviço de perfil explícito. Uma consulta **somente de leitura** ao banco da demonstração em 09/12/2026 encontrou as tabelas e views citadas e `ops.alembic_version = e8f1a2b3c4d5`. Isso confirma o esquema daquele volume, não outros ambientes. Fontes: `backend/migrations/env.py`, `docker-compose.demo.yml`.

### Autenticação, armazenamento e privacidade

Senhas são verificadas com Argon2; a sessão usa JWT HS256 com validade de 30 minutos em cookie `HttpOnly`, `SameSite=Lax`. `COOKIE_SECURE=true` é definido na demonstração HTTPS; o desenvolvimento usa o padrão `false`. Rotas privadas derivam a identidade do cookie. Fontes: `backend/app/core/security.py`, `backend/app/api/dependencies.py`, `backend/app/api/routes/auth.py`, `docker-compose.demo.yml`.

SILO oferece S3 internamente em `http://minio:9000`; `silo-init` prepara `bronze`, `quarantine`, `datasets` e `mlflow`. O nome `minio` é apenas o identificador do serviço. Não coloque extratos reais em ambientes de demonstração nem publique `.env`, `.env.demo` ou `.env.ngrok`. Fontes: `docker/silo/init_buckets.py`, `shared/finapp_common/storage.py`, `docker-compose.yml`.

## Variáveis de ambiente

`scripts/init_dev_env.py` cria `.env` uma vez e preserva arquivo existente; `.env.example` lista as chaves. A demonstração usa `.env.demo` isolado, criado por `scripts/init_demo_env.py`. Não copie valores de um ambiente para o outro sem revisar os volumes e os serviços.

| Grupo | Variáveis principais |
|---|---|
| PostgreSQL | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `AIRFLOW_DB_PASSWORD`, `MLFLOW_DB_PASSWORD`, `BACKEND_DB_PASSWORD`, `PIPELINE_DB_PASSWORD` |
| SILO | `S3_ACCESS_KEY`, `S3_SECRET_KEY`; `S3_ENDPOINT_URL` é definido nos containers |
| Airflow | `AIRFLOW_UID`, `AIRFLOW_ADMIN_USERNAME`, `AIRFLOW_ADMIN_PASSWORD`, `AIRFLOW_FERNET_KEY`, `AIRFLOW_SECRET_KEY`, `AIRFLOW_API_USERNAME`, `AIRFLOW_API_PASSWORD` |
| API | `JWT_SECRET`; `COOKIE_SECURE` é definido no Compose da demonstração |
| Classificação | `FINAPP_CLASSIFIER_MODEL_URI` e artefatos em `models/pii_br` montados nas stacks normal e demo |
| Portas de desenvolvimento | `POSTGRES_PORT`, `BACKEND_PORT`, `AIRFLOW_PORT`, `S3_PORT`, `S3_CONSOLE_PORT` |

`.env.example` também lista `FINAPP_CLASSIFIER_MODEL_NAME` e `FINAPP_CLASSIFIER_MODEL_VERSION`, mas a DAG atual resolve nome e versão a partir de `FINAPP_CLASSIFIER_MODEL_URI`; não conte com as duas primeiras para selecionar o modelo. Alterar senhas no `.env` não altera roles já criadas em um volume PostgreSQL existente. Fontes: `airflow/dags/silver_to_gold.py`, `docker/postgres/init/01-roles-and-schemas.sh`.

## Execução local (PowerShell, na raiz)

Pré-requisitos: Docker Desktop com Compose v2, Python para os scripts de inicialização e um ambiente virtual `.venv` com as dependências do `uv.lock` para os testes Python (crie com `uv sync --frozen` em uma instalação nova). Os testes do frontend abaixo rodam no container com as dependências instaladas. Os comandos abaixo correspondem aos scripts e Compose deste repositório; `up`, migrations e `down` **não foram executados nesta revisão** para preservar os serviços e volumes existentes.

```powershell
# Desenvolvimento: gera .env apenas se não existir, sobe dependências,
# aplica migrations e inicia interface, API e infraestrutura.
cmd /c finapp-start.cmd

# Estado e logs (interrompa o acompanhamento de logs com Ctrl+C).
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml ps
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml logs -f --tail=100 backend frontend airflow-scheduler mlflow

# Testes locais sem serviços descartáveis; validação das DAGs requer Scheduler ativo.
.\.venv\Scripts\python.exe -m pytest -q tests --ignore=tests/integration
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml exec -T frontend npm run typecheck
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml exec -T frontend npm test
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml exec -T airflow-scheduler python /opt/airflow/scripts/validate_airflow_dags.py

# Para os containers sem remover volumes.
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml down
```

`make up` existe, mas não aplica migrations; para primeiro uso, prefira o script acima. Testes de integração (`tests/integration`) exigem PostgreSQL e SILO **descartáveis** e variáveis `TEST_*`/`S3_*`; não os aponte para um banco de uso real. Fonte: `Makefile`, `finapp-start.cmd`, `tests/integration/conftest.py`.

## Demonstração pública temporária

A configuração de demonstração é local: um Compose separado, gateway Nginx em `http://localhost:3001` e, opcionalmente, um túnel ngrok HTTPS iniciado em primeiro plano. O computador, Docker e processo do túnel precisam permanecer ligados. Não é hospedagem permanente, nem a URL pública foi confirmada nesta revisão. O túnel encaminha apenas o gateway; a política ngrok exige OAuth Google e restringe a identidade permitida (não reproduzida aqui). Depois do gateway, a aplicação ainda exige login próprio do FinApp. Fontes: `docker-compose.demo.yml`, `docker/demo/nginx.conf`, `docker/demo/ngrok-policy.json`, `scripts/start_demo_ngrok.ps1`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action up
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action check
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action logs
# Opcional: pede o token interativamente; Ctrl+C encerra o túnel.
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_demo_ngrok.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action down
```

O gateway encaminha `/api/` para `backend:8000` e demais caminhos para `frontend:3000`; bloqueia `/api/docs`, `/api/redoc` e `/api/openapi.json`. O script `demo.ps1 -Action down` preserva volumes. A instância de demonstração consultada nesta revisão tinha gateway, frontend, backend, PostgreSQL, SILO, Airflow e MLflow em execução; `/login` e `/api/health` responderam 200 pelo gateway. O container do túnel ngrok estava ativo, mas sua URL pública e o login externo não foram testados. Fontes: `docker/demo/nginx.conf`, `scripts/demo.ps1`.

## Segurança, limitações e solução de problemas

- **Exposição:** o Compose normal publica frontend `:3000` e pgAdmin `:5050` em todas as interfaces. Restrinja o acesso pela rede/firewall local antes de usar fora de uma máquina confiável. No demo, só o gateway liga ao loopback do host; o túnel opcional cria acesso público controlado pela política ngrok. Fontes: arquivos Compose.
- **Dados e modelos:** a classificação depende do registro MLflow e dos artefatos PII-BR; resultados de protótipo com `?estado=` não comprovam processamento real. Não use dados financeiros reais em capturas, logs ou exemplos. Fontes: DAG Gold e páginas do frontend.
- **Falha no primeiro início:** confira Docker Desktop, `docker compose ... ps` e logs de `db`, `silo-init`, `airflow-init`, `migrator` e `backend`. Um `503` na API pode indicar banco indisponível ou migration pendente. Fonte: `backend/app/main.py`.
- **Importação pendente:** confira `airflow-webserver`/`airflow-scheduler`, a DAG `raw_to_silver` e logs; o endpoint também registra `dispatch=pending` quando não consegue acionar o Airflow. Fonte: `backend/app/api/routes/imports.py`.
- **Gold sem resultados:** confira DAG `silver_to_gold`, URI/alias do modelo, bucket de artefatos e `models/pii_br`; ausência de modelo ou arquivos produz falha. Fonte: `airflow/dags/silver_to_gold.py`.
- **Portas ocupadas:** `scripts/init_dev_env.py` escolhe portas livres para serviços internos ao criar `.env`; frontend continua em `3000` no Compose normal e gateway em `3001` no demo. Fonte: `scripts/init_dev_env.py`, arquivos Compose.

## Diferenças em relação ao desenho anterior do repositório

O diagrama textual da README anterior e `docs/arquitetura.md` não representavam o gateway da demonstração, seu limite público nem as portas distintas das duas stacks. Também simplificavam a classificação como uma única passagem MLflow: a DAG atual exige modelo registrado **e** PII-BR local; e descreviam dashboard/transações/alertas como futuros, embora haja rotas e telas reais com modos de protótipo. A comparação é com esses diagramas versionados; não foi usado um anexo do Canva.
