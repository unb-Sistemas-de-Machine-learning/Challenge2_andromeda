# Candidato CNPJ 2026-11

O modelo foi treinado com nomes reais de estabelecimentos e empresas do cadastro CNPJ. Os rótulos são inferidos das atividades econômicas CNAE, não anotados manualmente para cada compra. O candidato não foi ativado na aplicação.

## Preparação e distribuição

- Registros obtidos: 2800; mantidos: 2800; nomes inválidos: 0; duplicados: 0; nomes ambíguos: 0.
- Nomes fantasia usados: 642; razões sociais usadas: 2158.
- Nomes fantasia disponíveis: 642; razões sociais disponíveis: 2800.
- Empresas distintas: 2799; estabelecimentos distintos: 2800.

| Categoria | Total | % | Treino | Validação | Teste |
| --- | ---: | ---: | ---: | ---: | ---: |
| ALIMENTACAO | 420 | 15.00 | 293 | 71 | 56 |
| TRANSPORTE | 410 | 14.64 | 277 | 65 | 68 |
| CASA_SERVIÇOS | 440 | 15.71 | 290 | 78 | 72 |
| LAZER | 408 | 14.57 | 296 | 65 | 47 |
| EDUCACAO | 419 | 14.96 | 295 | 64 | 60 |
| SAUDE | 418 | 14.93 | 286 | 71 | 61 |
| OUTRAS_DESPESAS | 285 | 10.18 | 197 | 45 | 43 |

## Seleção na validação

- logreg_char24: macro-F1 0.300.
- logreg_char24_balanced: macro-F1 0.288.
- Escolhido: `logreg_char24`.

## Teste independente

Acurácia 0.346; macro-F1 0.319; weighted-F1 0.336.

| Categoria | Precisão | Recall | F1 | Exemplos |
| --- | ---: | ---: | ---: | ---: |
| ALIMENTACAO | 0.282 | 0.393 | 0.328 | 56 |
| TRANSPORTE | 0.382 | 0.500 | 0.433 | 68 |
| CASA_SERVIÇOS | 0.381 | 0.333 | 0.356 | 72 |
| LAZER | 0.254 | 0.319 | 0.283 | 47 |
| EDUCACAO | 0.219 | 0.233 | 0.226 | 60 |
| SAUDE | 0.646 | 0.508 | 0.569 | 61 |
| OUTRAS_DESPESAS | 0.167 | 0.023 | 0.041 | 43 |

Matriz de confusão: linhas reais, colunas previstas, na ordem da tabela acima.

| Real \ Previsto | ALIMENTACAO | TRANSPORTE | CASA_SERVIÇOS | LAZER | EDUCACAO | SAUDE | OUTRAS_DESPESAS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ALIMENTACAO | 22 | 8 | 9 | 5 | 10 | 2 | 0 |
| TRANSPORTE | 14 | 34 | 6 | 5 | 8 | 1 | 0 |
| CASA_SERVIÇOS | 7 | 17 | 24 | 9 | 10 | 4 | 1 |
| LAZER | 7 | 10 | 5 | 15 | 9 | 1 | 0 |
| EDUCACAO | 13 | 12 | 7 | 10 | 14 | 2 | 2 |
| SAUDE | 9 | 2 | 2 | 9 | 6 | 31 | 2 |
| OUTRAS_DESPESAS | 6 | 6 | 10 | 6 | 7 | 7 | 1 |

Maiores confusões: CASA_SERVIÇOS → TRANSPORTE: 17; TRANSPORTE → ALIMENTACAO: 14; EDUCACAO → ALIMENTACAO: 13; EDUCACAO → TRANSPORTE: 12; OUTRAS_DESPESAS → CASA_SERVIÇOS: 10.

## Interpretação

O desempenho por classe é baixo, especialmente para nomes genéricos e razões sociais sem indicação da atividade. O balanceamento por peso foi testado na validação e não melhorou o macro-F1 nesta amostra. O baseline sintético anterior usa outra população e outra origem de rótulos; a comparação numérica direta não é válida. Esta amostra vem somente de `estabelecimentos0.parquet`, limitada a 150.000 ativos antes da seleção por classe. Veja `docs/cnpj-classifier.md` para reprodução e `config/cnpj_cnaes_2026_11.json` para os códigos e descrições oficiais usados.
