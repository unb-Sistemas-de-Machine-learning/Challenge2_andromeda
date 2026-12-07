"""Contract checks for the synthetic CSV used by the Airflow training DAG."""

import csv
import io
import os
import unittest
from pathlib import Path

from finapp_common.ml.datasets import CATEGORY_MAP, build_training_artifacts


SOURCE = Path(os.environ.get(
    "FINAPP_TRAINING_CSV",
    Path(__file__).resolve().parents[1] / "data/synthetic/transacoes_bancarias_15000.csv",
))


class TrainingDatasetTests(unittest.TestCase):
    def test_source_labels_are_preserved(self):
        self.assertEqual(CATEGORY_MAP["CASA_SERVIÇOS"], "CASA_SERVIÇOS")
        self.assertEqual(CATEGORY_MAP["LAZER"], "LAZER")

    def test_current_csv_produces_evaluable_splits(self):
        artifacts, manifest = build_training_artifacts(
            SOURCE.read_bytes(), "raw/synthetic/test.csv", set(CATEGORY_MAP.values())
        )

        self.assertEqual(manifest["total_source_rows"], 15000)
        self.assertEqual(manifest["labeled_rows"], 15000)
        self.assertEqual(manifest["excluded_rows"], 0)
        self.assertEqual(set(manifest["unique_recipients_by_category"]), set(CATEGORY_MAP.values()))
        self.assertTrue(all(count >= 5 for count in manifest["unique_recipients_by_category"].values()))

        groups = {}
        for split in ("train", "validation", "test"):
            rows = list(csv.DictReader(io.StringIO(artifacts[f"{split}.csv"].decode("utf-8"))))
            self.assertEqual(len(rows), sum(manifest["category_counts"][split].values()))
            self.assertEqual({row["category"] for row in rows}, set(CATEGORY_MAP.values()))
            for row in rows:
                group = row["description_norm"].casefold()
                self.assertEqual(groups.setdefault(group, split), split)
        self.assertEqual(sum(sum(counts.values()) for counts in manifest["category_counts"].values()), 15000)

    def test_unmapped_category_is_rejected(self):
        content = (
            "destinatario,valor_brl,data_hora,categoria\n"
            "Exemplo,10.00,2026-01-01T12:00:00,CATEGORIA_DESCONHECIDA\n"
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "Categoria sem mapeamento ativo"):
            build_training_artifacts(content, "test.csv", set(CATEGORY_MAP.values()))

    def test_splits_are_reproducible_for_a_fixed_seed(self):
        source = SOURCE.read_bytes()
        first, first_manifest = build_training_artifacts(
            source, "raw/synthetic/test.csv", set(CATEGORY_MAP.values()), seed=42
        )
        second, second_manifest = build_training_artifacts(
            source, "raw/synthetic/test.csv", set(CATEGORY_MAP.values()), seed=42
        )
        for split in ("train.csv", "validation.csv", "test.csv"):
            self.assertEqual(first[split], second[split])
        self.assertEqual(first_manifest["output_sha256"], second_manifest["output_sha256"])


if __name__ == "__main__":
    unittest.main()
