# Benchmark de classificação de gastos — resultados medidos

Execução local em 29/11/2026, Python 3.11.7, NumPy 2.4.6, semente 42. Os dados e pesos existentes não foram alterados. Os detalhes de todas as 36 combinações, métricas por classe, matrizes de confusão, limiares e latências estão em [`results_synthetic_benchmark.json`](results_synthetic_benchmark.json) e [`results_synthetic_benchmark.csv`](results_synthetic_benchmark.csv).

## Dados e mapeamento

`archive.zip/synthetic_fraud_data.csv`: 7.483.766 transações **sintéticas de fraude**, 2.934.232.016 B descompactados, 105 nomes de estabelecimentos. Há 804.800 linhas marcadas `Brazil`, mas nomes, moedas e geração sintética não permitem tratá-las como despesas reais brasileiras. A proveniência e a licença do ZIP não constam do projeto. A amostra determinística de execução contém 4.200 linhas: 2.100 marcadas `Brazil` e 2.100 dos demais países, sem duplicatas exatas de `(merchant, amount, timestamp)` nessa amostra. O arquivo completo não foi verificado quanto a duplicatas exatas.

As oito categorias originais são Healthcare (936.770), Restaurant (936.178), Entertainment (936.173), Retail (935.883), Travel (935.790), Gas (935.401), Grocery (934.029) e Education (933.542). Restaurant/Grocery → 1; Gas → 2; Healthcare → 4; Entertainment/Retail → 5. Travel e Education foram excluídas por ambiguidade ou ausência de categoria correspondente. **Não há amostras para 3, Moradia e contas.** Logo, nenhuma métrica aqui avalia o problema completo de cinco classes. `merchant_category` foi usado só como rótulo, jamais como entrada. Valor, timestamp e hora existem; descrição é apenas o nome do estabelecimento. Campos de cartão, cliente e fraude não foram usados nem exportados.

Cada coorte teve treino/validação/teste separados. A divisão estratificada usa 60/20/20% por classe. O protocolo por estabelecimento mantém cada nome inteiro em uma única partição. Hiperparâmetros e seleção de configuração usaram apenas validação. O teste não foi usado para seleção.

## Comparação principal

| Coorte | Protocolo | Modelo escolhido pela validação | N teste | Acurácia | Macro-F1 | Weighted-F1 | Treino | Latência mediana / p95 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Marcada Brazil | Estratificado | TF-IDF palavras + logística SGD | 420 | 1,000 | 1,000 | 1,000 | 0,22 s | 0,009 / 0,011 ms |
| Marcada Brazil | Estabelecimento novo | TF-IDF combinado + logística SGD | 471 | 0,306 | 0,177 | 0,244 | 0,25 s | 0,016 / 0,027 ms |
| Outros países | Estratificado | TF-IDF palavras + logística SGD | 420 | 1,000 | 1,000 | 1,000 | 0,24 s | 0,009 / 0,010 ms |
| Outros países | Estabelecimento novo | TF-IDF palavras + logística SGD | 433 | 0,344 | 0,128 | 0,176 | 0,22 s | 0,008 / 0,009 ms |

Os tempos de inferência medem apenas a matriz linear após vetorização, em até 100 exemplos; não são latência total do serviço. Tamanho dos modelos selecionados, incluindo vocabulário estimado: 3.707 B, 16.787 B, 3.707 B e 1.990 B, respectivamente. Pico de memória do processo não foi medido.

A acurácia perfeita da divisão estratificada reflete repetição dos 105 estabelecimentos e rótulos gerados por estabelecimento. Não indica desempenho em extratos reais. No teste de estabelecimentos novos, a matriz de confusão do modelo Brasil (ordem 1, 2, 4, 5) é `[[49,0,0,110],[28,0,0,33],[45,0,0,41],[70,0,0,95]]`: o modelo não acertou nenhuma transação das classes 2 e 4 nesse teste. A validação de grupo (macro-F1 0,562) também foi otimista frente ao teste (0,177), por amostra pequena de nomes distintos.

## Regras, híbrido e confiança

Regras de palavras chave reconheceram 139/420 transações da coorte Brasil estratificada, com 125 acertos e 14 erros; no teste Brasil de novos estabelecimentos reconheceram 127/471, com 74 acertos, 53 erros e 344 não reconhecidas. `Amazon Fresh` é um erro recorrente: a regra de compras aciona a classe 5, enquanto a fonte o marca como Grocery, classe 1. `Apple Music` é outro nome confundido pelo classificador no protocolo de grupos.

O híbrido só ativa famílias de regras com precisão observada ≥0,95 e ao menos cinco acionamentos na validação, e usa o classificador nos demais casos. No teste Brasil com novos estabelecimentos, macro-F1 = 0,340; na coorte estrangeira com novos estabelecimentos, 0,307. Apesar da validação, a precisão das regras não se sustentou em nomes inéditos. No Brasil de grupos, limiar 0,90 dá cobertura 0,270 e erro entre aceitas 0,417. Essa taxa é alta demais para classificação automática confiável. Os valores de softmax são **não calibrados**; não devem ser interpretados como probabilidades corretas.

## Ablação e robustez

No teste Brasil de estabelecimentos novos, macro-F1 apenas descrição = 0,177; +valor = 0,176; +horário = 0,177; +dia da semana/mês = 0,177; todos = 0,176. Não houve melhoria mensurável. Na divisão estratificada, todas as ablações chegaram a 1,000 pela repetição de estabelecimentos. Os valores vêm de diferentes moedas sem conversão, o que limita a interpretação da ablação de valor.

No teste Brasil estratificado, truncar nomes reduziu macro-F1 a 0,561; abreviar a 0,181; trocar o último caractere a 0,699; substituir por `purchase` a 0,125. O teste de campos de valor/hora ausentes consta no JSON. O dataset não oferece rótulo específico para transferências, débito ou crédito como tipos de despesa; `card_type` existe, mas não resolve a categoria. Transações ambíguas exigem confirmação do usuário.

## Modelos locais e limites do ambiente

Nenhum modelo neural foi carregado ou executado. Os dois classificadores possuem pesos íntegros, mas faltam configuração e tokenizer locais; o MiniLM de embeddings está incompleto. Também faltam PyTorch, Transformers e Sentence Transformers. O ambiente virtual foi criado com pacotes do sistema. A tentativa de instalar apenas `scikit-learn` falhou por DNS/rede indisponível. Por isso, os experimentos de TF-IDF, logística, margem linear e Complement Naive Bayes usam implementações NumPy próprias, não classes do scikit-learn. A logística é otimizada por SGD e a margem linear por perda hinge; as medições não devem ser apresentadas como resultados das implementações scikit-learn. Fine-tuning e embeddings semânticos não foram viáveis offline. Nenhum resultado publicado por terceiros foi misturado à tabela de medições locais.

## Recomendação

Usar o protótipo apenas com **confirmação manual** para novos estabelecimentos e coletar exemplos reais consentidos de todas as cinco classes, sobretudo Moradia e contas. Construir um conjunto de teste brasileiro mantido por estabelecimento e tempo, revisar rótulos ambíguos e calibrar confiança antes de liberar automação. Quando configuração e tokenizer legítimos estiverem disponíveis localmente, executar os pesos originais em um conjunto compatível e comparar com esse baseline. Não há base para recomendar um modelo neural específico agora.
