# FinApp — relatório do laboratório e testes de anomalias

**Data:** 08/12/2026  
**Base analisada:** `projeto-alertas-v2.zip`  
**Objetivo:** consolidar o que já existe, ampliar a cobertura de testes e preparar uma execução de estresse com rastreamento no MLflow.

## 1. Arquivos e arquitetura identificados

- `shared/finapp_common/anomalies.py`: funções puras para gasto incomum (mediana, MAD, Z-score robusto e P90), duplicidades, aumento persistente de gastos, Isolation Forest e pontos de mudança.
- `experiments/anomalies/dataset.py`: gerador sintético determinístico, com perfis financeiros, cenários comportamentais e rótulos de anomalia.
- `experiments/anomalies/features.py`: features históricas; as features candidatas usam somente observações anteriores e evitam vazamento entre transações no mesmo instante.
- `experiments/anomalies/metrics.py`: precisão, recall, F1, average precision, métricas temporais e agregações por perfil/cenário.
- `experiments/anomalies/database.py`: carga e leitura do esquema canônico em PostgreSQL no banco isolado do laboratório.
- `experiments/anomalies/runner.py`: benchmark v1/v2 e registro de parâmetros, métricas, resultados e artefatos no MLflow.
- `docker-compose.anomaly-lab.yml`: banco experimental isolado em volume/rede próprios; o runner não tem rota para o banco principal.
- `tests/test_anomalies.py` e `tests/test_anomaly_experiments.py`: cobertura unitária já existente.

## 2. Cobertura adicionada nesta etapa

Novo arquivo: `tests/test_anomaly_stress.py`.

Ele valida:
- geração determinística com seed fixa;
- massa superior a 10.000 transações (50 usuários, 6 meses);
- unicidade dos identificadores;
- presença de duplicidades no mesmo dia e próximas no tempo;
- compras extremas/moderadas, categorias e estabelecimentos incomuns e picos de frequência;
- múltiplos cenários comportamentais;
- entradas e despesas com sinais coerentes;
- funções centrais de gasto incomum, duplicidade e aumento persistente.

A configuração de 50 usuários e 6 meses gera aproximadamente 14,5 mil transações (a contagem exata é registrada no manifesto do dataset). O gerador atual impõe mínimo de 50 usuários e 6 meses para manter diversidade e splits temporais úteis.

## 3. Como executar os testes locais

Na raiz do projeto:

```powershell
python -m pytest -q tests/test_anomalies.py tests/test_anomaly_experiments.py tests/test_anomaly_stress.py
```

## 4. Execução de estresse com MLflow

Foi adicionado `scripts/run_anomaly_stress.ps1`. Ele:
1. valida a configuração Compose;
2. inicia somente o PostgreSQL isolado do laboratório e o MLflow (com suas dependências);
3. aguarda `http://localhost:5000/health`;
4. executa o benchmark v2 com 50 usuários, 6 meses, seed de dados 2026 e seed de modelo 42;
5. grava os runs no MLflow e os artefatos em `experiments/anomalies/output-v2/`.

Execute no PowerShell, na raiz do repositório:

```powershell
.\scripts\run_anomaly_stress.ps1
```

O experimento registra os modelos Isolation Forest e PELT, parâmetros selecionados, métricas de validação/teste, resultados por perfil/cenário, manifesto e dataset sintético. O experimento v2 seleciona parâmetros na validação e reserva o teste para avaliação final.

**Estado desta entrega:** a execução do benchmark/registro remoto no MLflow não foi disparada neste ambiente, pois não há Docker CLI nem acesso ao serviço MLflow do usuário. O script está preparado para executar no ambiente local do projeto; não se deve afirmar que novos runs foram registrados antes de executá-lo e conferir a interface do MLflow.

## 5. Resultados históricos já presentes no ZIP

O ZIP já continha resultados de um benchmark v1 com 100 usuários e 55.804 transações:

| Modelo | Precisão | Recall | F1 |
|---|---:|---:|---:|
| Isolation Forest | 0,2231 | 0,5658 | 0,3201 |
| PELT-L2 (pontos de mudança) | 0,1231 | 0,4000 | 0,1882 |

O Isolation Forest recuperou parte das anomalias, mas com muitos falsos positivos. O PELT apresentou baixa precisão. Esses resultados são históricos do artefato encontrado no ZIP, não resultados da nova massa de estresse.

## 6. Cenários cobertos e limitações conhecidas

**Já representados no gerador atual:**
- transações normais e oscilações naturais;
- compra extrema/moderada;
- categoria ou estabelecimento incomum;
- pico de frequência;
- duplicidade no mesmo dia, duplicidade próxima no tempo e repetição em data diferente;
- perfis com aumento/diminuição súbitos, aumento gradual/persistente, alteração temporária/variância/sazonalidade e renda variável;
- receitas e despesas.

**Ainda não devem ser considerados validados como detecção operacional:**
- estornos/reembolsos como classe própria (a massa atual distingue receitas e despesas, mas não modela estorno explicitamente);
- histórico insuficiente como classe dedicada de ground truth;
- isolamento multiusuário na API de alertas (o ZIP não contém rota operacional `/alerts` nem persistência de alertas; `ops.alert_state` não substitui uma tabela de conteúdo de alertas);
- idempotência da geração de alertas operacionais e ciclo de status pela API;
- execução end-to-end a partir da importação real até a Central de Alertas.

O laboratório avalia modelos sobre dados sintéticos; ele não comprova que a rota de produção ou a Central de Alertas esteja integrada.

## 7. Próximas etapas recomendadas

1. Executar os testes locais e guardar a saída.
2. Rodar `scripts/run_anomaly_stress.ps1`.
3. Conferir no MLflow os experimentos `isolation-forest-experiments-v2`, `change-point-experiments-v2` e `financial-anomaly-benchmark-v2`.
4. Avaliar falsos positivos/negativos e ajustar limiares somente com validação.
5. Implementar/validar a integração operacional: serviço → persistência de alertas → API autenticada → frontend → DAG.
6. Acrescentar cenários explícitos de estorno e histórico insuficiente antes de declarar cobertura completa do escopo.

## 8. Segurança e isolamento

A execução usa `docker-compose.anomaly-lab.yml`, banco `anomaly-db`, volume `anomaly_lab_postgres_data` e rede interna `challenge2_andromeda_anomaly_lab`. Não usa nem limpa o banco principal. O carregador do laboratório remove somente usuários sintéticos identificados pelo padrão de e-mail da seed no banco isolado. Não execute comandos de remoção manual no banco principal.
