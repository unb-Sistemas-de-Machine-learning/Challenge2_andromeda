# Resultado da Etapa 3

Os artefatos v1 e `char_group` da Etapa 2 foram carregados **sem retreinamento** e avaliados apenas como sonda de concordância no léxico fraco Budgi. O protocolo foi escrito antes desta comparação em `stage3_evaluation_protocol.md`. Não há candidato selecionado na validação da Etapa 3 nem teste independente brasileiro. O modelo padrão e a interface `BankExpenseClassifier.predict()` permanecem intactos.

| Artefato congelado | Itens fracos 1/2/3/5 | Macro-F1 de concordância | Recall fraco 1 / 2 / 3 / 5 | Aceitas pelo limiar anterior | Erro fraco entre aceitas |
|---|---:|---:|---|---:|---:|
| v1 | 207 | 0,233 | 0,987 / 0,023 / 0,022 / 0,179 | 29 | 0,241 |
| char_group Etapa 2 | 207 | 0,262 | 0,962 / 0 / 0 / 0,410 | 0 | n.d. |

Esses números medem concordância com **temas atribuídos a palavras-chave**, não acerto em despesas reais. O F1 por termo/família é o mesmo por construção: cada `family_id` elegível é um termo distinto, sem família comercial verificada. A matriz de confusão, precisão/F1 por classe, tamanho de artefato, latência e distribuições de abstenção estão em `stage3_results.json`; o CSV é um resumo. Diferenças numéricas não justificam selecionar `char_group`: ele deixa Transporte e Moradia sem recall nesta sonda, e o léxico não é uma validação independente.

O limiar v1 veio da validação antiga; **nenhum limiar foi ajustado** nesta etapa. O erro observado entre as 29 aceitações fracas supera 10%, mas o léxico não estima risco bancário. O candidato da Etapa 2 mantém limiar nulo e abstém todas as entradas. Cobertura zero não é sucesso. A inferência vigente exige revisão humana e devolve `confianca: null`; scores internos não foram calibrados como probabilidades. **Saúde (4) segue não suportada**: 25 termos fracos elegíveis não substituem exemplos rotulados de transações para treino e teste.

Decisão: nenhum novo modelo salvo ou promovido; não há evidência para classificação automática. Bloqueio concreto: base brasileira de transações observadas, rotuladas e autorizadas com diversidade de estabelecimentos nas cinco categorias. Até sua obtenção, as métricas por estabelecimento não visto, intervalos estatísticos e teste entre fontes são indisponíveis.

Reproduzir na raiz do repositório:

```powershell
.venv\Scripts\python.exe scripts\prepare_stage3_data.py
.venv\Scripts\python.exe scripts\evaluate_stage3.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

As etapas anteriores são reproduzíveis pelos comandos em `model_report.md` e `model_improvement_report.md`; seus resultados de teste já foram consultados, logo não devem ser rebatizados como teste novo.
