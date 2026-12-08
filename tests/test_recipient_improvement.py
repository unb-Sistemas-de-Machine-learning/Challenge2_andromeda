import unittest

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from finapp_common.ml.families import build_family_manifest, family_key
from finapp_common.ml.modeling import KnownNameHybrid, build_model


class RecipientImprovementTests(unittest.TestCase):
    def test_family_rules_do_not_merge_generic_names(self):
        self.assertEqual(family_key("Enel Ceará"), family_key("Enel São Paulo"))
        self.assertEqual(family_key("Apple Music"), family_key("Apple Store Brasil"))
        self.assertNotEqual(family_key("Hospital Santa Paula"), family_key("Hospital Santa Lúcia"))
        self.assertNotEqual(family_key("SENAI São Paulo"), family_key("Senac São Paulo"))

    def test_manifest_is_stable_and_label_independent(self):
        names = ["Enel Ceará", "Enel São Paulo", "KFC"]
        first = build_family_manifest(names, "v3-test", "sha")
        second = build_family_manifest(list(reversed(names)), "v3-test", "sha")
        self.assertEqual(first, second)
        self.assertEqual(first["recipient_count"], 3)
        self.assertEqual(first["family_count"], 2)

    def test_grouped_folds_never_split_a_brand(self):
        names = [f"Enel {n}" for n in range(3)] + [f"Mercado {n}" for n in range(9)] + [f"Cinema {n}" for n in range(9)]
        groups = [family_key(name) for name in names]
        labels = ["CASA_SERVIÇOS"] * 3 + ["ALIMENTACAO"] * 9 + ["LAZER"] * 9
        splitter = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42)
        for train, valid in splitter.split(names, labels, groups):
            self.assertFalse({groups[i] for i in train} & {groups[i] for i in valid})

    def test_hybrid_uses_lookup_then_recipient_only_fallback(self):
        X = pd.DataFrame({"description_norm": ["Enel Ceará", "KFC", "Cinema Estação"]})
        y = ["CASA_SERVIÇOS", "ALIMENTACAO", "LAZER"]
        model = KnownNameHybrid(build_model({"algorithm": "majority", "representation": "none"})).fit(X, y)
        self.assertEqual(model.predict(pd.DataFrame({"description_norm": [" ENEL   CEARA "]}))[0], "CASA_SERVIÇOS")
        self.assertEqual(len(model.predict(pd.DataFrame({"description_norm": ["Nome novo"], "amount": [999]}))), 1)


if __name__ == "__main__":
    unittest.main()
