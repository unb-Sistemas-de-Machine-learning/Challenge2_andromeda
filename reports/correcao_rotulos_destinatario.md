# Correção dos rótulos do classificador por destinatário

Em 7 de dezembro de 2026, o experimento foi refeito com os sete rótulos originais do CSV. A fonte `data/reference/7categorias_base_de_nomes.csv` e o CSV `data/synthetic/transacoes_bancarias_15000.csv` usam `CASA_SERVIÇOS` e `LAZER`. O catálogo operacional `shared/finapp_common/sql/category_catalog_v1.sql`, introduzido em `f7fa8e7`, usa `CASA_UTILIDADES` e `LAZER_CULTURA`. O prompt anterior solicitou expressamente a conversão; a versão experimental anterior a implementou em `CATEGORY_MAP`. Essa conversão foi inadequada: a descrição de `CASA_UTILIDADES` no catálogo fala de itens domésticos, enquanto `CASA_SERVIÇOS` na fonte mistura contas, telecomunicações e academias.

O código de preparação agora preserva os códigos da fonte e valida as sete classes sem consultar o catálogo operacional. Isso é intencional para este experimento isolado: o novo modelo **não pode ser usado diretamente para gravar categorias da aplicação**, pois sua taxonomia não corresponde à do catálogo ativo. O CSV original, a versão anterior no SILO e o registro anterior do MLflow foram preservados como histórico.

## Execução corrigida

- Dataset no SILO: `datasets/prepared/synthetic/tx_synth_v3/latest.json`, versão `v3-7e3c17df7421`; SHA-256 da fonte `e047262e69ffa4600668c44b8d4feb92ed9c78420cad92ea7a6030e3ebd99ae4`.
- Manifesto: `CASA_SERVIÇOS → CASA_SERVIÇOS` e `LAZER → LAZER`; 2.143 transações em cada uma dessas classes.
- Airflow: `prepare_training_dataset` e `train_classifier` terminaram em `success`.
- MLflow: experimento `finapp-recipient-source-labels-experimental`, run `779f07e16fa64417b2f2630910fdf1a6`, modelo `finapp-recipient-source-labels-experimental`, versão 1. O carregamento pelo registro e a função `suggest_category` foram testados.
- Validação cruzada agrupada: macro-F1 por destinatário **0,502** para o modelo escolhido (`logreg_char24_c1`). Holdout sintético exploratório: macro-F1 por destinatário **0,535** e por transação **0,536**; acurácia por transação **0,534**.
- Passaram 8 testes de modelagem/inferência e 4 testes de preparação, incluindo uma verificação explícita da preservação dos dois rótulos.

| Categoria no holdout | Precisão por destinatário | Recall | F1 |
| --- | ---: | ---: | ---: |
| ALIMENTACAO | 0,455 | 0,333 | 0,385 |
| CASA_SERVIÇOS | 0,818 | 0,600 | 0,692 |
| EDUCACAO | 0,550 | 0,733 | 0,629 |
| LAZER | 0,350 | 0,467 | 0,400 |
| OUTRAS_DESPESAS | 0,467 | 0,467 | 0,467 |
| SAUDE | 0,778 | 0,467 | 0,583 |
| TRANSPORTE | 0,526 | 0,667 | 0,588 |

Trocar nomes das classes não melhora o modelo por si. A divisão versionada é calculada a partir da categoria e do destinatário; portanto, a correção também mudou quais destinatários ficaram em cada partição. Os resultados desta versão e os da anterior não medem uma diferença de desempenho causada apenas pelo nome dos rótulos. O CSV continua sintético, e o holdout já tinha sido inspecionado antes.
