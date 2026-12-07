# Ingestão Bronze e entrega da Silver para categorização

Esta integração parte de `feat/finapp-base`. Ela recebe PDF, OFX e CSV pela API autenticada, preserva os bytes originais no SILO e executa `raw_to_silver` no Airflow. A entrega termina em transações padronizadas no PostgreSQL com categoria ainda não atribuída. A implementação do classificador e da DAG `silver_to_gold` fica com o próximo responsável.

## Executar localmente

Requisitos: Docker Desktop com containers Linux e `uv`. No Windows, execute `Iniciar Medallion.cmd`. O iniciador gera um `.env` privado apenas se ele não existir, escolhe portas locais e inicia os serviços necessários. O frontend abre em `http://localhost:3000`; crie uma conta, entre e envie um arquivo. Para identificar uma conta bancária ou cartão, use sempre o mesmo identificador, por exemplo `nubank-conta-principal`.

No terminal, a sequência equivalente é:

```powershell
uv sync --locked
uv run python scripts/init_dev_env.py
docker compose up -d db minio
docker compose -f docker-compose.yml -f docker-compose.backend.yml --profile migrations run --rm --build migrator
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.frontend.yml up -d --build db minio silo-init airflow-init airflow-webserver airflow-scheduler backend frontend
```

O `.env` contém as credenciais locais. Não o publique. A variável `AIRFLOW_API_PASSWORD` precisa corresponder ao usuário indicado em `AIRFLOW_API_USERNAME`. O iniciador usa o administrador local; em ambiente compartilhado, configure um usuário de serviço autorizado a disparar `raw_to_silver`.

Para um banco já existente, aplique a migração antes de receber arquivos:

```powershell
docker compose -f docker-compose.yml -f docker-compose.backend.yml --profile migrations run --rm migrator
```

Instalações novas aplicam o mesmo SQL pelo inicializador PostgreSQL. A migração adiciona colunas e tabelas sem apagar dados existentes. O esquema anterior usava `NUMERIC(14,2)`; todos os valores são validados contra esse limite antes da Silver. Não use `docker compose down -v` para atualizar, pois isso apagaria os volumes.

## Responsabilidades

| Componente | Leitura | Escrita |
| --- | --- | --- |
| Backend autenticado | Usuário, histórico de importações e consultas Silver | Arquivo original em `bronze`, registro em `ops.imports` |
| `raw_to_silver` | Original na Bronze e metadados da importação | Silver, relatório de quarentena e campos de acompanhamento permitidos em `ops.imports` |
| Futura `silver_to_gold` | Contrato Silver e modelo/regras definidos pela equipe | Categorias e linhagem da classificação em Gold |

Os leitores reutilizados do protótipo MySQL ficam em `shared/finapp_common/parsers`. Não dependem do backend. O MySQL e os arquivos locais do protótipo anterior não são migrados ou alterados por esta integração.

## Upload e preservação dos dados

`POST /imports` usa o cookie de autenticação já existente e recebe multipart:

| Campo | Obrigatoriedade | Significado |
| --- | --- | --- |
| `arquivo` | Obrigatório | PDF, OFX ou CSV, até 10 MiB |
| `account_key` | Obrigatório | Identificação estável da conta/cartão, entre 1 e 80 caracteres |
| `reference_year` | Opcional | Ano para datas sem ano, entre 1900 e 2100 |

O backend verifica tamanho, conteúdo não vazio e formato aceito. Ele não normaliza nem reescreve o arquivo. A chave Bronze é `<user_id>/<sha256>.<formato>` e os bytes enviados são preservados. Nomes de arquivo do computador não são armazenados ou usados como caminhos.

`ops.imports` guarda hash, referência Bronze, conta, ano, tentativa e status. A unicidade `(user_id, file_sha256)` impede duplicar um upload do mesmo usuário, inclusive em concorrência. Uma interrupção após o envio ao SILO e antes do commit pode deixar um objeto sem registro; reenviar o mesmo arquivo reutiliza esse objeto. O banco e o SILO não compartilham uma transação distribuída.

O upload novo retorna HTTP 202: **recebido não significa Silver pronta**. `dispatch=queued` indica que o Airflow aceitou o disparo; `dispatch=pending` indica que o original foi preservado, mas o disparo imediato não foi confirmado. A DAG também consulta importações `received` a cada dois minutos, recuperando esse caso sem depender do navegador.

## Processamento e falhas

`raw_to_silver` pode receber `dag_run.conf={"import_id":"UUID"}` ou rodar por agendamento para buscar até 100 importações pendentes. O banco determina o usuário, a conta e a chave Bronze; esses campos não são confiados à configuração da execução.

A tarefa verifica o hash do objeto, extrai todos os lançamentos e valida o contrato. CSV e OFX reconhecidos são aceitos; PDF Nubank precisa passar pela conciliação dos totais. O leitor genérico de PDF, que exige revisão manual no protótipo, é rejeitado nesta esteira automática com `PDF_REQUIRES_REVIEW`. OCR e faturas PDF de layouts não suportados não foram adicionados.

A política é **rejeitar o arquivo inteiro** quando houver dados inválidos. Nenhuma parte válida desse arquivo é inserida isoladamente. O original permanece na Bronze, e um relatório JSON em `quarantine` identifica o código de erro e a referência do original. O relatório não inclui descrições de transações ou exceções internas.

Todas as inserções Silver e a conclusão da importação compartilham a mesma transação PostgreSQL. Falhas de infraestrutura causam rollback e status `failed`; o Airflow tenta novamente duas vezes. Uma falha permanente exige ação do operador ou `POST /imports/{id}/retry`. As tarefas têm limite de execução de dez minutos.

O estado `processing` é atualizado dentro da transação de trabalho. Enquanto ela não termina, outra conexão pode continuar vendo `received`. O status de sucesso só fica visível após o commit.

| Status | Significado para o consumidor |
| --- | --- |
| `received` | Original preservado; ainda não está pronto para Gold |
| `failed` | Falha de infraestrutura; pode ser reprocessado |
| `rejected` | Arquivo inválido ou não suportado; confira o relatório |
| `silver_ready` | Silver gravada e contrato disponível |
| `classified`, `done` | Reservados para a etapa seguinte; não são definidos por esta DAG |

`POST /imports/{id}/retry` só aceita importações do usuário autenticado em `received`, `failed` ou `rejected`. Para um arquivo rejeitado por datas sem ano, envie `{"reference_year":2026}`. Tentativas concluídas na Silver não podem ser modificadas por esse endpoint. Conta e conteúdo não são alterados durante um retry.

## Normalização e deduplicação

Datas viram `DATE`, valores viram `NUMERIC(14,2)` e nomes usam normalização Unicode NFKC e espaços consistentes. O sinal monetário vem do arquivo ou do grupo de entrada/saída reconhecido. Não há inferência de categoria.

O hash da transação considera a versão do contrato e a conta. Quando o banco oferece um identificador estável (`FITID` no OFX ou coluna de identificador reconhecida no CSV), ele participa da chave. Sem esse identificador, a chave usa data, descrição normalizada sem diferenciar maiúsculas/minúsculas e valor com dois decimais.

Sem identificador bancário, `occurrence` conta a primeira, segunda e demais ocorrências de uma mesma combinação dentro do arquivo. Assim, duas compras idênticas no mesmo extrato continuam sendo duas transações. Em arquivos sobrepostos, as ocorrências já existentes são reutilizadas. Um identificador estável reaparecendo com dados diferentes rejeita o novo arquivo, em vez de sobrescrever uma transação.

O bloqueio transacional por usuário/conta e a restrição única `(user_id,tx_hash,occurrence)` protegem contra execuções concorrentes. Contas diferentes precisam receber identificadores diferentes no upload.

Cada arquivo deve conter uma única conta/cartão. OFX com múltiplas contas é rejeitado: misturá-las sob o mesmo `account_key` poderia confundir identificadores bancários. O limite é de 5.000 lançamentos por arquivo.

**Limite da deduplicação:** sem ID bancário, compras iguais em extratos parciais podem ser indistinguíveis. Exportações em formatos diferentes podem usar descrições ou IDs diferentes e não serem reconhecidas como a mesma transação. O sistema não promete conciliação universal entre bancos ou formatos.

## Contrato para quem implementará a Gold

O contrato tem versão **1**, definida em `finapp_common.contracts`. A tabela canônica continua sendo `silver.transactions`, com as colunas da base da equipe. Foram acrescentados `account_key` e `source_transaction_id`. A view `silver.transactions_for_gold` oferece os nomes solicitados:

| Campo | Tipo | Regra |
| --- | --- | --- |
| `transaction_id` | UUID | Identificador canônico que deve ligar a predição Gold à transação |
| `user_id` | UUID | Dono da transação |
| `account_key` | Texto | Conta/cartão dentro do usuário |
| `data` | DATE | Data da movimentação |
| `nome` | Texto | Contraparte ou descrição normalizada, não vazia |
| `valor` | NUMERIC(14,2) | Valor com sinal, em reais |
| `categoria` | Texto nulo | Sempre NULL na entrada Silver; preenchimento pertence à Gold |

O modelo Pydantic `GoldInput` valida essa entrada. No JSON, `valor` é representado como string decimal para preservar os centavos.

```json
{
  "transaction_id": "00000000-0000-0000-0000-000000000001",
  "user_id": "00000000-0000-0000-0000-000000000002",
  "account_key": "conta-exemplo",
  "data": "2026-12-04",
  "nome": "Mercado fictício",
  "valor": "-89.90",
  "categoria": null
}
```

Uma transação duplicada pode ter sido criada por uma importação anterior. Por isso, **não filtre apenas `silver.transactions.import_id`** para obter os dados de um lote. A tabela `silver.import_transactions` guarda a ligação de cada linha original com seu ID canônico, incluindo duplicatas. Use o helper:

```python
from finapp_common.ingestion import gold_input_for_import

with engine.connect() as connection:
    transacoes = gold_input_for_import(connection, import_id)
# Lista de GoldInput, sem repetir IDs canônicos dentro do lote.
```

Ou use a consulta equivalente, vinculando `:import_id` como parâmetro:

```sql
SELECT DISTINCT v.transaction_id, v.user_id, v.account_key,
       v.data, v.nome, v.valor, v.categoria
FROM silver.import_transactions m
JOIN silver.transactions_for_gold v USING (transaction_id)
JOIN ops.imports i ON i.import_id = m.import_id
WHERE m.import_id = :import_id
  AND i.silver_completed_at IS NOT NULL;
```

`rows_total` conta lançamentos extraídos, sem cabeçalhos e resumos; `rows_inserted` conta novos IDs e `rows_duplicate` conta linhas reutilizadas. Em um lote aprovado, `rows_total = rows_inserted + rows_duplicate` e `rows_invalid = 0`. Quando a leitura é impossível, os totais desconhecidos ficam NULL em vez de aparentar que não havia linhas inválidas.

## Disparo da futura DAG silver_to_gold

Depois do commit, a tarefa `publish` emite o Dataset Airflow:

```text
x-finapp://silver/transactions/v1
```

O evento contém apenas `import_id` e `contract_version`. Uma futura DAG pode usar `schedule=[Dataset(SILVER_DATASET_URI)]` e consultar todos os `triggering_dataset_events`, não apenas o último. Eventos de várias importações podem ser agrupados em uma execução.

O evento é um aviso, não uma fila com garantia de execução exatamente uma vez. A Gold precisa ser idempotente por `transaction_id` e pela versão/política do modelo. Consulte também importações com `silver_completed_at IS NOT NULL AND status='silver_ready'` para recuperar o estoque pendente, inclusive se a DAG Gold só for instalada depois.

Use a role `pipeline` para ler a Silver e inserir em `gold.transaction_category`. A estrutura existente exige categoria, nome/versão do modelo, `label_source` (`model` ou `rule`) e `pipeline_run_id`. Preserve as correções do usuário em `ops.category_corrections`; a view Gold existente dá prioridade a elas. A categoria não deve ser escrita de volta na Silver.

O próximo responsável precisa implementar a classificação, a política de confiança e reclassificação, a persistência idempotente e a atualização de `classified`/`done`. Nenhuma classificação fictícia é executada para simular essa etapa.

## Verificação e pontos de entrada

Execute os testes de leitores com `uv run pytest tests/parsers -q`. Os testes de integração em `tests/integration` exigem PostgreSQL/SILO reais e criam bancos `finapp_test_*` descartáveis; nunca apontam suas operações de limpeza para o banco da aplicação. Veja `scripts/verify_integration.py` para configurar o ambiente de teste a partir do `.env` local.

```powershell
# Com PostgreSQL e SILO iniciados: leitores + testes reais de persistência e API.
uv run python scripts/verify_integration.py

# Com backend, Airflow webserver e scheduler também iniciados:
uv run python scripts/verify_pipeline.py
```

O segundo comando cria um usuário e um CSV **fictícios**, envia pela API com autenticação real e aguarda a DAG. Ele verifica os bytes na Bronze, os lançamentos na Silver, a repetição do upload e a publicação do evento para Gold. Deixa o lote de teste disponível para inspeção e grava apenas o resultado em `artifacts/pipeline-verification.json` (ignorado pelo Git).

O consumidor pode verificar uma importação sem classificar ou alterar dados:

```bash
uv run python scripts/check_gold_contract.py --local <import_id>
```

Com `--local`, o comando lê o `.env` e conecta como `pipeline` ao PostgreSQL local. Sem essa opção, usa `PIPELINE_DB_URL`. Imprime somente contagem, versão e confirmação de categorias nulas; não imprime transações ou credenciais.

## Validação desta entrega

Em 05/12/2026, foram executados testes dos leitores e da integração contra PostgreSQL 16/SILO reais, migração Alembic, build e checagem TypeScript do frontend. O teste ponta a ponta confirmou upload com login real, execução da DAG no Airflow 2.10.5, bytes preservados na Bronze, dados Silver, upload repetido idempotente e evento de Dataset. A interface também foi verificada em navegador, incluindo cadastro, login, upload, consulta dos lançamentos e largura de celular. Os testes usam somente dados fictícios.

| Área | Código |
| --- | --- |
| Upload autenticado e consultas | `backend/app/api/routes/imports.py` |
| Preservação Bronze e disparo REST | `backend/app/services/ingestion.py` |
| Leitores reutilizáveis | `shared/finapp_common/parsers/` |
| Transação, deduplicação e quarentena | `shared/finapp_common/ingestion.py` |
| Modelo de entrada Gold | `shared/finapp_common/contracts.py` |
| DAG produtora e evento | `airflow/dags/raw_to_silver.py` |
| Migração | `backend/migrations/versions/c8a7d9012e34_bronze_silver_ingestion.py` |

Referências: [Datasets no Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/datasets.html) e [API REST do Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/stable-rest-api-ref.html).
