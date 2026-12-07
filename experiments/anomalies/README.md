# Laboratório de detecção de anomalias

O benchmark v2 compara Isolation Forest e PELT-L2 com dados sintéticos
reprodutíveis. Não altera DAGs, dados de produção ou o banco `finapp`: os
registros vão para um PostgreSQL próprio, com volume e porta independentes. O
runner usa a rede interna `challenge2_andromeda_anomaly_lab`, que não oferece
rota ao PostgreSQL principal; o único serviço compartilhado conectado a essa
rede é o MLflow Tracking Server.

## Preparação

1. Configure o `.env` principal seguindo `.env.example` e defina
   `ANOMALY_DB_PASSWORD` com uma senha exclusiva do laboratório.
2. No PowerShell, na raiz do projeto, suba somente o banco experimental:

   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.anomaly-lab.yml up -d anomaly-db
   ```

3. Suba/valide o MLflow pela composição principal:

   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.anomaly-lab.yml up -d mlflow
   Invoke-WebRequest http://localhost:5000/health
   ```

O runner acessa o tracking server por `http://mlflow:5000`. O override não
desconecta o MLflow da rede principal, mas mantém o runner e o banco
experimental sem acesso ao serviço `db` principal.

## Execução v2

Com o PostgreSQL experimental saudável e o MLflow respondendo:

```powershell
docker compose -f docker-compose.yml -f docker-compose.anomaly-lab.yml run --rm anomaly-runner
```

O padrão executa v2 com 100 usuários, 12 meses, seeds de dados `43,44,45`,
seeds de modelo `42,43,44` e seed de busca inicial `42`. É possível ajustar
`LAB_DATA_SEEDS`, `LAB_MODEL_SEEDS`, `LAB_SEARCH_MODEL_SEED`, `LAB_USER_COUNT`,
`LAB_MONTHS`, `LAB_START_DATE` e `CHANGE_POINT_TOLERANCE_DAYS` no `.env`.
Também podem ser passados os argumentos `--data-seeds`, `--model-seeds` e
`--search-model-seed` diretamente ao runner.

O laboratório carrega cada seed no PostgreSQL isolado. O processo substitui
somente usuários da seed correspondente; as seeds v2 padrão não reutilizam a
seed `42` da execução v1. A saída local fica em
`experiments/anomalies/output-v2/`, separada dos relatórios v1. Os runs e
experimentos antigos do MLflow não são apagados.

Para executar explicitamente o caminho legado:

```powershell
docker compose -f docker-compose.yml -f docker-compose.anomaly-lab.yml run --rm anomaly-runner --version v1 --seed 42
```

## Metodologia v2

### Dados e séries temporais

- A série diária para PELT é calculada a partir dos gastos comportamentais
  **antes** das injeções de anomalias transacionais e das transações artificiais
  usadas como pares de duplicatas. A avaliação usa essa série canônica; não
  remove registros com base nos rótulos.
- Datas das injeções transacionais e das duplicatas variam deterministicamente
  por usuário e seed. Os rótulos e os pontos de mudança comportamental seguem
  disponíveis em artefatos distintos.
- Os índices verdadeiros de mudança correspondem ao primeiro dia em que a regra
  comportamental passa a valer, inclusive em frações de série não inteiras.
- As séries e rótulos de mudança comportamental permanecem independentes dos
  rótulos das transações pontuais.

### Isolation Forest

- A busca testa `n_estimators` de 100, 250, 500 e 1.000, além da grade de
  `max_samples`, `max_features` e `contamination`.
- A busca inicial usa `random_state=42` e seleciona configurações pela média
  das métricas de validação nas seeds de dados. Compara dois conjuntos de
  features: o baseline e as features candidatas causais de histórico robusto
  por categoria, frequência recente por categoria e repetição aproximada de
  estabelecimento/valor.
- A ordem de seleção é F1 médio, average precision, precisão e menor taxa de
  falsos positivos; não consulta métricas de teste.
- Features candidatas usam apenas observações anteriores; registros com o
  mesmo timestamp não alimentam as features uns dos outros. IDs, rótulos e
  valores futuros não entram na matriz.
- A configuração selecionada é medida em validação com as demais seeds de
  modelo e no teste com todas as combinações de seeds de dados/modelo. A seleção
  não consulta o teste.

### PELT-L2 retrospectivo e causal/rolling

- A grade PELT usa 15 combinações de penalidade e tamanho mínimo. Os parâmetros
  são selecionados pela validação retrospectiva; a métrica causal/rolling é
  reportada para esses mesmos parâmetros e não é usada para uma segunda seleção.
- A configuração retrospectiva é escolhida por F1 médio de validação, depois
  precisão e menor MAE; todos os candidatos são avaliados nas seeds de dados.
- No modo retrospectivo, PELT segmenta a série inteira do split avaliado.
- No modo causal/rolling, PELT é ajustado em prefixos passados, amostrados a
  cada 7 dias. Uma quebra é alertada quando aparece em dois ajustes semanais
  consecutivos. Precisão/recall/F1 usam o limite estimado para parear eventos;
  o MAE mede a diferença absoluta entre a data do ponto verdadeiro e a data do
  alerta. O erro do limite estimado é reportado separadamente. Essa confirmação
  e o intervalo semanal fazem parte da definição da avaliação.
- O pareamento de pontos é guloso, 1:1, ordenado e limitado pela tolerância
  configurada em dias. Assim, cada previsão e cada ponto verdadeiro participa
  de no máximo um par. Sem pares correspondidos, o MAE é `null`/indefinido, não
  zero.
- O pareamento causal usa o limite estimado para contar eventos; seu MAE mede o
  atraso absoluto do alerta. O erro absoluto do limite estimado também é
  reportado separadamente.

### Reprodutibilidade e artefatos

- Os splits são cronológicos: treino antes de `calibration_start`, validação
  entre `calibration_start` e `test_start`, e teste a partir de `test_start`.
- Cada configuração de validação, teste e avaliação de estabilidade gera um
  run nos experimentos MLflow `isolation-forest-experiments-v2` e
  `change-point-experiments-v2`; o resumo fica em
  `financial-anomaly-benchmark-v2`.
- Os detalhes de validação e teste registram métricas e previsões por usuário,
  perfil e cenário nos artefatos dos runs. Avaliações finais também são
  gravadas em `output-v2/evaluations/`.
- O relatório e os resultados consolidados são
  `output-v2/benchmark-report-v2.md` e
  `output-v2/benchmark-results-v2.json`.
- Desvios-padrão são populacionais (`ddof=0`); os resumos incluem média,
  desvio-padrão, mínimo, máximo e quantidade de repetições definidas.

O laboratório é experimental. Métricas sintéticas não validam o desempenho
com dados reais nem constituem recomendação de produção. O caminho legado v1 e
seus artefatos permanecem preservados para comparação histórica.
