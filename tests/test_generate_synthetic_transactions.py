"""Isolated contract tests for synthetic Brazilian transaction generation."""

from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import json
from pathlib import Path
import tempfile
import unittest

from scripts.generate_synthetic_transactions import (
    FIELDS, generate_rows, main, read_merchants, read_output, read_ranges,
    validate_rows, write_csv,
)


CATEGORIES = ("alimentação", "gastos_fixos", "lazer", "saúde", "transporte")


class SyntheticTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "merchants.csv"
        self.ranges_path = self.root / "ranges.json"
        self.output = self.root / "transactions.csv"
        self.report = self.root / "report.json"
        self.merchants = [(f"Empresa {category} {number}", category)
                          for category in CATEGORIES for number in (1, 2)]
        self._write_source(self.merchants)
        bands = {"small": [500, 5000], "medium": [3000, 20000],
                 "large": [15000, 100000]}
        self.ranges_path.write_text(
            json.dumps({category: bands for category in CATEGORIES}, ensure_ascii=False),
            encoding="utf-8",
        )
        self.ranges = read_ranges(self.ranges_path, list(CATEGORIES))

    def _write_source(self, merchants):
        with self.source.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(("empresa", "categoria"))
            writer.writerows(merchants)

    def _rows(self, seed=42):
        return generate_rows(self.merchants, self.ranges, seed=seed, count=100,
                             start=date(2026, 1, 1), months=12)

    def test_exact_counts_original_mapping_and_company_coverage(self):
        merchants, source = read_merchants(self.source)
        rows = self._rows()
        self.assertEqual(source["delimiter"], ";")
        self.assertEqual(source["encoding"], "utf-8-sig")
        self.assertEqual(len(rows), 100)
        self.assertEqual(Counter(row["categoria"] for row in rows),
                         Counter({category: 20 for category in CATEGORIES}))
        self.assertEqual(Counter(row["destinatario"] for row in rows),
                         Counter({name: 10 for name, _ in merchants}))
        self.assertEqual({row["destinatario"] for row in rows},
                         {name for name, _ in merchants})
        self.assertTrue(all(validate_rows(rows, merchants, 100).values()))

    def test_invalid_source_rows_are_rejected_without_silent_discard(self):
        for bad_row, expected in [(("", "lazer"), "vazia"),
                                  (("Empresa lazer 1", "lazer"), "duplicada"),
                                  (("Empresa lazer 1", "saúde"), "conflito")]:
            with self.subTest(bad_row=bad_row):
                self._write_source(self.merchants + [bad_row])
                with self.assertRaisesRegex(ValueError, expected):
                    read_merchants(self.source)

    def test_fixed_seed_is_reproducible(self):
        self.assertEqual(self._rows(42), self._rows(42))
        self.assertNotEqual(self._rows(42), self._rows(43))

    def test_values_dates_and_distinct_days(self):
        rows = self._rows()
        days_by_company = defaultdict(set)
        for row in rows:
            self.assertRegex(row["valor_brl"], r"^\d+\.\d{2}$")
            self.assertGreater(float(row["valor_brl"]), 0)
            timestamp = datetime.fromisoformat(row["data_hora"])
            self.assertGreaterEqual(timestamp.date(), date(2026, 1, 1))
            self.assertLess(timestamp.date(), date(2027, 1, 1))
            self.assertGreaterEqual(timestamp.hour, 6)
            self.assertLessEqual(timestamp.hour, 23)
            days_by_company[row["destinatario"]].add(timestamp.date())
        self.assertEqual({len(days) for days in days_by_company.values()}, {10})
        self.assertGreater(len({row["valor_brl"] for row in rows}), 50)

    def test_csv_round_trip_exact_header(self):
        rows = self._rows()
        write_csv(self.output, rows)
        restored, columns = read_output(self.output)
        self.assertEqual(tuple(columns), FIELDS)
        self.assertEqual(restored, rows)
        self.assertEqual(self.output.read_bytes()[:4], b"dest")

    def test_unknown_company_changed_category_and_duplicate_are_detected(self):
        rows = self._rows()
        altered = [dict(row) for row in rows]
        altered[0]["destinatario"] = "Empresa inventada"
        self.assertFalse(validate_rows(altered, self.merchants, 100)["empresas_da_origem"])
        altered = [dict(row) for row in rows]
        altered[0]["categoria"] = next(category for category in CATEGORIES
                                         if category != altered[0]["categoria"])
        self.assertFalse(validate_rows(altered, self.merchants, 100)["associacao_empresa_categoria"])
        altered = [dict(row) for row in rows]
        altered[0] = dict(altered[1])
        self.assertFalse(validate_rows(altered, self.merchants, 100)["sem_duplicatas_integrais"])

    def test_invalid_value_date_and_extra_column_are_detected(self):
        rows = self._rows()
        altered = [dict(row) for row in rows]
        altered[0]["valor_brl"] = "NaN"
        self.assertFalse(validate_rows(altered, self.merchants, 100)["valores_positivos_finitos_duas_casas"])
        altered = [dict(row) for row in rows]
        altered[0]["data_hora"] = "2026-02-30T10:00:00"
        self.assertFalse(validate_rows(altered, self.merchants, 100)["datas_horas_validas"])
        altered = [dict(row) for row in rows]
        altered[0]["extra"] = "não esperada"
        self.assertFalse(validate_rows(altered, self.merchants, 100)["colunas_exatas"])

    def test_main_writes_csv_and_quality_report(self):
        result = main(["--source", str(self.source), "--output", str(self.output),
                       "--report", str(self.report), "--ranges", str(self.ranges_path),
                       "--count", "100", "--start-date", "2026-01-01"])
        self.assertEqual(result, 0)
        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual(report["output"]["rows"], 100)
        self.assertEqual(report["source"]["unique_companies"], 10)
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual(report["invalid_records"], 0)
        self.assertEqual(report["duplicate_records"], 0)


if __name__ == "__main__":
    unittest.main()
