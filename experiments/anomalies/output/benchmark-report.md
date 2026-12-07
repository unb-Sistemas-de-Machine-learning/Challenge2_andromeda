# Relatório do laboratório de anomalias

- Seed: `42`
- Usuários: 100
- Transações: 55804
- SHA-256 do conjunto: `1adec40e25db6c71b10f6524f71af04a91328b75ba1cad8e5cc6a8642fe4926b`
- Início da validação: `2025-08-08`
- Início do teste: `2025-10-27`

Os parâmetros foram selecionados pelas métricas de validação. O conjunto de teste é apresentado somente como avaliação final.

## Isolation Forest

- Configuração selecionada: `{"contamination": 0.05, "max_features": 0.75, "max_samples": 0.75, "n_estimators": 1000}`
- F1 de validação: 0.3768
- F1 de teste: 0.3201
- Precisão de teste: 0.2231
- Recall de teste: 0.5658
- Average precision de teste: 0.2582
- Run de validação MLflow: `c9182a6c239e474aa57b795590ab4524`
- Run de teste MLflow: `d2228467a1704248ae65145f75bd4ac4`

## Change Point Detection (PELT-L2)

- Configuração selecionada: `{"min_size": 30, "penalty": 100000.0}`
- Tolerância de pareamento: 14 dias
- F1 de validação: 0.3137
- F1 de teste: 0.1882
- Precisão de teste: 0.1231
- Recall de teste: 0.4000
- Erro absoluto médio no teste: 4.50 dias
- Run de validação MLflow: `1f8d2fb3d3fc4e04b0ee0c2271561212`
- Run de teste MLflow: `9232e864a3824066bc9193a57eb031ff`

## Métricas de teste por perfil e cenário

### Isolation Forest

| Grupo | F1 | Precisão | Recall |
|---|---:|---:|---:|
| behavior:gradual_increase | 0.2973 | 0.2037 | 0.5500 |
| behavior:high_but_habitual | 0.4091 | 0.3103 | 0.6000 |
| behavior:multiple_changes | 0.3511 | 0.2578 | 0.5500 |
| behavior:natural_oscillations | 0.4820 | 0.4241 | 0.5583 |
| behavior:persistent_change | 0.4070 | 0.3125 | 0.5833 |
| behavior:seasonal_change | 0.4029 | 0.3544 | 0.4667 |
| behavior:small_frequent | 0.1610 | 0.0905 | 0.7250 |
| behavior:stable | 0.4718 | 0.4085 | 0.5583 |
| behavior:sudden_decrease | 0.3084 | 0.2143 | 0.5500 |
| behavior:sudden_increase | 0.2339 | 0.1543 | 0.4833 |
| behavior:temporary_change | 0.4218 | 0.3563 | 0.5167 |
| behavior:test_sudden_decrease | 0.3682 | 0.2624 | 0.6167 |
| behavior:test_sudden_increase | 0.2688 | 0.1984 | 0.4167 |
| behavior:variable_income | 0.4702 | 0.4061 | 0.5583 |
| behavior:variance_change | 0.2846 | 0.1882 | 0.5833 |
| profile:Camaleão | 0.2667 | 0.1841 | 0.4833 |
| profile:Construtor | 0.3841 | 0.2734 | 0.6458 |
| profile:Despreocupado | 0.1890 | 0.1294 | 0.3500 |
| profile:Planejador | 0.4168 | 0.2924 | 0.7250 |
| profile:Sonhador | 0.3563 | 0.2492 | 0.6250 |

#### Tipos de anomalia

| Tipo | F1 | Precisão | Recall |
|---|---:|---:|---:|
| extreme_purchase | 0.0636 | 0.0329 | 1.0000 |
| frequency_burst | 0.1953 | 0.1137 | 0.6920 |
| moderate_purchase | 0.0395 | 0.0204 | 0.6200 |
| near_time_duplicate | 0.0102 | 0.0053 | 0.1600 |
| repeat_on_different_date | 0.0064 | 0.0033 | 0.1000 |
| same_day_duplicate | 0.0070 | 0.0036 | 0.1100 |
| unusual_category | 0.0598 | 0.0309 | 0.9400 |
| unusual_merchant | 0.0255 | 0.0131 | 0.4000 |

### Change Point Detection

| Grupo | F1 | Precisão | Recall | Erro médio (dias) |
|---|---:|---:|---:|---:|
| behavior:gradual_increase | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:high_but_habitual | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:multiple_changes | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:natural_oscillations | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:persistent_change | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:seasonal_change | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:small_frequent | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:stable | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:sudden_decrease | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:sudden_increase | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:temporary_change | 1.0000 | 1.0000 | 1.0000 | 4.00 |
| behavior:test_sudden_decrease | 0.6000 | 0.6000 | 0.6000 | 5.33 |
| behavior:test_sudden_increase | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:variable_income | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| behavior:variance_change | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| profile:Camaleão | 0.2667 | 0.1818 | 0.5000 | 6.50 |
| profile:Construtor | 0.1250 | 0.0833 | 0.2500 | 5.00 |
| profile:Despreocupado | 0.2857 | 0.2000 | 0.5000 | 3.00 |
| profile:Planejador | 0.2105 | 0.1333 | 0.5000 | 4.50 |
| profile:Sonhador | 0.0952 | 0.0588 | 0.2500 | 3.00 |

## Limitações

- Os resultados são de dados sintéticos e não demonstram desempenho em dados reais.
- A segmentação temporal usa PELT com custo L2 e detecta mudanças de média.
- A configuração reportada foi escolhida na validação; não é uma recomendação automática para produção.
