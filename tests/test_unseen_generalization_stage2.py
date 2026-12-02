"""Stage-2 grouped protocol and explicit feature contracts on isolated data."""

import csv
from pathlib import Path
import tempfile
import unittest

import numpy as np

from scripts.improve_unseen_generalization import (
    CONFIGS, FEATURE_SETS, TextVectorizer, altered_rows, amount_scaler,
    bootstrap_group_delta, fit_model, load_dataset, normalize_name, predict,
    save_pipeline,
)
from scripts.train_synthetic_expense import classification_metrics, model_hashes, split_data
from src.inference.unseen_generalization_stage2 import Stage2Classifier


CLASSES = ["alimentação", "gastos_fixos", "lazer", "saúde", "transporte"]


class UnseenStage2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.csv"
        self.dataset = self.root / "data.csv"
        self.names = [(f"Marca {i:02d} {j:02d}", label)
                      for i, label in enumerate(CLASSES) for j in range(10)]
        with self.source.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(("empresa", "categoria"))
            writer.writerows(self.names)
        with self.dataset.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("destinatario", "valor_brl", "data_hora", "categoria"))
            for name, label in self.names:
                for day in range(1, 11):
                    writer.writerow((name, f"{day+10}.50", f"2026-01-{day:02d}T09:00:00", label))
        self.rows, self.info = load_dataset(self.dataset, self.source, 500)

    def test_dates_are_excluded_from_model_records_and_splits(self):
        self.assertEqual(set(self.rows[0]), {"destinatario", "valor_brl", "categoria"})
        first = split_data(self.rows, 101, True)
        text = self.dataset.read_text(encoding="utf-8").replace("2026-01-", "2031-12-")
        text = text.replace("2031-12-01T09:00:00", "")
        self.dataset.write_text(text, encoding="utf-8")
        changed, _ = load_dataset(self.dataset, self.source, 500)
        self.assertEqual(self.rows, changed)
        second = split_data(changed, 101, True)
        self.assertEqual([[r["destinatario"] for r in first[key]] for key in first],
                         [[r["destinatario"] for r in second[key]] for key in second])

    def test_group_holdout_and_seed_reproducibility(self):
        a = split_data(self.rows, 101, True)
        b = split_data(self.rows, 101, True)
        self.assertEqual([[id(r) for r in a[key]] for key in a],
                         [[id(r) for r in b[key]] for key in b])
        groups = [{r["destinatario"] for r in a[key]} for key in a]
        self.assertTrue(all(groups[i].isdisjoint(groups[j]) for i in range(3) for j in range(i+1, 3)))
        self.assertEqual({key: len(value) for key, value in a.items()},
                         {"train": 350, "validation": 50, "test": 100})

    def test_text_normalization_and_robust_variants_keep_labels(self):
        self.assertEqual(normalize_name("Bradesco Saúde LTDA", CLASSES, "commercial"), "bradesco")
        self.assertEqual(normalize_name("Ágil & Cia.", CLASSES, "commercial"), "agil cia")
        for style in ("uppercase", "accents_punctuation", "abbreviated", "statement_wrapper",
                      "spacing", "controlled_noise"):
            altered = altered_rows(self.rows[:3], style)
            self.assertEqual([r["categoria"] for r in altered], [r["categoria"] for r in self.rows[:3]])
            self.assertEqual([r["valor_brl"] for r in altered], [r["valor_brl"] for r in self.rows[:3]])

    def test_explicit_allowed_features_and_paired_only_amount_difference(self):
        self.assertEqual(FEATURE_SETS, {"A": ("destinatario",),
                                        "B": ("destinatario", "valor_brl")})
        parts = split_data(self.rows, 101, True)
        config = CONFIGS[2]
        vec = TextVectorizer(config, CLASSES).fit(parts["train"])
        a = fit_model(parts["train"], CLASSES, config, "A", vec)
        b = fit_model(parts["train"], CLASSES, config, "B", vec)
        self.assertIs(a[1], b[1])
        self.assertIsNone(a[2])
        self.assertEqual(b[2]["fit_rows"], len(parts["train"]))
        self.assertEqual(b[0].w.shape[1], a[0].w.shape[1] + 1)
        item = parts["test"][0]
        changed_amount = [{**item, "valor_brl": item["valor_brl"] * 10}]
        self.assertEqual(predict(*a[:3], [item])[0], predict(*a[:3], changed_amount)[0])
        with self.assertRaisesRegex(ValueError, "não permitido"):
            vec.transform([{**item, "data_hora": "2026-01-01T09:00:00"}])

    def test_metrics_and_group_bootstrap(self):
        score = classification_metrics(["a", "a", "b"], ["a", "b", "b"], ["a", "b"])
        self.assertEqual(score["confusion_matrix"], [[1, 1], [0, 1]])
        self.assertAlmostEqual(score["accuracy"], 2/3)
        example = self.rows[:10]
        labels = [r["categoria"] for r in example]
        interval = bootstrap_group_delta(example, labels, labels, CLASSES, 1, 20)
        self.assertEqual((interval["low_2_5_percent"], interval["high_97_5_percent"]), (0, 0))

    def test_save_reload_both_models_and_preserve_primary(self):
        primary = self.root / "primary"
        primary.mkdir()
        (primary / "weights.npz").write_bytes(b"original")
        before = model_hashes(primary)
        parts = split_data(self.rows, 101, True)
        config = CONFIGS[2]
        vec = TextVectorizer(config, CLASSES).fit(parts["train"])
        for variant in ("A", "B"):
            fitted = fit_model(parts["train"], CLASSES, config, variant, vec)
            path = self.root / variant
            save_pipeline(path, fitted, CLASSES, config, variant, 101, self.info["sha256"])
            loaded = Stage2Classifier(path)
            item = parts["test"][0]
            expected = predict(*fitted[:3], [item])[0][0]
            actual = loaded.predict(item["destinatario"],
                                    item["valor_brl"] if variant == "B" else None)["categoria"]
            self.assertEqual(actual, expected)
            self.assertEqual(loaded.metadata["features"], list(FEATURE_SETS[variant]))
        self.assertEqual(model_hashes(primary), before)


if __name__ == "__main__":
    unittest.main()
