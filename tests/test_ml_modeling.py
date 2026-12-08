import unittest

import numpy as np
import pandas as pd

from finapp_common.ml.modeling import (
    TransactionTextFeatures,
    build_model,
    candidate_specs,
    collapse_by_group,
    normalize_group_key,
)


class TransactionTextFeaturesTests(unittest.TestCase):
    def setUp(self):
        descriptions = [
            "Hospital Santa Clara", "Hospital São Lucas",
            "Universidade do Norte", "Faculdade Central",
            "Mercado Bom Preço", "Supermercado Ideal",
            "Cinemark Shopping", "Cinema Estação",
        ]
        amounts = [100.0, 110.0, 300.0, 320.0, 40.0, 45.0, 70.0, 80.0]
        categories = ["SAUDE", "SAUDE", "EDUCACAO", "EDUCACAO", "ALIMENTACAO", "ALIMENTACAO", "LAZER_CULTURA", "LAZER_CULTURA"]
        rows = []
        for description, amount, category in zip(descriptions, amounts, categories):
            rows.extend([
                {"description_norm": description, "amount": amount, "category": category},
                {"description_norm": description, "amount": amount + 1, "category": category},
            ])
        self.frame = pd.DataFrame(rows)

    def test_combined_transformer_and_pipeline(self):
        X = self.frame[["description_norm", "amount"]]
        y = self.frame["category"]
        pipeline = build_model(candidate_specs()[3])
        pipeline.fit(X, y)
        predictions = pipeline.predict(X)
        probabilities = pipeline.predict_proba(X)
        self.assertEqual(len(predictions), len(X))
        self.assertEqual(probabilities.shape, (len(X), len(set(y))))
        self.assertTrue(np.isfinite(probabilities).all())

    def test_amount_feature_supports_signed_values(self):
        X = self.frame[["description_norm", "amount"]].copy()
        X.loc[X.index[0], "amount"] = -25.5
        transformer = TransactionTextFeatures(representation="char24", use_amount=True)
        matrix = transformer.fit_transform(X)
        self.assertEqual(matrix.shape[0], len(X))
        self.assertTrue(np.isfinite(matrix.data).all())

    def test_empty_description_is_rejected(self):
        X = self.frame[["description_norm", "amount"]].copy()
        X.loc[X.index[0], "description_norm"] = "  "
        with self.assertRaises(ValueError):
            TransactionTextFeatures().fit(X)

    def test_missing_contract_column_is_rejected(self):
        X = self.frame[["description_norm"]]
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
