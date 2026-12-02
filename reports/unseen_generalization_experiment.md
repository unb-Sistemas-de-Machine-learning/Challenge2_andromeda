# Etapa 2 — generalização para empresas desconhecidas

## Protocolo e origem

Dataset sintético imutável: `C:\Users\dvmrn\Repositórios\Challenge2_andromeda\data\synthetic\transacoes_bancarias_10000.csv`; SHA-256 `c58e1a6bd112806013d17e4201e0536d55e760cc79f650aaff14e6c911172cad`. São 10.000 transações, 500 empresas, cinco categorias equilibradas e 20 transações por empresa. Os rótulos são associações artificiais fixas por destinatário.

Sementes: [101, 211, 307, 401, 503]. Cada divisão usa 350 empresas para treino, 75 para validação e 75 para teste, com 70/15/15 empresas por categoria. Nenhum destinatário cruza partições. As cinco divisões se sobrepõem; médias e desvios-padrão são descritivos, sem tratar as 20 transações da empresa como observações independentes.

Atributos explicitamente permitidos: A = `destinatario`; B = `destinatario` e `valor_brl`. Datas e horários não entram no registro de modelagem, na partição, na normalização, no ajuste ou na seleção. O valor usa log1p, padronização pela média e desvio do treino, e corte em [-3, 3]. O mesmo vocabulário TF-IDF, classificador SGD multinomial, regularização e divisões são usados em A e B.

## Linha de base anterior

Na avaliação anterior da seed 42, o modelo de caracteres obteve F1 macro 0.498, acurácia 0.493, precisão macro 0.508 e recall macro 0.493. Havia 350/75/75 empresas e 760 erros em 38 destinatários. A variante antiga com valor e tempo teve F1 macro 0.529; continha recursos temporais e foi excluída desta etapa. A avaliação anterior já orientou a escolha de famílias textuais; os testes atuais não são uma validação externa independente.

## Auditoria de dados e vazamento

Categoria fixa por empresa: True. Nomes que contêm literalmente uma categoria: 5; esse termo é retirado apenas do texto preditivo. Colisões após normalização comercial: 0. A geração anterior registrou zero duplicatas integrais. Marcas aparentadas podem continuar correlacionadas entre grupos; não foram tratadas como empresas idênticas sem evidência independente.

Medianas de valor por categoria (R$): alimentação 45.91, gastos_fixos 113.28, lazer 39.12, saúde 82.34, transporte 54.73. Essas faixas são artificiais e podem favorecer B.

Não há campo independente e verificado de atividade comercial; nenhum dado comercial foi incorporado. Um baseline de regras lexicais não foi adotado, pois criar regras a partir dos rótulos deste catálogo introduziria conhecimento do alvo na avaliação.

## Busca textual exploratória

Somente `destinatario` foi usado. A seleção considera a média do F1 macro nas cinco validações agrupadas; nenhuma métrica de teste participa da escolha. Normalização comercial remove acentos, pontuação e sufixos jurídicos genéricos; nomes originais e grupos são preservados.

| Configuração | Representação | Normalização | alpha | F1 macro val. médio | DP |
|---|---|---|---:|---:|---:|
| word_1 | word | basic | 0.001 | 0.517 | 0.016 |
| word_1_2 | word | basic | 0.001 | 0.513 | 0.025 |
| char_2_4 | char | basic | 0.001 | 0.601 | 0.041 |
| char_3_5 | char | basic | 0.001 | 0.576 | 0.036 |
| combined_1_2_2_4 | combined | basic | 0.001 | 0.601 | 0.040 |
| combined_1_2_3_5_norm | combined | commercial | 0.001 | 0.601 | 0.031 |
| char_3_5_norm_reg | char | commercial | 0.1 | 0.551 | 0.051 |
| combined_1_2_3_5_norm_reg | combined | commercial | 0.1 | 0.566 | 0.036 |

Configuração textual selecionada: **combined_1_2_2_4**. F1 macro médio de validação 0.601. O baseline de classe majoritária obteve F1 macro médio de teste 0.067.

## Comparação final pareada

| Métrica | A: destinatário | B: destinatário + valor | B − A |
|---|---:|---:|---:|
| F1 macro médio | 0.6462 | 0.6519 | +0.0057 |
| DP do F1 macro | 0.0285 | 0.0191 | -0.0093 |
| Acurácia média | 0.6480 | 0.6537 | +0.0057 |
| Precisão macro média | 0.6538 | 0.6579 | +0.0041 |
| Recall macro médio | 0.6480 | 0.6537 | +0.0057 |
| F1 ponderado médio | 0.6462 | 0.6519 | +0.0057 |
| Treino médio (s) | 1.6128 | 1.6240 | +0.0112 |
| Inferência média (ms/linha) | 0.0220 | 0.0267 | +0.0047 |

Resultados por divisão:

| Seed | F1 macro A | F1 macro B | Diferença | Previsões diferentes | B corrige A | B piora A |
|---:|---:|---:|---:|---:|---:|---:|
| 101 | 0.655 | 0.654 | -0.001 | 64 | 7 | 6 |
| 211 | 0.592 | 0.616 | +0.024 | 135 | 55 | 15 |
| 307 | 0.662 | 0.669 | +0.006 | 56 | 19 | 9 |
| 401 | 0.674 | 0.668 | -0.006 | 92 | 30 | 43 |
| 503 | 0.648 | 0.652 | +0.004 | 97 | 28 | 23 |

Diferença pareada média de F1 macro B − A: +0.0057; DP 0.0102. Total de previsões diferentes nas cinco avaliações: 444. Cada intervalo de reamostragem por seed usa destinatários inteiros como unidade; são intervalos descritivos, não inferência sobre bancos reais.

| Seed | IC descritivo 95% da diferença B − A, por empresa |
|---:|---:|
| 101 | [-0.009, +0.008] |
| 211 | [-0.006, +0.067] |
| 307 | [-0.009, +0.030] |
| 401 | [-0.032, +0.024] |
| 503 | [-0.020, +0.035] |

## Resultados por categoria e matrizes de confusão

Médias de precisão, recall e F1 nos cinco testes:

| Categoria | Precisão A | Recall A | F1 A | Precisão B | Recall B | F1 B |
|---|---:|---:|---:|---:|---:|---:|
| alimentação | 0.626 | 0.547 | 0.583 | 0.641 | 0.560 | 0.598 |
| gastos_fixos | 0.639 | 0.680 | 0.657 | 0.658 | 0.715 | 0.683 |
| lazer | 0.606 | 0.640 | 0.620 | 0.596 | 0.645 | 0.617 |
| saúde | 0.809 | 0.787 | 0.795 | 0.814 | 0.775 | 0.792 |
| transporte | 0.588 | 0.587 | 0.576 | 0.582 | 0.573 | 0.570 |

Matrizes de confusão por seed e variante, com linhas verdadeiras e colunas previstas na ordem alimentação, gastos_fixos, lazer, saúde, transporte:

- Seed 101: A = `[[180, 20, 40, 0, 60], [20, 180, 80, 20, 0], [20, 40, 200, 0, 40], [0, 40, 0, 260, 0], [20, 40, 60, 20, 160]]`; B = `[[180, 21, 34, 0, 65], [20, 184, 76, 20, 0], [22, 38, 200, 0, 40], [1, 23, 14, 262, 0], [33, 39, 53, 20, 155]]`.
- Seed 211: A = `[[160, 20, 40, 20, 60], [40, 200, 20, 0, 40], [0, 60, 160, 0, 80], [40, 20, 0, 200, 40], [40, 40, 40, 20, 160]]`; B = `[[162, 18, 51, 19, 50], [29, 221, 20, 1, 29], [11, 54, 173, 0, 62], [34, 36, 2, 197, 31], [25, 53, 43, 12, 167]]`.
- Seed 307: A = `[[160, 40, 80, 0, 20], [20, 240, 20, 0, 20], [40, 40, 200, 0, 20], [0, 20, 20, 260, 0], [60, 20, 40, 40, 140]]`; B = `[[160, 24, 81, 0, 35], [11, 248, 21, 0, 20], [40, 34, 206, 0, 20], [0, 18, 26, 256, 0], [64, 17, 35, 44, 140]]`.
- Seed 401: A = `[[160, 20, 20, 40, 60], [20, 180, 60, 20, 20], [40, 20, 200, 20, 20], [0, 40, 20, 200, 40], [20, 0, 0, 0, 280]]`; B = `[[172, 19, 20, 29, 60], [20, 185, 54, 21, 20], [47, 24, 188, 20, 21], [0, 34, 19, 204, 43], [20, 10, 4, 8, 258]]`.
- Seed 503: A = `[[160, 20, 40, 0, 80], [20, 220, 40, 20, 0], [0, 40, 200, 20, 40], [40, 0, 0, 260, 0], [60, 40, 20, 40, 140]]`; B = `[[166, 13, 34, 0, 87], [11, 234, 30, 25, 0], [0, 38, 201, 22, 39], [34, 12, 10, 244, 0], [51, 38, 43, 28, 140]]`.

## Erros e robustez

O CSV de erros resume destinatários com ao menos uma previsão incorreta. Nas cinco divisões, B corrigiu 139 transações que A errou e piorou 96 que A acertou. Isso não equivale a observações independentes: cada empresa possui 20 transações.

Erros por categoria verdadeira nas cinco divisões: alimentação: A 680, B 660; gastos_fixos: A 480, B 428; lazer: A 540, B 532; saúde: A 320, B 337; transporte: A 620, B 640.

Empresas com mais erros no conjunto de divisões: Angeloni (alimentação, A 60, B 60); FGV (gastos_fixos, A 60, B 32); Brasil Cacau (alimentação, A 40, B 40); ClickBus (transporte, A 40, B 40); Fasano (lazer, A 40, B 40); Guanabara (alimentação, A 40, B 40); Lavoisier (saúde, A 40, B 40); Lufthansa (transporte, A 40, B 40).

Robustez textual: médias de F1 macro por transformação, mantendo categoria e grupo de origem:

| Transformação | A | B |
|---|---:|---:|
| abbreviated | 0.473 | 0.491 |
| accents_punctuation | 0.607 | 0.611 |
| controlled_noise | 0.593 | 0.603 |
| spacing | 0.643 | 0.650 |
| statement_wrapper | 0.609 | 0.628 |
| uppercase | 0.646 | 0.652 |

## Conclusão e limites

O valor melhorou 3 de 5 divisões, com diferença média de F1 macro +0.006 e DP 0.010. O ganho não foi consistente; prefira A, somente destinatário, como opção mais simples até obter dados independentes.

O conjunto sintético fixa um rótulo por empresa e gera valores com faixas relacionadas à categoria; o desempenho mede essas regras artificiais. Os destinatários das cinco divisões se repetem entre avaliações. O modelo principal e sua API não foram alterados. A próxima etapa com maior potencial é coletar transações brasileiras autorizadas e rotuladas de forma independente, incluindo finalidade da compra. Não implantar estes artefatos com base neste experimento.

## Reprodução

```powershell
python scripts/improve_unseen_generalization.py
python -m unittest discover -s tests -q
```
