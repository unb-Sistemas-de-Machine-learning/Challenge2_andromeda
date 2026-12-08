# Candidato CNPJ 2026-11

O candidato usa a [competência 2026-11 do CNPJ Aberto](https://huggingface.co/datasets/cnpjaberto/cnpj-dados-receita-brasil-2026-11). Os caminhos Parquet foram verificados pela API de arquivos do dataset. O script lê remotamente somente `estabelecimentos0.parquet` e as colunas necessárias, seleciona até 400 estabelecimentos ativos por classe e busca a razão social nas dez partições de `empresas`. A tabela `cnaes` oficial foi usada para gerar o mapeamento versionado em `config/cnpj_cnaes_2026_11.json`.

O cadastro informa a atividade econômica, não a categoria anotada de cada compra. A atividade principal prevalece; uma atividade secundária mapeada só é usada quando a principal fica no residual. A amostra é de uma partição da competência e não representa a distribuição nacional completa. A classe residual é limitada a 400 exemplos antes da preparação.

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.uv-cache'
uv pip install --python .venv/Scripts/python.exe duckdb pyarrow pandas scikit-learn joblib pytest
$env:PYTHONPATH = 'shared;.'
.venv/Scripts/python.exe scripts/build_cnpj_rules.py
.venv/Scripts/python.exe scripts/train_cnpj_classifier.py --per-class 400
.venv/Scripts/python.exe scripts/write_cnpj_report.py
.venv/Scripts/python.exe scripts/predict_cnpj_classifier.py 'Pizzaria Central'
.venv/Scripts/python.exe -m pytest tests/test_cnpj_classifier.py -q
```

O script grava CSV, Parquet e auditoria em `data/processed/cnpj_business_2026_11/` e o modelo em `models/cnpj_business_classifier/`. Ele recusa sobrescrever esses diretórios. O contrato de produção e os modelos existentes não são alterados.

O campo de entrada do modelo é apenas `description_norm`, derivado do nome do destinatário. CNPJ, CNAE, data, valor e situação cadastral são excluídos do treino. A seleção entre dois modelos usa macro-F1 na validação. O teste é avaliado uma vez após a seleção. Os nomes iguais e CNPJs básicos relacionados são mantidos na mesma partição por componentes conectados.
