"""Isolated checks for the synthetic transaction generator."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import tempfile
import unittest
from datetime import date
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "generate_synthetic_transactions.py"
SPEC = importlib.util.spec_from_file_location("synthetic_generator", MODULE_PATH)
generator = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(generator)


class SyntheticGeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.source = self.directory / "source.csv"
        self.entities = [
            (f"Entidade {category} {index}", category)
            for category in generator.DEFAULT_RANGES
            for index in range(2)
        ]
        self.write_source(self.entities)

    def write_source(self, entities: list[tuple[str, str]]) -> None:
        with self.source.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(("id", "categoria", "empresa_ou_entidade", "valor_brl"))
            for index, (name, category) in enumerate(entities, 1):
                writer.writerow((index, category, name, "999,99"))

    def test_source_count_and_duplicate_guard(self) -> None:
        with self.assertRaisesRegex(ValueError, "Faltam 686"):
            generator.read_source(self.source)
        self.write_source(self.entities + [(self.entities[0][0].upper(), self.entities[0][1])])
        with self.assertRaisesRegex(ValueError, "duplicada"):
            generator.read_source(self.source, expected_entities=15)

    def test_reproducible_output_and_mapping(self) -> None:
        args = argparse.Namespace(
            source=self.source,
            output=self.directory / "transactions.csv",
            report=self.directory / "quality.json",
            ranges=None,
            count=35,
            start_date=date(2026, 1, 1),
            months=12,
            seed=42,
        )
        first = generator.run(args, expected_entities=14)
        first_bytes = args.output.read_bytes()
        second = generator.run(args, expected_entities=14)
        self.assertEqual(first_bytes, args.output.read_bytes())
        self.assertEqual(first["output_sha256"], second["output_sha256"])
        self.assertEqual(first["categories"], {category: 5 for category in generator.DEFAULT_RANGES})
        self.assertEqual(first["entities"], 14)
        self.assertEqual(first["transactions_per_entity"], {"min": 2, "median": 2.5, "max": 3})
        with args.output.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(reader.fieldnames, list(generator.FIELDS))
            rows = list(reader)
        self.assertEqual(len(rows), 35)
        self.assertEqual({row["destinatario"] for row in rows}, {name for name, _ in self.entities})
        self.assertTrue(all(row["valor_brl"] != "999.99" for row in rows))

    def test_invalid_output_is_rejected(self) -> None:
        rows = generator.generate_rows(
            self.entities, 35, date(2026, 1, 1), 12, 42, generator.DEFAULT_RANGES
        )
        rows[0]["categoria"] = "categoria_inventada"
        with self.assertRaisesRegex(ValueError, "categoria inválida"):
            generator.validate_rows(rows, self.entities, 35, date(2026, 1, 1), 12)

    def test_full_scale_balance_with_isolated_names(self) -> None:
        categories = list(generator.DEFAULT_RANGES)
        entities = [
            (f"Entidade de teste {category} {index}", category)
            for category in categories
            for index in range(100)
        ]
        self.assertEqual(len(entities), 700)
        rows = generator.generate_rows(
            entities, 15000, date(2025, 12, 1), 12, 42, generator.DEFAULT_RANGES
        )
        quality = generator.validate_rows(rows, entities, 15000, date(2025, 12, 1), 12)
        self.assertEqual(sorted(quality["categories"].values()), [2142] + [2143] * 6)
        self.assertEqual(quality["entities"], 700)
        self.assertEqual(quality["transactions_per_entity"]["min"], 21)
        self.assertEqual(quality["transactions_per_entity"]["max"], 22)


if __name__ == "__main__":
    unittest.main()
