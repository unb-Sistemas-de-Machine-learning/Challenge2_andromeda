# Classificador CNPJ: nomes comerciais filtrados

A versão anterior incluía nomes civis e foi substituída por este candidato. Dataset final: apenas `destinatario` e `categoria`. O cadastro CNAE fornece rótulos de atividade, não anotações de compras.

## Auditoria
Obtidos: 2800; removidos: 2241; mantidos: 559.

| Categoria | Registros |
| --- | ---: |
| SAUDE | 192 |
| LAZER | 96 |
| CASA_SERVIÇOS | 65 |
| ALIMENTACAO | 62 |
| EDUCACAO | 58 |
| OUTRAS_DESPESAS | 56 |
| TRANSPORTE | 30 |

## Avaliação
Acurácia 0.667; macro-F1 0.600; weighted-F1 0.681.

| Categoria | Precisão | Recall | F1 | Teste |
| --- | ---: | ---: | ---: | ---: |
| ALIMENTACAO | 0.625 | 0.714 | 0.667 | 7 |
| TRANSPORTE | 1.000 | 0.875 | 0.933 | 8 |
| CASA_SERVIÇOS | 0.556 | 0.556 | 0.556 | 9 |
| LAZER | 0.364 | 0.667 | 0.471 | 6 |
| EDUCACAO | 0.400 | 0.400 | 0.400 | 5 |
| SAUDE | 0.923 | 0.774 | 0.842 | 31 |
| OUTRAS_DESPESAS | 0.333 | 0.333 | 0.333 | 9 |

O modelo permanece experimental e não foi ativado na aplicação. A amostra é pequena e enviesada pelo filtro de nomes comerciais. O filtro, a divisão por empresa/nome e o treinamento estão em `scripts/clean_cnpj_business.py`.
