# Treino anterior acrescido de CNPJ limpo

O candidato usa a mesma receita `KnownNameHybrid` + SVM combinado (`min_df=1`, C=1) do experimento anterior. Os 595 destinatários sintéticos de treino e validação da versão `v3-7e3c17df7421` foram preservados; nenhum registro do teste sintético entrou no ajuste. Foram acrescentados 210 nomes CNPJ, 30 por classe, após exclusão de 2 famílias presentes no desenvolvimento sintético ou no extrato real. Outros 346 foram omitidos pelo limite equilibrado. A entrada do modelo continua apenas `description_norm`.

| Métrica no extrato real | Treino anterior reproduzido | Treino anterior + CNPJ |
| --- | ---: | ---: |
| Acurácia por lançamento (232) | 0.341 | 0.444 |
| Macro-F1 das seis classes presentes | 0.306 | 0.343 |
| Acurácia por destinatário (67) | 0.313 | 0.463 |
| Macro-F1 por destinatário, classes presentes | 0.342 | 0.455 |

O modelo combinado manteve os 79 acertos do anterior e acertou outros 24 lançamentos. O extrato já foi inspecionado em experimentos anteriores: esta comparação é exploratória e não serve para selecionar mais hiperparâmetros. Não há lançamentos rotulados como `EDUCACAO`; `TRANSPORTE` continuou com F1 zero nesta amostra. Os rótulos do extrato vêm de revisão por regras locais, sem comprovantes de compra.

O modelo está em `models/recipient_synthetic_plus_cnpj/model.joblib`. As previsões e a avaliação ficam em `dadossensiveis/`. Nenhum modelo foi promovido à aplicação.

## Reprodução

```powershell
$env:PYTHONPATH = 'shared;.'
.venv/Scripts/python.exe scripts/clean_cnpj_business.py
.venv/Scripts/python.exe scripts/train_augmented_recipient.py
.venv/Scripts/python.exe scripts/predict_augmented_recipient.py 'Pizzaria Central'
```

A preparação dos dados CNPJ remotos está em `scripts/train_cnpj_classifier.py`; o dataset publicado para esta etapa tem apenas `destinatario,categoria`.
