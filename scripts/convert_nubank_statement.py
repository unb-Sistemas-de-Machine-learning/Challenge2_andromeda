"""Extract outgoing Pix transfers from a Nubank PDF without retaining PII.

Only recipients accompanied by a CNPJ and a non-personal business name are
eligible for the output. CPF recipients, personal-name MEIs, identifiers and
account details are discarded in memory. The PDF is never modified.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LABELS = ROOT / "data" / "private" / "statement_company_labels.json"
DEFAULT_CSV = ROOT / "data" / "private" / "aug2026_business_transfers.csv"
DEFAULT_AUDIT = ROOT / "data" / "private" / "aug2026_transfer_audit.json"
MONTHS = {"JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6,
          "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12}
CNPJ = re.compile(r"\d{2}\.\d{3}\.\d{3}\s*/\s*\d{4}-\s*\d{2}")
AMOUNT = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{2}")
DATE = re.compile(r"^(\d{2})\s+(JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ)\s+(\d{4})\b")
MEI_PERSONAL_NAME = re.compile(r"^\d{2}\.\d{3}\.\d{3}\s+[A-ZÀ-Ÿ][A-ZÀ-Ÿ\s]+$")
CATEGORIES = {"alimentação", "gastos_fixos", "lazer", "saúde", "transporte"}


def lines_by_position(page):
    """Group words by baseline, retaining the four visible statement columns."""
    words = sorted((word for word in page.extract_words() if 150 <= word["top"] < 710),
                   key=lambda word: (word["top"], word["x0"]))
    groups = []
    for word in words:
        if not groups or abs(word["top"] - groups[-1][0]) > 2:
            groups.append((word["top"], [word]))
        else:
            groups[-1][1].append(word)
    for _, group in groups:
        group.sort(key=lambda word: word["x0"])
        yield tuple(" ".join(word["text"] for word in group if left <= word["x0"] < right)
                    for left, right in ((45, 110), (110, 250), (250, 505), (490, 595)))


def classify_recipient(body: str):
    if "•" in body or re.search(r"\bCPF\b", body):
        return "person", None
    match = CNPJ.search(body)
    if match:
        name = " ".join(body[:match.start()].rsplit(" - ", 1)[0].strip(" -").split())
        if not name:
            return "unresolved", None
        if MEI_PERSONAL_NAME.fullmatch(name):
            return "personal_name_mei", None
        return "business", name
    return "unresolved", None


def extract_sent_pix(pdf_path: Path):
    from pdfplumber import open as open_pdf

    records = []
    current_date = None
    pending = None

    def finish():
        nonlocal pending
        if pending is not None:
            kind, name = classify_recipient(pending["recipient_fragment"])
            records.append({"date": pending["date"], "amount": pending["amount"],
                            "kind": kind, "recipient": name, "page": pending["page"]})
            pending = None

    with open_pdf(pdf_path) as document:
        page_count = len(document.pages)
        for page_number, page in enumerate(document.pages, 1):
            for date_column, type_column, recipient_column, amount_column in lines_by_position(page):
                date_match = DATE.match(date_column)
                if date_match:
                    finish()
                    current_date = date(int(date_match.group(3)), MONTHS[date_match.group(2)],
                                        int(date_match.group(1))).isoformat()
                if type_column.startswith("Transferência enviada pelo Pix"):
                    finish()
                    amount_match = AMOUNT.search(amount_column)
                    amount = (str(Decimal(amount_match.group().replace(".", "").replace(",", ".")))
                              if amount_match else None)
                    if amount_match:
                        recipient_column = recipient_column.replace(amount_match.group(), "")
                    pending = {"date": current_date, "amount": amount,
                               "recipient_fragment": recipient_column, "page": page_number}
                elif pending is not None and recipient_column:
                    # Description can continue at the top of the next page.
                    if not (CNPJ.search(pending["recipient_fragment"]) or "•" in pending["recipient_fragment"]):
                        pending["recipient_fragment"] += " " + recipient_column
    finish()
    missing = [(row["page"], row["date"] is None, row["amount"] is None)
               for row in records if row["date"] is None or row["amount"] is None]
    if missing:
        raise ValueError(f"Data ou valor de transferência não recuperado (página, sem_data, sem_valor): {missing}")
    return records, page_count


def reconcile_outgoing(pdf_path: Path, pix_records):
    from pdfplumber import open as open_pdf

    pix_sum = sum(Decimal(row["amount"]) for row in pix_records)
    boleto_sum = Decimal("0.00")
    boleto_count = 0
    with open_pdf(pdf_path) as document:
        first_page = document.pages[0].extract_text() or ""
        displayed = re.search(r"Total de saídas\s+-(\d{1,3}(?:\.\d{3})*,\d{2})", first_page)
        if not displayed:
            raise ValueError("Total de saídas do PDF não encontrado")
        statement_total = Decimal(displayed.group(1).replace(".", "").replace(",", "."))
        for page in document.pages:
            for _, type_column, _, amount_column in lines_by_position(page):
                if type_column.startswith("Pagamento de boleto efetuado"):
                    match = AMOUNT.search(amount_column)
                    if not match:
                        raise ValueError("Valor de boleto não recuperado")
                    boleto_sum += Decimal(match.group().replace(".", "").replace(",", "."))
                    boleto_count += 1
    if pix_sum + boleto_sum != statement_total:
        raise ValueError("Soma de Pix enviados e boletos diverge do total de saídas do PDF")
    return {"sent_pix_sum_brl": str(pix_sum), "boleto_count_excluded": boleto_count,
            "boleto_sum_brl_excluded": str(boleto_sum),
            "statement_total_outgoing_brl": str(statement_total), "outgoing_reconciled": True}


def load_labels(path: Path):
    labels = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(labels, dict):
        raise ValueError("Rótulos devem mapear empresa para categoria e justificativa")
    for name, item in labels.items():
        if not isinstance(item, dict) or item.get("categoria") not in CATEGORIES | {None}:
            raise ValueError(f"Categoria inválida para {name}")
        if item.get("status") not in {"sustentado", "sugerido", "indeterminado"}:
            raise ValueError(f"Status de rótulo inválido para {name}")
        if (item["status"] == "indeterminado") != (item["categoria"] is None):
            raise ValueError(f"Categoria e status incoerentes para {name}")
        if not item.get("justificativa"):
            raise ValueError(f"Justificativa ausente para {name}")
        if item.get("catalogue_brand") is not None and not isinstance(item["catalogue_brand"], str):
            raise ValueError(f"Marca no catálogo inválida para {name}")
    return labels


def write_labeled_csv(records, labels, output: Path):
    business_names = {row["recipient"] for row in records if row["kind"] == "business"}
    if business_names != set(labels):
        raise ValueError(f"Mapa de rótulos não cobre exatamente as empresas: "
                         f"faltam {sorted(business_names - set(labels))}; sobram {sorted(set(labels) - business_names)}")
    rows = []
    for record in records:
        if record["kind"] != "business":
            continue
        category = labels[record["recipient"]]["categoria"]
        status = labels[record["recipient"]]["status"]
        rows.append({"data": record["date"], "destinatario": record["recipient"],
                     "valor_brl": f"{Decimal(record['amount']):.2f}",
                     "categoria": category or "", "status_rotulo": status,
                     "avaliavel": "sim" if status == "sustentado" else "não",
                     "marca_catalogo": "sim" if labels[record["recipient"]].get("catalogue_brand") else "não"})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["data", "destinatario", "valor_brl", "categoria",
                                                 "status_rotulo", "avaliavel", "marca_catalogo"])
        writer.writeheader(); writer.writerows(rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    parser.add_argument("--output", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument("--inspect", action="store_true", help="List only business recipients, no identifiers")
    args = parser.parse_args(argv)
    records, pages = extract_sent_pix(args.pdf)
    if args.inspect:
        print(json.dumps({"pages": pages, "sent_pix": len(records),
                          "kinds": dict(Counter(row["kind"] for row in records)),
                          "business_recipients": sorted({row["recipient"] for row in records
                                                         if row["kind"] == "business"})}, ensure_ascii=False, indent=2))
        return 0
    labels = load_labels(args.labels)
    reconciliation = reconcile_outgoing(args.pdf, records)
    rows = write_labeled_csv(records, labels, args.output)
    audit = {"source_pdf_sha256": hashlib.sha256(args.pdf.read_bytes()).hexdigest(),
             "pages": pages, "outgoing_pix": len(records),
             "recipient_types": dict(Counter(row["kind"] for row in records)),
             "business_rows": len(rows), "unique_businesses": len({row["destinatario"] for row in rows}),
             "evaluable_rows": sum(row["avaliavel"] == "sim" for row in rows),
             "label_status_counts": dict(Counter(row["status_rotulo"] for row in rows)),
             "unresolved_business_categories": sorted({row["destinatario"] for row in rows
                                                         if row["avaliavel"] != "sim"}),
             "categories": dict(Counter(row["categoria"] for row in rows if row["categoria"])),
             "note": "Only outgoing Pix to CNPJ business names; CPF and personal-name MEIs excluded. No identifiers retained.",
             "reconciliation": reconciliation}
    args.audit.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
