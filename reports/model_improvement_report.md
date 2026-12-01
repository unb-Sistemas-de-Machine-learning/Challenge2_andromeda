# Etapa 2 — melhoria do classificador de despesas

Execução local em 29/11/2026. Diagnóstico prévio em [error_analysis.md](error_analysis.md). Partições `train.jsonl`, `validation.jsonl` e `test.jsonl` da Etapa 1 foram mantidas. O v1 foi reproduzido exatamente antes do treinamento. Todas as métricas completas por classe, candidatos, matrizes, limiares e intervalos estão em [improvement_results.json](improvement_results.json) e [improvement_results.csv](improvement_results.csv); `results.json/csv` da Etapa 1 não foram alterados.

## Comparação controlada

Onze candidatos: baseline v1, TF-IDF de palavras/caracteres/combinado com regressão logística SGD, ajustes de regularização e pesos de classe/família, além de Complement Naive Bayes com palavras e caracteres. Pesos usaram apenas o treino: fatores inversos de frequência por classe e/ou família, com raiz quadrada e média normalizada a 1. O conjunto de validação escolheu o maior **macro-F1 por família**, com macro-F1 por linha como desempate. Uma família gera uma única previsão por voto majoritário; os resultados por linha estão ao lado. Nenhum candidato usou valor, data, localização, saldo ou rótulo como entrada. `scikit-learn` continuou indisponível; LinearSVC não foi executado. O SGD e o ComplementNB reutilizam as implementações NumPy existentes.

| Candidato | F1 val linhas | F1 val famílias | F1 teste linhas | F1 teste famílias | Recall teste 1 / 2 / 3 / 5 | Treino s | Artefato estimado B | Latência fim a fim mediana ms |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| baseline_v1 | 0,519 | 0,396 | 0,241 | 0,313 | 0,988 / 0,088 / 0,121 / 0,008 | 0,218 | 82715 | 0,025 |
| word | 0,428 | 0,330 | 0,225 | 0,314 | 1,000 / 0,059 / 0,121 / 0,008 | 0,188 | 20355 | 0,016 |
| combined | 0,516 | 0,385 | 0,241 | 0,318 | 0,994 / 0,088 / 0,121 / 0,008 | 0,219 | 98551 | 0,026 |
| char_alpha_001 | 0,461 | 0,409 | 0,377 | 0,376 | 0,733 / 0,647 / 0,121 / 0,024 | 0,209 | 82781 | 0,026 |
| char_class | 0,471 | 0,436 | 0,403 | 0,396 | 0,988 / 0,647 / 0,121 / 0,040 | 0,216 | 82708 | 0,024 |
| char_group | 0,463 | 0,542 | 0,211 | 0,336 | 0,981 / 0,118 / 0,000 / 0,056 | 0,209 | 82791 | 0,024 |
| char_group_class | 0,473 | 0,460 | 0,168 | 0,336 | 0,596 / 0,118 / 0,000 / 0,081 | 0,209 | 82819 | 0,024 |
| word_group_class | 0,524 | 0,429 | 0,195 | 0,285 | 1,000 / 0,059 / 0,000 / 0,048 | 0,184 | 20444 | 0,016 |
| combined_group_class | 0,470 | 0,449 | 0,166 | 0,330 | 0,602 / 0,118 / 0,000 / 0,073 | 0,213 | 98691 | 0,026 |
| word_complement_nb | 0,526 | 0,473 | 0,234 | 0,364 | 0,988 / 0,059 / 0,137 / 0,016 | 0,003 | 20901 | 0,016 |
| char_complement_nb | 0,578 | 0,448 | 0,387 | 0,401 | 0,677 / 0,706 / 0,387 / 0,032 | 0,003 | 94677 | 0,025 |

Acurácia e weighted-F1 de cada candidato estão no JSON/CSV. As matrizes de confusão do teste usam linhas verdadeiras e colunas previstas, ordem 1, 2, 3, 5:

- `baseline_v1`: `[[159, 0, 1, 1], [31, 3, 0, 0], [81, 0, 15, 28], [123, 0, 0, 1]]`
- `word`: `[[161, 0, 0, 0], [27, 2, 4, 1], [48, 33, 15, 28], [123, 0, 0, 1]]`
- `combined`: `[[160, 0, 1, 0], [31, 3, 0, 0], [81, 0, 15, 28], [123, 0, 0, 1]]`
- `char_alpha_001`: `[[118, 0, 1, 42], [12, 22, 0, 0], [81, 0, 15, 28], [121, 0, 0, 3]]`
- `char_class`: `[[159, 0, 1, 1], [11, 22, 0, 1], [81, 0, 15, 28], [115, 4, 0, 5]]`
- `char_group`: `[[158, 0, 0, 3], [29, 4, 0, 1], [96, 0, 0, 28], [113, 4, 0, 7]]`
- `char_group_class`: `[[96, 0, 0, 65], [27, 4, 0, 3], [94, 0, 0, 30], [110, 4, 0, 10]]`
- `word_group_class`: `[[161, 0, 0, 0], [31, 2, 0, 1], [17, 33, 0, 74], [114, 4, 0, 6]]`
- `combined_group_class`: `[[97, 0, 0, 64], [28, 4, 0, 2], [94, 0, 0, 30], [111, 4, 0, 9]]`
- `word_complement_nb`: `[[159, 0, 0, 2], [27, 2, 4, 1], [46, 33, 17, 28], [115, 4, 3, 2]]`
- `char_complement_nb`: `[[109, 41, 3, 8], [6, 24, 3, 1], [48, 0, 48, 28], [116, 4, 0, 4]]`

O candidato escolhido pela validação foi **char_group**, com macro-F1 por família 0,542 contra 0,396 do v1. No teste, seu macro-F1 por linha foi **0,211** contra **0,241** do v1; por família, 0,336 contra 0,313. A distribuição de previsões não confirma melhora equilibrada: os recalls de Transporte, Moradia e contas e Lazer e compras do selecionado foram 0,118, 0,000 e 0,056. A classe 3 caiu a zero.

No teste, `char_class` e `char_complement_nb` tiveram macro-F1 por linha de 0,403 e 0,387. Esses números são **exploratórios após a seleção prévia**; escolhê-los agora pelo teste violaria o protocolo. Seus intervalos bootstrap pareados por família para a diferença contra v1 incluem zero: `char_class` [-0,017; 0,261]; `char_complement_nb` [-0,107; 0,374]. Para o candidato selecionado, a diferença no teste tem intervalo [-0,164; 0,080]. O bootstrap reamostrou famílias dentro de cada classe, 1.000 vezes; não tratou transações recorrentes como independentes. Há somente cinco famílias de Moradia e contas em validação e teste, então os intervalos ainda são frágeis.

## Risco versus cobertura

Critério operacional declarado antes da avaliação do teste: na validação, erro por linha ≤10%, erro por família ≤10%, pelo menos 20 famílias aceitas, nenhuma família com mais de 25% das aceitações e limite superior de Wilson 95% para erro por família ≤20%. Scores softmax não são probabilidades calibradas. A tabela mostra limiares ilustrativos; o JSON contém todos de 0,35 a 0,90, incluindo distribuição das classes aceitas.

| Modelo | Limiar | Aceitas val / famílias | Erro val linha | Erro val família | Wilson sup. | Maior família val | Aceitas teste / famílias | Erro teste linha |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_v1 | 0,400 | 417 / 43 | 0,048 | 0,256 | 0,402 | 0,496 | 306 / 47 | 0,618 |
| baseline_v1 | 0,500 | 289 / 19 | 0,021 | 0,158 | 0,376 | 0,716 | 70 / 19 | 0,143 |
| baseline_v1 | 0,600 | 266 / 10 | 0,004 | 0,100 | 0,404 | 0,778 | 6 / 5 | 0,000 |
| char_group | 0,400 | 465 / 52 | 0,092 | 0,288 | 0,423 | 0,445 | 289 / 50 | 0,664 |
| char_group | 0,500 | 397 / 25 | 0,018 | 0,120 | 0,300 | 0,521 | 106 / 29 | 0,434 |
| char_group | 0,600 | 302 / 14 | 0,000 | 0,000 | 0,215 | 0,685 | 40 / 12 | 0,725 |

**Nenhum limiar passou** o critério pré-declarado na validação; a política para aceitação sem revisão tem cobertura zero. No v1, limiar 0,50 aceitou 70 linhas do teste, 69 previstas como Alimentação e uma como Lazer e compras, com 10 erros. Isso demonstra que a cobertura total esconde concentração por classe. No candidato selecionado, o limiar 0,50 aceitou 106 linhas, com erro 0,434; a distribuição prevista entre aceitas foi {'1': 76, '2': 0, '3': 0, '5': 30}. Nenhuma dessas simulações autoriza uso sem revisão.

## Decisão e limitações

**Manter `models/bank_transactions_v1/` como modelo padrão.** O candidato definido somente pela validação foi salvo separadamente em `models/bank_transactions_stage2_candidate/` (83142 B efetivos), mas não ativado; sua metadata tem limiar `null`, portanto a interface compatível se abstém de todas as sugestões se ele for carregado. A interface padrão `BankExpenseClassifier()` permanece funcional e continua marcando toda previsão com `requer_revisao: true` e `confianca: null`. Não há evidência consistente para alegar melhoria de generalização. A principal limitação observada é a pequena diversidade de famílias, o desequilíbrio de famílias por classe e a mudança de padrões de descrição entre partições. **Saúde (4) não foi treinada nem avaliada.** Nenhuma regra lexical foi adicionada: padrões vistos em poucos comerciantes ou na validação não sustentam precisão para estabelecimentos novos.

## Reproduzir

```powershell
.venv\Scripts\python.exe scripts\analyze_bank_errors.py
.venv\Scripts\python.exe scripts\improve_bank_classifier.py
.venv\Scripts\python.exe scripts\write_improvement_report.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Próximo passo: obter dados rotulados adicionais, sobretudo famílias de Moradia e contas, Lazer e compras e Saúde, e um novo conjunto externo brasileiro mantido intacto. Com mais famílias independentes, repetir a seleção e confirmar os candidatos de pesos de classe e ComplementNB em um teste ainda não consultado.
