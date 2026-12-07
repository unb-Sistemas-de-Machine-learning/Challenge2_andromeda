"""Private statement conversion and evaluation contracts with isolated fixtures."""

import csv
from pathlib import Path
import tempfile
import unittest

from scripts.convert_nubank_statement import classify_recipient, lines_by_position, write_labeled_csv
from scripts.evaluate_real_statement import company_metrics, read_private_csv


class FakePage:
    def __init__(self, words):
        self.words = words

    def extract_words(self):
        return self.words


class RealStatementProcessingTests(unittest.TestCase):
    def test_recipient_type_detection_and_identifier_removal(self):
        self.assertEqual(classify_recipient("SANEAGO - 01.616.929/0001-02 - BANCO"),
                         ("business", "SANEAGO"))
        self.assertEqual(classify_recipient("SKOWSAND TECNOLOGIA LTDA - 16.919.133/0001- 04 - BANCO"),
                         ("business", "SKOWSAND TECNOLOGIA LTDA"))
        self.assertEqual(classify_recipient("PESSOA EXEMPLO - •••.123.456-•• - BANCO"),
                         ("person", None))
        self.assertEqual(classify_recipient("48.785.214 NOME PESSOAL - 48.785.214/0001-00"),
                         ("personal_name_mei", None))

    def test_layout_columns_recover_amount_on_same_baseline(self):
        def word(value, x, top):
            return {"text": value, "x0": x, "top": top}
        page = FakePage([word("01", 57, 200), word("AGO", 72, 200), word("2026", 95, 200),
                         word("Transferência", 120, 220), word("enviada", 165, 220),
                         word("pelo", 202, 220), word("Pix", 228, 220),
                         word("SANEAGO", 251, 220), word("-", 311, 220),
                         word("01.616.929/0001-02", 320, 220), word("1.500,00", 499, 220)])
        lines = list(lines_by_position(page))
        self.assertEqual(lines[0][0], "01 AGO 2026")
        self.assertTrue(lines[1][1].startswith("Transferência enviada pelo Pix"))
        self.assertIn("SANEAGO", lines[1][2])
        self.assertIn("1.500,00", lines[1][3])

    def test_csv_excludes_people_and_marks_uncertain_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "business.csv"
            records = [
                {"kind": "person", "recipient": None, "date": "2026-08-01", "amount": "12.50"},
                {"kind": "personal_name_mei", "recipient": None, "date": "2026-08-01", "amount": "13.50"},
                {"kind": "business", "recipient": "SANEAGO", "date": "2026-08-01", "amount": "33.10"},
                {"kind": "business", "recipient": "INTERMEDIADOR", "date": "2026-08-02", "amount": "44.00"},
            ]
            labels = {"SANEAGO": {"categoria": "gastos_fixos", "status": "sustentado",
                                  "justificativa": "Água", "catalogue_brand": "Saneago"},
                      "INTERMEDIADOR": {"categoria": None, "status": "indeterminado",
                                        "justificativa": "Finalidade não visível"}}
            rows = write_labeled_csv(records, labels, output)
            restored = read_private_csv(output)
            self.assertEqual(len(rows), 2)
            self.assertEqual(restored[0]["avaliavel"], "sim")
            self.assertEqual(restored[1]["avaliavel"], "não")
            self.assertNotIn("PESSOA", output.read_text(encoding="utf-8"))

    def test_company_metrics_does_not_treat_repeated_rows_as_new_companies(self):
        rows = [{"destinatario": "A", "categoria": "alimentação"},
                {"destinatario": "A", "categoria": "alimentação"},
                {"destinatario": "B", "categoria": "saúde"}]
        metrics = company_metrics(rows, ["alimentação", "alimentação", "alimentação"],
                                  ["alimentação", "saúde"])
        self.assertEqual(metrics["n"], 2)
        self.assertEqual(metrics["accuracy"], .5)


if __name__ == "__main__":
    unittest.main()
