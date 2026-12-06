# Arquitetura do FinApp / Challenge 2

## 1. Objetivo e escopo

Este documento descreve a arquitetura observável no repositório: o backend
FastAPI, o questionário de perfil financeiro, os modelos de dados planejados
para PostgreSQL, os experimentos de classificação de despesas e as ferramentas
de preparação e avaliação de dados.

É importante separar três estados:

1. **Implementado e utilizável localmente:** autenticação e questionário na API;
   experimentos e inferência offline de modelos.
2. **Modelado, mas ainda não conectado a um fluxo de ingestão:** contas,
   importações, transações normalizadas, alertas e monitoramento no banco.
3. **Planejado ou ausente neste checkout:** interface web, execução de DAGs do
   Airflow e classificação de transações integrada à API e ao PostgreSQL.

As categorias de transações no banco relacional foram deliberadamente
adiadas. A configuração e os modelos experimentais de categorias descritos
adiante pertencem ao código de ML existente, não a uma integração transacional
com o banco.

## 2. Visão geral

O repositório contém dois fluxos que hoje são independentes: a aplicação web
de backend e o ciclo offline de experimentação de Machine Learning.

```mermaid
flowchart LR
    U[Cliente HTTP] --> API[FastAPI]
    API --> AUTH[Autenticação e usuários]
    API --> PROF[Questionário e perfil]
    AUTH --> DB[(PostgreSQL)]
    PROF --> DB

    DATA[Datasets locais] --> AUDIT[Auditoria e preparação]
    AUDIT --> TRAIN[Treinamento e avaliação offline]
    TRAIN --> ART[Artefatos locais do modelo]
    ART --> INFER[Inferência local]

    CORR[(SQLite experimental)] --> EXP[Gateway adaptativo opcional]
    INFER -. não integrado à API .-> API
    TRAIN -. não grava previsões no PostgreSQL .-> DB
    AIR[Airflow: código de DAG ausente neste checkout]
    UI[Frontend: código-fonte ausente neste checkout]
```

Portanto, o classificador não é chamado pelos endpoints do backend. As tabelas
de transações, alertas e monitoramento são uma base de persistência preparada
para uma integração futura, mas ainda não há um endpoint de upload ou um
pipeline ativo que as preencha.

## 3. Organização do repositório

| Caminho | Responsabilidade |
|---|---|
| `src/backend/` | Aplicação FastAPI, módulos de autenticação e perfil, modelos SQLAlchemy e migrações Alembic. |
| `src/inference/` | Contratos de inferência e implementações baseline/experimentais. |
| `src/data/` | Leitura e filtragem da fonte de transações usada pelo baseline. |
| `scripts/` | Auditoria, preparação, treinamento, avaliação e importação experimental de dados. |
| `config/` | Mapas de categorias, regras e parâmetros de experimentos. |
| `tests/` | Testes de modelos, scripts, regras experimentais e pipelines offline. |
| `src/backend/tests/` | Testes focados no questionário do backend. |
| `data/`, `models/`, `reports/`, `output/` | Dados derivados, modelos treinados, relatórios e saídas locais; não são a API nem o banco PostgreSQL. |
| `frontend/` | Diretório local sem código-fonte rastreado no estado atual. |
| `airflow/` | Não contém DAGs-fonte rastreadas neste checkout; arquivos de log/cache não representam um pipeline executável. |

As dependências também são separadas: o [requirements.txt](../requirements.txt)
da raiz é voltado aos experimentos de ML, enquanto
[src/backend/requirements.txt](../src/backend/requirements.txt) contém FastAPI,
SQLAlchemy, Psycopg, Alembic e as bibliotecas de autenticação.

## 4. Backend

### 4.1 Inicialização e configuração

A aplicação é criada em [app/main.py](../src/backend/app/main.py). Ela registra
as rotas de autenticação e de perfil. Os modelos são importados para registrar
as tabelas no `Base.metadata`; a aplicação não cria tabelas automaticamente ao
iniciar.

A configuração em [app/core/config.py](../src/backend/app/core/config.py)
espera `DATABASE_URL` e `SECRET_KEY`, carregados do ambiente ou de `.env`.
Segredos não devem ser incluídos na documentação, no Git ou em exemplos
compartilhados.

A conexão SQLAlchemy e a sessão por requisição estão em
[app/database/connection.py](../src/backend/app/database/connection.py). A
sessão é fechada ao final da requisição. O banco alvo é PostgreSQL, conforme o
driver Psycopg e os tipos PostgreSQL usados pelos modelos.

### 4.2 Autenticação e usuários

As rotas estão em [modules/users/router.py](../src/backend/app/modules/users/router.py):

| Método | Rota | Acesso | Função |
|---|---|---|---|
| `POST` | `/auth/cadastro` | Público | Cadastra usuário. |
| `POST` | `/auth/login` | Público | Valida credenciais e retorna JWT. |
| `GET` | `/auth/me` | Autenticado | Retorna o usuário associado ao token. |

O serviço em [modules/users/service.py](../src/backend/app/modules/users/service.py)
normaliza o e-mail, usa Argon2 para hash de senha e valida credenciais. Para
reduzir diferenças de tempo entre e-mail inexistente e senha incorreta, a
verificação de usuário inexistente também executa um hash fictício. O token
JWT contém o ID numérico do usuário e expira conforme a configuração da
aplicação; o valor padrão é 30 minutos.

A dependência `get_current_user` valida o bearer token e busca o usuário no
banco. As rotas privadas usam o ID retornado por essa dependência, não um
identificador de usuário fornecido pelo cliente.

### 4.3 Questionário de perfil financeiro

As perguntas e a regra de classificação estão em
[app/perfil.py](../src/backend/app/perfil.py). O questionário contém 20
perguntas e cinco perfis comportamentais: Construtor, Camaleão, Planejador,
Despreocupado e Sonhador. Cada alternativa atribui dois pontos a um perfil;
uma resposta nula ou `0` é tratada como não respondida.

A regra exige pelo menos dez respostas válidas. A pontuação é convertida em
percentuais; se a diferença entre os dois primeiros perfis for inferior a
sete pontos percentuais, o resultado é marcado como misto. A versão atual do
questionário é `v1`.

As rotas estão em [modules/profiles/router.py](../src/backend/app/modules/profiles/router.py):

| Método | Rota | Acesso | Função |
|---|---|---|---|
| `GET` | `/profiles/questionnaire` | Público | Entrega a versão, perguntas e alternativas. |
| `POST` | `/profiles/assessments` | Autenticado | Valida 20 respostas, classifica e persiste uma avaliação. |
| `GET` | `/profiles/me` | Autenticado | Retorna o resultado atual do próprio usuário. |
| `GET` | `/profiles/assessments` | Autenticado | Lista o histórico do próprio usuário; limite padrão 50, máximo 100. |

O corpo de envio contém `respostas`, uma lista ordenada de 20 inteiros entre
`0` e `5` (ou `null`). O servidor converte `0` para `null` e calcula o
resultado; pontuações enviadas pelo cliente são rejeitadas como campos extras.
Avaliações insuficientes também são preservadas, com status `insuficiente`,
para que as respostas não sejam perdidas.

O repositório em [modules/profiles/repository.py](../src/backend/app/modules/profiles/repository.py)
insere cada avaliação no histórico e atualiza o perfil atual na mesma
transação. O `upsert` evita conflito se duas avaliações simultâneas tentarem
criar o perfil atual pela primeira vez.

## 5. Persistência e modelo de dados

### 5.1 Divisão lógica

A proposta mantém um único banco PostgreSQL para os dados do produto e usa
schemas para separar responsabilidades:

```text
PostgreSQL / DATABASE_URL
├── ops       identidade, perfil, contas, importações e estado de alertas
├── silver    transações normalizadas e linhagem entre importação e transação
└── gold      alertas analíticos e monitoramento de modelos
```

Os schemas não são bancos independentes: são namespaces no mesmo banco
definido por `DATABASE_URL`. O Alembic mantém sua própria tabela de versão no
schema `public`.

### 5.2 Entidades

Os modelos estão em [database/models/](../src/backend/app/database/models/);
a revisão inicial está em
[20261206_01_unified_financial_schemas.py](../src/backend/migrations/versions/20261206_01_unified_financial_schemas.py).

| Schema | Tabela | Responsabilidade |
|---|---|---|
| `ops` | `users` | Identidade, e-mail, hash de senha, estado e ID numérico do usuário. |
| `ops` | `profiles` | Resultado mais recente do questionário por usuário, em JSONB. |
| `ops` | `profile_assessments` | Histórico de respostas, versão do questionário, resultado e data. |
| `ops` | `accounts` | Contas financeiras do usuário, identificadas por uma chave própria. |
| `ops` | `imports` | Estado e linhagem do recebimento de arquivo; inclui hash, origem, conta, tentativas e contagens de processamento. |
| `silver` | `transactions` | Transações padronizadas: usuário/conta, data, descrição normalizada, valor e dados para deduplicação. |
| `silver` | `import_transactions` | Liga linhas de importações a transações canônicas, preservando a linhagem mesmo quando registros são deduplicados. |
| `gold` | `alerts` | Alertas analíticos associados ao usuário e, opcionalmente, a uma transação. |
| `ops` | `alert_state` | Estado do alerta para o usuário (`pending`, `expected` ou `resolved`). |
| `gold` | `model_monitoring` | Métricas agregadas de previsões e correções por versão do modelo. |

As chaves estrangeiras compostas de conta, importação e transação ajudam a
impedir que um registro seja associado acidentalmente à conta de outro
usuário. `silver.import_transactions` preserva relações entre múltiplas
importações e uma mesma transação canônica.

**Categorias relacionais não estão incluídas nesta revisão.** Não existem
atualmente tabelas `categories`, `transaction_category` ou
`category_corrections` no modelo novo. A persistência de categorias e a
integração do classificador com transações ficam para uma etapa posterior.

### 5.3 Migração e estado do banco

O arquivo de migração inicial cria os schemas e as tabelas. Se encontrar
`public.usuarios`, move a tabela para `ops.users` sem alterar os IDs, para
manter compatibilidade com os sujeitos numéricos dos JWTs. Se encontrar
simultaneamente `public.usuarios` e `ops.users`, a migração falha
intencionalmente para evitar mesclar ou separar contas sem revisão.

O SQL da migração foi validado em modo offline, mas a aplicação ao banco
configurado ainda está pendente: a tentativa local de conexão foi recusada
pela autenticação do PostgreSQL. Até executar a migração com credenciais
válidas, não se deve presumir que o banco ativo já possui os schemas `ops`,
`silver` e `gold`.

Execução a partir de `src/backend/`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Antes de migrar um banco com dados importantes, faça backup e confirme que
`DATABASE_URL` aponta para o ambiente desejado. A migração é PostgreSQL
específica, usa `JSONB`, UUIDs e schemas.

## 6. Ciclo de vida dos modelos de despesas

### 6.1 Fontes e preparação

O ciclo de ML é offline e baseado em scripts:

1. `src/data/bank_transactions.py` lê a planilha dentro do arquivo ZIP de
   origem, mapeia somente rótulos selecionados e remove duplicidades exatas.
2. `scripts/audit_bank_dataset.py` audita a fonte e documenta limitações,
   licenciamento, qualidade e classes disponíveis.
3. `scripts/prepare_bank_data.py` normaliza descrições, agrupa variações de
   estabelecimentos, exclui grupos conflitantes e cria partições
   `train`/`validation`/`test` sem compartilhar famílias entre partições.
4. `scripts/train_bank_classifier.py` compara representações TF-IDF por
   palavras, caracteres e combinação, usando o código NumPy existente em
   `scripts/run_benchmark.py`.
5. Os pesos e metadados são gravados em
   `models/bank_transactions_v1/`; relatórios e métricas ficam em `reports/`.

O baseline disponível usa descrições de uma fonte bancária anonimizada do
Reino Unido. A documentação do projeto informa que as classes avaliáveis são
1, 2, 3 e 5; a classe 4 (Saúde) não tinha amostras suficientes para treino e
avaliação. Essa limitação não deve ser interpretada como cobertura de
transações brasileiras reais.

### 6.2 Inferência baseline

`src/inference/predict.py` carrega `metadata.json` e `weights.npz` e executa
inferência local com NumPy. `src/inference/bank_expense.py` apresenta o
contrato simplificado:

```json
{
  "categoria": 1,
  "nome_categoria": "Alimentação",
  "confianca": null,
  "requer_revisao": true
}
```

Quando a entrada está vazia, não há tokens conhecidos ou o score fica abaixo
do limiar escolhido na validação, o classificador se abstém e retorna
`categoria: null`. A confiança permanece `null` por não estar calibrada e
todas as sugestões exigem revisão humana. O mapa de IDs para nomes está em
[config/categories.json](../config/categories.json).

Os artefatos locais do modelo são necessários para usar essa inferência e
normalmente não são versionados junto ao código. O treinamento reproduzível
depende da fonte de dados indicada no README e dos requisitos do ambiente.

### 6.3 Experimentos separados

- `scripts/generate_synthetic_transactions.py` cria transações sintéticas a
  partir de um catálogo em rascunho. Valores e horários são fictícios e o
  conjunto não representa a distribuição real de movimentações.
- `scripts/train_synthetic_expense.py` avalia um classificador separado para
  esse conjunto. Seus resultados não substituem a avaliação do baseline
  principal.
- `src/inference/hybrid_expense.py` implementa uma combinação experimental de
  regras, correções humanas e recuperação local. Suas correções são mantidas
  em SQLite local, não no PostgreSQL.
- `src/inference/adaptive_expense.py` e
  `src/inference/adaptive_gateway.py` contêm uma variante opt-in com validação
  de entradas, registro local de correções e revisão humana. O gateway fica
  desativado por padrão e não altera o contrato do baseline.
- `scripts/import_stage4_transactions.py` é uma ferramenta local opcional de
  CSV/OFX com manifestação de consentimento, revisão humana e filtros de
  privacidade. Não é uma rota da API nem um importador para as tabelas
  `silver`.

Esses SQLite experimentais são armazenamentos locais isolados; não são a
persistência operacional do backend e não sincronizam correções com o
PostgreSQL.

## 7. Fluxos ponta a ponta e lacunas de integração

### Já disponível: cadastro e questionário

```text
Cliente HTTP
  -> cadastro/login
  -> bearer JWT
  -> GET questionário
  -> POST respostas
  -> classificação no backend
  -> ops.profile_assessments (histórico)
  -> ops.profiles (resultado atual)
```

### Modelado para o futuro: extratos e análises

```text
Arquivo bancário
  -> ops.imports
  -> validação e normalização (a implementar)
  -> silver.transactions + silver.import_transactions
  -> classificação em gold (a integrar; categorias adiadas)
  -> gold.alerts / dashboards (a implementar)
```

No estado atual:

- não há endpoint de upload de extratos no backend;
- não há parser de extrato ligado à API;
- não há escrita de transações nas tabelas `silver`;
- não há classificador chamado a partir de uma transação persistida;
- não há DAG-fonte do Airflow rastreada no checkout;
- não há interface frontend-fonte rastreada no checkout;
- as tabelas de alerta e monitoramento são modelos de persistência, sem
  geração ou consulta operacional integrada.

Isso significa que a arquitetura de dados é uma fundação para evolução, não
um pipeline financeiro ativo de ponta a ponta.

## 8. Segurança, privacidade e limites

- Senhas são armazenadas como hashes Argon2; não devem ser gravadas em texto
  claro.
- Os endpoints privados do perfil derivam o usuário do JWT e filtram as
  avaliações por esse ID.
- A configuração sensível fica em variáveis de ambiente/`.env`; não inclua
  credenciais, extratos ou tokens em commits e relatórios.
- As correções adaptativas locais exigem confirmação humana e validam alguns
  formatos de identificadores sensíveis antes de persistir descrições.
- O importador Stage 4 exige consentimento para a finalidade declarada e
  exclui ou restringe dados de acordo com o escopo fornecido.
- Métricas dos experimentos são específicas às fontes e aos protocolos
  usados; dados sintéticos ou de outro país não comprovam desempenho em
  extratos brasileiros.
- A inferência não declara fraude nem decisão financeira: a classificação é
  uma sugestão sujeita a revisão.

## 9. Testes e reprodutibilidade

Os testes em `tests/` cobrem preparação de dados, modelos experimentais,
contratos dos classificadores e validações de importação. O backend possui
testes focados em tamanho/validade das respostas, mínimo de respostas válidas
e classificação mista em `src/backend/tests/test_profile_questionnaire.py`.

Comandos usuais documentados no projeto:

```powershell
python -m unittest discover -s tests -v
```

Executado a partir de `src/backend/`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Os diretórios `data/processed/`, `models/` e `reports/` guardam saídas de
experimentos. Para reproduzir resultados, mantenha os dados de origem
autorizados localmente e use os scripts/protocolos descritos no README; não
presuma que um artefato ignorado pelo Git esteja presente em outra máquina.

## 10. Próximas etapas arquiteturais

Uma sequência segura para evoluir a plataforma seria:

1. Corrigir e validar `DATABASE_URL`; aplicar a migração Alembic em ambiente
   local após backup.
2. Subir e testar o backend com cadastro/login e endpoints do perfil.
3. Implementar APIs de contas e importações com verificação de propriedade do
   usuário e idempotência por hash do arquivo.
4. Implementar parsers e gravação transacional em `silver`, preservando a
   relação `import_transactions`.
5. Integrar o classificador como sugestão revisável e, depois, projetar as
   tabelas relacionais de categorias e correções.
6. Adicionar processamento de alertas, consultas analíticas e testes de
   integração com PostgreSQL.
7. Só então incorporar orquestração do Airflow e interface frontend,
   documentando implantação, ambientes e observabilidade.

Até a etapa de classificação, não se deve assumir que os dados da inferência
offline e os dados de transações do banco estão conectados.
