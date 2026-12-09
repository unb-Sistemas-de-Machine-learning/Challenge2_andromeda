import unittest
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from finapp_common.ml.modeling import (
    TransactionTextFeatures,
    build_model,
    candidate_specs,
    collapse_by_group,
    normalize_group_key,
)
from finapp_common.ml.inference import suggest_category


class TransactionTextFeaturesTests(unittest.TestCase):
    def setUp(self):
        descriptions = [
            "Hospital Santa Clara", "Hospital São Lucas",
            "Universidade do Norte", "Faculdade Central",
            "Mercado Bom Preço", "Supermercado Ideal",
            "Cinemark Shopping", "Cinema Estação",
        ]
        amounts = [100.0, 110.0, 300.0, 320.0, 40.0, 45.0, 70.0, 80.0]
        categories = ["SAUDE", "SAUDE", "EDUCACAO", "EDUCACAO", "ALIMENTACAO", "ALIMENTACAO", "LAZER", "LAZER"]
        rows = []
        for description, amount, category in zip(descriptions, amounts, categories):
            rows.extend([
                {"description_norm": description, "amount": amount, "category": category},
                {"description_norm": description, "amount": amount + 1, "category": category},
            ])
        self.frame = pd.DataFrame(rows)

    def test_combined_transformer_and_pipeline(self):
        X = self.frame[["description_norm"]]
        y = self.frame["category"]
        pipeline = build_model(candidate_specs()[3])
        pipeline.fit(X, y)
        predictions = pipeline.predict(X)
        probabilities = pipeline.predict_proba(X)
        self.assertEqual(len(predictions), len(X))
        self.assertEqual(probabilities.shape, (len(X), len(set(y))))
        self.assertTrue(np.isfinite(probabilities).all())

    def test_other_columns_cannot_affect_prediction(self):
        X = self.frame[["description_norm"]]
        model = build_model(candidate_specs()[3]).fit(X, self.frame["category"])
        extras = X.assign(amount=-9999, date="2099-01-01", category="WRONG")
        self.assertEqual(model.predict(X).tolist(), model.predict(extras).tolist())

    def test_majority_baseline_and_recipient_inference(self):
        X = self.frame[["description_norm"]]
        model = build_model(candidate_specs()[0]).fit(X, self.frame["category"])
        result = suggest_category("Mercado Bom Preço", model, "v1")
        self.assertIn(result["categoria"], set(self.frame["category"]))
        self.assertEqual(result["versao_modelo"], "v1")
        self.assertTrue(result["requer_revisao"])
        self.assertIsNone(suggest_category("  ", model, "v1")["categoria"])
        with self.assertRaises(TypeError):
            suggest_category(None, model, "v1")

    def test_model_round_trip_preserves_predictions(self):
        X = self.frame[["description_norm"]]
        model = build_model(candidate_specs()[3]).fit(X, self.frame["category"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.joblib"
            joblib.dump(model, path)
            loaded = joblib.load(path)
            self.assertEqual(model.predict(X).tolist(), loaded.predict(X).tolist())

    def test_empty_description_is_rejected(self):
        X = self.frame[["description_norm"]].copy()
        X.loc[X.index[0], "description_norm"] = "  "
        with self.assertRaises(ValueError):
            TransactionTextFeatures().fit(X)

    def test_missing_contract_column_is_rejected(self):
        X = self.frame[["amount"]]
        with self.assertRaises(ValueError):
            TransactionTextFeatures().fit(X)

    def test_group_key_is_case_and_whitespace_insensitive(self):
        self.assertEqual(
            normalize_group_key("  Hospital   SÃO LUCAS "),
            normalize_group_key("hospital são lucas"),
        )

    def test_group_collapse_checks_label_consistency(self):
        frame = self.frame.iloc[:2].copy()
        frame.loc[frame.index[1], "category"] = "TRANSPORTE"
        with self.assertRaises(ValueError):
            collapse_by_group(frame, ["SAUDE", "SAUDE"])


if __name__ == "__main__":
    unittest.main()


def test_suggest_category_normalizes_legacy_category_label():
    class LegacyModel:
        def predict(self, frame):
            assert frame["description_norm"].tolist() == ["Enel Ceará"]
            return ["CASA_SERVIÇOS"]

    result = suggest_category("Enel Ceará", LegacyModel(), "legacy-1")

    assert result["categoria"] == "CASA_SERVICOS"
    assert result["versao_modelo"] == "legacy-1"
    assert result["requer_revisao"] is True
