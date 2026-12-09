# Fontes brasileiras e classificação de destinatários

## Decisão

**Principal selecionado pelo usuário:** `models:/finapp-recipient-primary@champion` (versão 1), candidato sintético + CNPJ + INEP PE. Sua seleção prioriza o maior macro-F1 observado no extrato real: 0,462, ante 0,343 do sintético + CNPJ. A acurácia real caiu de 0,444 para 0,414 e o macro-F1 sintético caiu de 0,557 para 0,550. O modelo anteriormente aceito `models:/finapp-recipient-family-experimental/1` permanece preservado. As sete fontes solicitadas e a fonte adicional Rede Cultura Viva foram avaliadas separadamente.

A seleção atual foi uma decisão explícita do usuário após ver as métricas e substitui o critério experimental de promoção para este candidato. Para futuras escolhas, a regra documentada antes de novos ensaios é exigir ganho de macro-F1 de pelo menos 0,02 no holdout sintético e tolerar no máximo queda de 0,02 em macro-F1 e acurácia no extrato real, além de um teste novo por famílias. Esta regra foi escrita depois dos ensaios desta página e não os transforma em validação cega.

## Preparação das fontes

| Fonte | Lidos | Sem evidência / ambíguos | Outros excluídos | Duplicados | Mantidos | Classe |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| ANP | 45868 | 11264 | 0 | 6165 | 28439 | TRANSPORTE: 28439 |
| Cadastur | 57423 | 42571 | 0 | 1035 | 13817 | LAZER: 13817 |
| CNES | 645247 | 362913 | 140094 | 23523 | 118717 | SAUDE: 118717 |
| OSM Norte | 30028 | 18997 | 127 | 4351 | 6553 | EDUCACAO: 3684, ALIMENTACAO: 1092, LAZER: 594, SAUDE: 593, TRANSPORTE: 552, CASA_SERVIÇOS: 38 |
| INEP PE | 9957 | 264 | 7864 | 215 | 1614 | EDUCACAO: 1614 |
| e-MEC design | 2080 | 10 | 1010 | 658 | 402 | EDUCACAO: 402 |
| Rede Cultura Viva | 7257 | 6753 | 39 | 5 | 460 | LAZER: 460 |
| Mapa da Cultura | 1967 | 760 | 0 | 8 | 1199 | LAZER: 1199 |

Os CSVs preparados contêm exatamente `destinatario,categoria`. CNPJ, natureza jurídica, situação cadastral e atividade foram usados somente para selecionar e rotular os registros; não entram nos atributos do modelo. Cada ensaio acrescentou 100 nomes de uma fonte ao candidato sintético + CNPJ, com deduplicação por família frente ao desenvolvimento e aos dois conjuntos de avaliação. Dados privados nunca foram transmitidos às fontes.

## Holdout sintético fixo

105 destinatários, sete classes. Este holdout já havia sido inspecionado em experimentos anteriores; 13 nomes compartilham família de marca com o treino sintético + CNPJ. Portanto, não é um teste cego nem completamente independente por família.

| Modelo | Acurácia | Macro-F1 | Macro-F1 em famílias não vistas |
| --- | ---: | ---: | ---: |
| Anterior registrado | 0.571 | 0.571 | não reavaliado nesta rodada |
| Sintético + CNPJ | 0.562 | 0.557 | 0.484 |
| + ANP | 0.562 | 0.560 | 0.489 |
| + Cadastur | 0.562 | 0.558 | 0.486 |
| + CNES | 0.581 | 0.580 | 0.517 |
| + OSM Norte | 0.571 | 0.566 | 0.493 |
| + INEP PE | 0.552 | 0.550 | 0.477 |
| + e-MEC design | 0.552 | 0.551 | 0.479 |
| + Rede Cultura Viva | 0.552 | 0.549 | 0.476 |
| + Mapa da Cultura | 0.552 | 0.549 | 0.476 |

## Extrato bancário real

232 lançamentos rotulados de 67 destinatários; `EDUCACAO` não possui suporte. Os rótulos foram revisados por regras locais e não por comprovantes de compra. O CSV original permanece somente em `dadossensiveis/`. O extrato já foi inspecionado, logo os resultados são exploratórios.

| Modelo | Acurácia | Macro-F1 das seis classes presentes | Acurácia em famílias não vistas |
| --- | ---: | ---: | ---: |
| Anterior registrado | 0.341 | 0.306 | não reavaliado nesta rodada |
| Sintético + CNPJ | 0.444 | 0.343 | 0.326 |
| + ANP | 0.422 | 0.368 | 0.300 |
| + Cadastur | 0.448 | 0.346 | 0.332 |
| + CNES | 0.315 | 0.302 | 0.168 |
| + OSM Norte | 0.371 | 0.371 | 0.237 |
| + INEP PE | 0.414 | 0.462 | 0.289 |
| + e-MEC design | 0.444 | 0.387 | 0.326 |
| + Rede Cultura Viva | 0.444 | 0.351 | 0.326 |
| + Mapa da Cultura | 0.435 | 0.324 | 0.316 |

Nove dos 67 destinatários reais compartilham família de marca com o treino sintético + CNPJ; o recorte sem essas famílias está nos JSONs privados. Ele também não é um teste cego.

### F1 por categoria no extrato real

| Categoria | Anterior | Sintético + CNPJ | + ANP | + Cadastur | + CNES | + OSM Norte | + INEP PE | + e-MEC design | + Rede Cultura Viva | + Mapa da Cultura |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ALIMENTACAO | 0.229 | 0.341 | 0.350 | 0.341 | 0.300 | 0.237 | 0.341 | 0.341 | 0.500 | 0.350 |
| TRANSPORTE | 0.000 | 0.000 | 0.030 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| CASA_SERVIÇOS | 0.670 | 0.647 | 0.756 | 0.649 | 0.560 | 0.547 | 0.781 | 0.781 | 0.777 | 0.777 |
| LAZER | 0.609 | 0.609 | 0.556 | 0.593 | 0.700 | 0.667 | 0.560 | 0.700 | 0.173 | 0.184 |
| EDUCACAO | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| SAUDE | 0.211 | 0.235 | 0.333 | 0.267 | 0.044 | 0.571 | 1.000 | 0.286 | 0.444 | 0.444 |
| OUTRAS_DESPESAS | 0.119 | 0.224 | 0.183 | 0.224 | 0.208 | 0.205 | 0.090 | 0.212 | 0.212 | 0.190 |

### Principais confusões no extrato real

- Anterior: OUTRAS_DESPESAS → TRANSPORTE: 41; OUTRAS_DESPESAS → EDUCACAO: 27; CASA_SERVIÇOS → OUTRAS_DESPESAS: 15; CASA_SERVIÇOS → ALIMENTACAO: 14.
- Sintético + CNPJ: OUTRAS_DESPESAS → CASA_SERVIÇOS: 45; OUTRAS_DESPESAS → EDUCACAO: 25; CASA_SERVIÇOS → ALIMENTACAO: 14; CASA_SERVIÇOS → OUTRAS_DESPESAS: 7.
- + ANP: OUTRAS_DESPESAS → TRANSPORTE: 41; OUTRAS_DESPESAS → EDUCACAO: 24; CASA_SERVIÇOS → ALIMENTACAO: 14; CASA_SERVIÇOS → OUTRAS_DESPESAS: 11.
- + Cadastur: OUTRAS_DESPESAS → CASA_SERVIÇOS: 45; OUTRAS_DESPESAS → EDUCACAO: 25; CASA_SERVIÇOS → ALIMENTACAO: 14; CASA_SERVIÇOS → OUTRAS_DESPESAS: 7.
- + CNES: OUTRAS_DESPESAS → SAUDE: 40; CASA_SERVIÇOS → SAUDE: 38; OUTRAS_DESPESAS → EDUCACAO: 23; CASA_SERVIÇOS → ALIMENTACAO: 14.
- + OSM Norte: OUTRAS_DESPESAS → CASA_SERVIÇOS: 42; CASA_SERVIÇOS → ALIMENTACAO: 32; OUTRAS_DESPESAS → EDUCACAO: 28; CASA_SERVIÇOS → OUTRAS_DESPESAS: 12.
- + INEP PE: OUTRAS_DESPESAS → EDUCACAO: 72; CASA_SERVIÇOS → ALIMENTACAO: 14; CASA_SERVIÇOS → OUTRAS_DESPESAS: 13; ALIMENTACAO → TRANSPORTE: 7.
- + e-MEC design: OUTRAS_DESPESAS → EDUCACAO: 65; CASA_SERVIÇOS → ALIMENTACAO: 14; CASA_SERVIÇOS → OUTRAS_DESPESAS: 13; ALIMENTACAO → TRANSPORTE: 7.
- + Rede Cultura Viva: OUTRAS_DESPESAS → LAZER: 44; OUTRAS_DESPESAS → EDUCACAO: 23; CASA_SERVIÇOS → LAZER: 19; CASA_SERVIÇOS → OUTRAS_DESPESAS: 13.
- + Mapa da Cultura: OUTRAS_DESPESAS → LAZER: 45; OUTRAS_DESPESAS → EDUCACAO: 23; CASA_SERVIÇOS → ALIMENTACAO: 14; CASA_SERVIÇOS → LAZER: 13.

As matrizes completas de sete rótulos e precisão/recall por classe estão em `reports/baseline_registered_synthetic.json`, `models/recipient_synthetic_cnpj_*_candidate/evaluation.json` e `dadossensiveis/avaliacao_incremento_*.json`. Os arquivos privados não são versionados.

## MLflow e Airflow

O DAG `log_brazilian_source_evaluations` concluiu oito jobs no experimento MLflow `finapp-recipient-brazilian-source-evaluations` (ID 5). Esses runs preservam a avaliação histórica e estão marcados `decision=rejected`. Depois da escolha explícita do usuário, o DAG `promote_inep_pe_recipient` concluiu com sucesso e criou o run principal `bb2aef8cbbe2400ea4f72b28e743a197`, registrado como `finapp-recipient-primary/1` com alias `champion`. O carregamento pelo alias e uma inferência foram verificados. Somente métricas e JSON agregados do extrato real foram registrados.

| Fonte | Run ID de avaliação | Decisão histórica |
| --- | --- | --- |
| ANP | `ecc3a3bff90244cba7552e8476d2fa09` | rejeitado |
| Cadastur | `8a47c5839cd54a49821aca20709e9e7d` | rejeitado |
| CNES | `8892261b716542139d9f5c6bca0c1574` | rejeitado |
| OSM Norte | `31e46baeef2c4901bbcfb74594edc220` | rejeitado |
| INEP PE | `933e76393e7940c0a83bfbc4962b0fe5` | rejeitado |
| e-MEC design | `a4a6ce1ff4fc4a2b9a9889d04776d1de` | rejeitado |
| Rede Cultura Viva | `62fbede8cab845f2a09e010af9baba5d` | rejeitado |
| Mapa da Cultura | `af34646e8e544726b9dbf5be7687014b` | rejeitado |

## Disponibilidade das demais fontes

- OSM/Geofabrik: testado um extrato PBF da região Norte, não a cobertura nacional. A categoria veio das tags de estabelecimento, e nomes sem termo comercial explícito foram excluídos.
- INEP: o host do ZIP nacional encerrou a conexão. Foi testada a tabela de escolas de Pernambuco publicada pela Condepe/Fidem, derivada do Censo Escolar 2025 e Catálogo de Escolas; somente privadas ativas com CNPJ e nome institucional.
- e-MEC: o CSV oficial respondeu HTTP 403. Foi testado um recorte secundário documentado de cursos de design, somente instituições ativas com nome institucional; não representa todas as IES brasileiras.
- Mapa da Cultura: o endereço legado respondeu HTTP 403; o endpoint nacional `mapassaas.cultura.gov.br` funcionou. A consulta filtrou na origem teatros, museus e centros culturais privados ativos; nomes sem termo explícito de estabelecimento foram excluídos.
- Rede Cultura Viva: fonte adicional correlata e distinta, com CSV oficial de espaços coletivos. O CSV original incluía dados pessoais, que não foram persistidos nem enviados ao MLflow.
- As oito fontes têm URL, esquema e regras de filtragem nos scripts `scripts/prepare_*` e nos JSONs de auditoria.

## Execução e limites

Os scripts `prepare_*` fazem a coleta e materializam CSV/Parquet. `evaluate_*_increment.py` e `evaluate_remaining_increment.py` reconstroem o desenvolvimento sintético e o CNPJ anterior, acrescentam até 100 nomes por fonte e avaliam o mesmo holdout e o mesmo CSV real localmente. Não houve escolha de hiperparâmetros pelo extrato. A fonte CNPJ original ainda usa rótulos inferidos de CNAE, e os dados sintéticos usam rótulos artificiais; nenhuma métrica mede de forma definitiva compras futuras.
