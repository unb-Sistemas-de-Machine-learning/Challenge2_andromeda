# Benchmark autônomo — resultados locais

Ambiente: Windows, Python 3.11.7, NumPy; sem scikit-learn/torch. Dados: 10 correções de adaptação em `stage5_cases.json` e 26 casos sintéticos de estresse em `autonomous_stress_cases.json` (17 rotulados, 9 sem finalidade definível). Famílias e descrições de adaptação/avaliação disjuntas. Semente registrada 42; nenhuma aleatoriedade na seleção dos casos. Todos os rótulos e motivos são autorados, não transações observadas. Configurações congeladas antes da execução; nenhum modelo foi selecionado por esse teste. Resultados completos, precisão/recall/F1 por classe, matriz de confusão (incluindo abstenção) e previsões por ID: `autonomous_experiments_v3.json`.

| Abordagem no mesmo conjunto | Macro-F1 de sugestões | Cobertura de sugestões | Erro nas sugestões rotuladas | Sugestões nas 9 ambíguas | Latência mediana / p95 ms |
|---|---:|---:|---:|---:|---:|
| Maioria classe 1 | 0,065 | 1,000 | 0,706 | 9 | <0,001 / 0,001 |
| Baseline v1 congelado | 0,067 | 0,269 | 0,667 | 1 | 0,036 / 0,046 |
| Regras exatas | 0,467 | 0,192 | 0 | 0 | 0,003 / 0,004 |
| TF-IDF palavras | 0,574 | 0,269 | 0 | 0 | 0,009 / 0,019 |
| TF-IDF trigramas de caracteres (PoC) | 0,610 | 0,308 | 0 | 0 | 0,015 / 0,031 |
| Híbrido Etapa 5 antes / após correções | 0,492 / 0,773 | 0,462 / 0,577 | 0,364 / 0,143 | 1 / 1 | 0,661 / 0,756 (mediana) |
| Adaptativo v2 antes / após correções | 0,467 / 0,790 | 0,192 / 0,423 | 0 / 0 | 0 / 0 | 0,737 / 0,761 (mediana) |

O F1 conta abstenção como ausência de acerto na classe verdadeira. Precisão conta sugestões em casos sem finalidade como falsos positivos. **Cobertura de aceitação automática é 0 e erro entre aceitas é indefinido**, pois todas as saídas exigem revisão. A v2 evita sugestão baseada apenas no baseline estrangeiro e abstém diante de conflito entre evidências locais, por isso prefere segurança a cobertura. A PoC por caracteres reconheceu um caso adicional de erro ortográfico, mas não foi integrada: os 26 casos autorados não testam suficientemente confusões de empresas/serviços semelhantes. O conjunto tem aliases de regra e padrões de termos criados para exercitar os métodos; as métricas não generalizam a extratos brasileiros.

## Custo operacional

`autonomous_benchmark_v5.json` mede três rodadas de 40 previsões por escala, banco SQLite temporário e descrições fictícias neutras. O baseline foi carregado previamente para isolar custo de previsão; sua inicialização separada teve mediana 6,883 ms em cinco cargas locais. Medições usam `tracemalloc`, que adiciona overhead e não mede RSS/NumPy nativo.

| Correções | Etapa 5 mediana / p95 ms | V2 mediana / p95 ms | Primeiro acesso v2 com índice ms |
|---:|---:|---:|---:|
| 0 | 1,08 / 1,42 | 1,18 / 1,69 | 2,13 |
| 10 | 1,52 / 1,98 | 1,30 / 1,56 | 2,42 |
| 100 | 6,08 / 7,06 | 2,10 / 2,73 | 7,18 |

O cache verifica revisão do SQLite a cada chamada e reconstrói o índice após inserção/edição/exclusão. Em 100 correções, a primeira reconstrução custa mais que uma previsão quente, mas a mediana quente cai frente à Etapa 5, que reconstruía em toda chamada. Inserção mediana com 100 correções: 4,54 ms na Etapa 5 e 4,26 ms na v2; consulta `list()` mediana: 1,34 e 1,32 ms. Normalizar mil descrições fictícias levou 2,82 ms. Consultas exatas a configurações sintéticas de 5, 50 e 500 regras tiveram a mesma mediana arredondada de 0,0028 ms (mil consultas por escala); a tabela de aliases evita varredura linear, embora inicialização e memória cresçam com o catálogo. Pico de alocações Python nesta execução: ~1,26 MB; não interpretar como memória total do processo. Nenhuma chamada de rede, GPU ou download. Números são medições locais pequenas, não SLA.

Reproduzir sem sobrescrever resultados anteriores:

```powershell
.venv\Scripts\python.exe scripts\evaluate_stage5_hybrid.py --output-prefix reports\nova_reproducao_stage5
.venv\Scripts\python.exe scripts\autonomous_experiments.py --output reports\novo_experimento_sintetico.json
.venv\Scripts\python.exe scripts\benchmark_adaptive.py --output reports\novo_benchmark.json
```

Escolher nomes **novos** para os caminhos de saída. Os scripts recusam sobrescrita nesses modos. Resultados antigos das Etapas 1–5 foram mantidos. Não executar `scripts/train_bank_classifier.py` para esta missão: retreinaria artefato anterior sem novo dado adequado.
