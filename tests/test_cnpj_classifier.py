import pandas as pd
from pathlib import Path
import joblib
import pytest

from scripts.train_cnpj_classifier import CATEGORIES, category_for, prepare, split_grouped
from finapp_common.ml.inference import suggest_category


def test_category_mapping_and_secondary_priority():
    mapping = {"5611201": "ALIMENTACAO", "8610101": "SAUDE"}
    assert len(CATEGORIES) == 7
    assert category_for("8610101", "5611201", mapping) == "SAUDE"
    assert category_for("9999999", "5611201", mapping) == "ALIMENTACAO"
    assert category_for("9999999", "", mapping) == "OUTRAS_DESPESAS"


def test_invalid_names_and_group_isolation():
    raw = pd.DataFrame([
        {"nome_fantasia": "Loja Á", "razao_social": "Empresa A", "cnpj_basico": "00000001", "cnpj_ordem": "0001", "cnpj_dv": "01", "identificador_matriz_filial": "1", "situacao_cadastral": "02", "cnae_fiscal_principal": "5611201", "cnae_fiscal_secundaria": ""},
        {"nome_fantasia": "Loja A", "razao_social": "Empresa A", "cnpj_basico": "00000001", "cnpj_ordem": "0001", "cnpj_dv": "01", "identificador_matriz_filial": "1", "situacao_cadastral": "02", "cnae_fiscal_principal": "5611201", "cnae_fiscal_secundaria": ""},
        {"nome_fantasia": "!!!", "razao_social": "...", "cnpj_basico": "00000002", "cnpj_ordem": "0001", "cnpj_dv": "02", "identificador_matriz_filial": "1", "situacao_cadastral": "02", "cnae_fiscal_principal": "8610101", "cnae_fiscal_secundaria": ""},
    ])
    data, audit = prepare(raw, {"5611201": "ALIMENTACAO", "8610101": "SAUDE"})
    assert audit["nomes_invalidos"] == 1
    assert audit["duplicados"] == 1
    assert len(data) == 1
    assert data.iloc[0].categoria_id == 1
    assert len(split_grouped(data).grupo_split.unique()) == 1


def test_trained_model_loads_and_preserves_inference_contract():
    root = Path(__file__).resolve().parents[1]
    model_path = root / "models/cnpj_business_classifier/model.joblib"
    dataset_path = root / "data/processed/cnpj_business_2026_11/dataset.parquet"
    if not model_path.exists() or not dataset_path.exists():
        pytest.skip("Artefatos CNPJ ainda não gerados")
    model = joblib.load(model_path)
    data = pd.read_parquet(dataset_path)
    predictions = set(model.predict(pd.DataFrame({"description_norm": data.destinatario})))
    assert predictions == set(CATEGORIES)
    result = suggest_category("Pizzaria Central", model, "cnpj-business-2026-11")
    assert set(result) == {"categoria", "versao_modelo", "requer_revisao"}
    assert result["categoria"] in CATEGORIES
    assert result["requer_revisao"] is True
