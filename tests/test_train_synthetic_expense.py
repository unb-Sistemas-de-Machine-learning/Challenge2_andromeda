"""Integrity, leakage, metrics and persistence tests using isolated data."""

from collections import Counter
import csv
from pathlib import Path
import tempfile
import unittest

from scripts.train_synthetic_expense import (
    classification_metrics, clean_text, file_hash, fit_candidate, load_data, model_hashes,
    predict_candidate, save_model, split_data,
)
from src.inference.experimental_synthetic import ExperimentalSyntheticClassifier


CATEGORIES = ("alimentação", "gastos_fixos", "lazer", "saúde", "transporte")


class ExperimentalSyntheticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.csv"
        self.dataset = self.root / "data.csv"
        self.names = [(f"Empresa {i:02d} {j:02d}", category)
                      for i, category in enumerate(CATEGORIES) for j in range(1, 11)]
        with self.source.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(["empresa", "categoria"])
            writer.writerows(self.names)
        with self.dataset.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["destinatario", "valor_brl", "data_hora", "categoria"])
            for name, category in self.names:
                for day in range(1, 11):
                    writer.writerow([name, f"{day + 2}.50", f"2026-01-{day:02d}T10:00:00", category])
        self.rows, self.provenance = load_data(self.dataset, self.source, 500)

    def test_data_validation_and_original_mapping(self):
        self.assertEqual(len(self.rows), 500)
        self.assertEqual(self.provenance["companies"], 50)
        self.assertEqual(Counter(row["categoria"] for row in self.rows),
                         Counter({category: 100 for category in CATEGORIES}))
        self.assertEqual(self.provenance["dataset_sha256"], file_hash(self.dataset))
        self.assertTrue(all(category not in row["text"] for row in self.rows for category in CATEGORIES))

    def test_literal_category_word_is_removed_from_model_text(self):
        self.assertEqual(clean_text("Bradesco Saúde", list(CATEGORIES)), "Bradesco")
        self.assertEqual(clean_text("Lazer Saúde Transporte", list(CATEGORIES)), "")

    def test_rejects_changed_label_and_missing_field(self):
        content = self.dataset.read_text(encoding="utf-8")
        self.dataset.write_text(content.replace("alimentação", "saúde", 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "não corresponde"):
            load_data(self.dataset, self.source, 500)
        self.dataset.write_text(content.replace("3.50", "", 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ausente"):
            load_data(self.dataset, self.source, 500)

    def test_splits_are_deterministic_and_group_holdout_is_disjoint(self):
        for grouped in (False, True):
            a = split_data(self.rows, 42, grouped)
            b = split_data(self.rows, 42, grouped)
            self.assertEqual([[id(row) for row in a[key]] for key in a],
                             [[id(row) for row in b[key]] for key in b])
            self.assertEqual({key: len(value) for key, value in a.items()},
                             {"train": 350, "validation": 50, "test": 100})
            self.assertEqual(len({id(row) for part in a.values() for row in part}), 500)
            if grouped:
                groups = [{row["destinatario"] for row in a[key]} for key in a]
                self.assertTrue(all(groups[i].isdisjoint(groups[j])
                                    for i in range(3) for j in range(i + 1, 3)))

    def test_preprocessing_fits_train_only_and_excludes_target(self):
        parts = split_data(self.rows, 42, True)
        model, vec = fit_candidate(parts["train"], "char", .1, list(CATEGORIES))
        self.assertTrue(vec.vocab)
        self.assertFalse(any(category in token for token in vec.vocab for category in CATEGORIES))
        self.assertFalse(any(token.startswith(("a:", "h:", "d:", "m:")) for token in vec.vocab))
        heldout = next(row for row in parts["test"] if row["destinatario"] not in
                       {r["destinatario"] for r in parts["train"]})
        self.assertEqual(vec.fields, "description")
        self.assertEqual(len(predict_candidate(model, vec, [heldout])[0]), 1)

    def test_metrics_match_hand_calculation(self):
        scores = classification_metrics(["a", "a", "b", "b"], ["a", "b", "b", "b"], ["a", "b"])
        self.assertEqual(scores["n"], 4)
        self.assertEqual(scores["confusion_matrix"], [[1, 1], [0, 2]])
        self.assertAlmostEqual(scores["accuracy"], .75)
        self.assertAlmostEqual(scores["macro_precision"], (1 + 2/3) / 2)
        self.assertAlmostEqual(scores["macro_recall"], (.5 + 1) / 2)
        self.assertAlmostEqual(scores["macro_f1"], (2/3 + .8) / 2)
        self.assertEqual(scores["true_distribution"], {"a": 2, "b": 2})

    def test_model_round_trip_and_primary_artifact_unchanged(self):
        primary = self.root / "primary"
        primary.mkdir()
        (primary / "weights.npz").write_bytes(b"original weights")
        before = model_hashes(primary)
        parts = split_data(self.rows, 42, True)
        model, vec = fit_candidate(parts["train"], "word", .1, list(CATEGORIES))
        model_dir = self.root / "experimental"
        save_model(model_dir, (model, vec), list(CATEGORIES),
                   {"features": ["destinatario"], "seed": 42})
        loaded = ExperimentalSyntheticClassifier(model_dir)
        for row in parts["test"][:5]:
            predicted, _ = predict_candidate(model, vec, [row])
            self.assertEqual(loaded.predict(row["destinatario"])["categoria"], predicted[0])
        cleaned = clean_text("Bradesco Saúde", list(CATEGORIES))
        expected, _ = predict_candidate(model, vec, [{"text": cleaned}])
        self.assertEqual(loaded.predict("Bradesco Saúde")["categoria"], expected[0])
        second, second_vec = fit_candidate(parts["train"], "word", .1, list(CATEGORIES))
        self.assertEqual(vec.vocab, second_vec.vocab)
        self.assertTrue((model.w == second.w).all())
        self.assertTrue((model.b == second.b).all())
        second_dir = self.root / "experimental_again"
        save_model(second_dir, (second, second_vec), list(CATEGORIES),
                   {"features": ["destinatario"], "seed": 42})
        self.assertEqual(file_hash(model_dir / "weights.npz"), file_hash(second_dir / "weights.npz"))
        self.assertEqual(model_hashes(primary), before)


if __name__ == "__main__":
    unittest.main()
