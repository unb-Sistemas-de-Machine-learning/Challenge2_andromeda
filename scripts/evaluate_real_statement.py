"""Evaluate frozen stage-2 classifiers on cautiously labeled business Pix rows.

This is a small, private external check of merchant-type proxy labels, not a
measurement of the actual purpose of each transfer. No training occurs here.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.inference.unseen_generalization_stage2 import Stage2Classifier
from scripts.train_synthetic_expense import classification_metrics

DEFAULT_CSV = ROOT / "data" / "private" / "aug2026_business_transfers.csv"
DEFAULT_AUDIT = ROOT / "data" / "private" / "aug2026_transfer_audit.json"
DEFAULT_MODEL = ROOT / "models" / "unseen_generalization_stage2"
DEFAULT_REPORT = ROOT / "data" / "private" / "aug2026_model_evaluation"
DEFAULT_PREDICTIONS = ROOT / "data" / "private" / "aug2026_model_predictions.csv"
SEEDS = (101, 211, 307, 401, 503)
REQUIRED = ("data", "destinatario", "valor_brl", "categoria", "status_rotulo", "avaliavel", "marca_catalogo")
PII = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\bCPF\b|\bConta:|•")


def read_private_csv(path: Path):
    with path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != REQUIRED:
            raise ValueError("Esquema do CSV privado inesperado")
        rows = list(reader)
    if not rows:
        raise ValueError("CSV privado vazio")
    for line, row in enumerate(rows, 2):
        if PII.search(" ".join(row.values())):
            raise ValueError(f"Identificador pessoal/financeiro encontrado na linha {line}")
        if row["avaliavel"] == "sim" and (not row["categoria"] or row["status_rotulo"] != "sustentado"):
            raise ValueError(f"Rótulo avaliável incoerente na linha {line}")
    return rows


def company_metrics(rows, predictions, classes):
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        groups[row["destinatario"]].append(index)
    truth, pred = [], []
    for name in sorted(groups):
        indices = groups[name]
        labels = {rows[i]["categoria"] for i in indices}
        if len(labels) != 1:
            raise ValueError(f"Categoria conflitante para {name}")
        truth.append(next(iter(labels)))
        pred.append(sorted(Counter(predictions[i] for i in indices).items(),
                           key=lambda item: (-item[1], item[0]))[0][0])
    return classification_metrics(truth, pred, classes)


def subset_metrics(rows, predictions, classes, catalogue_brand):
    indices = [i for i, row in enumerate(rows) if (row["marca_catalogo"] == "sim") == catalogue_brand]
    if not indices:
        return None
    part = [rows[i] for i in indices]
    part_pred = [predictions[i] for i in indices]
    return {"transactions": classification_metrics([row["categoria"] for row in part], part_pred, classes),
            "companies": company_metrics(part, part_pred, classes)}


def evaluate(rows, model_dir: Path, seeds=SEEDS):
    eligible = [row for row in rows if row["avaliavel"] == "sim"]
    results = []
    preview_predictions = {}
    for seed in seeds:
        variants = {}
        for variant in ("A", "B"):
            model = Stage2Classifier(model_dir / f"seed_{seed}" / variant)
            if variant == "A" and model.metadata["features"] != ["destinatario"]:
                raise ValueError("Atributos inesperados no modelo A")
            if variant == "B" and model.metadata["features"] != ["destinatario", "valor_brl"]:
                raise ValueError("Atributos inesperados no modelo B")
            classes = model.metadata["classes"]
            predictions = [model.predict(row["destinatario"],
                                         float(row["valor_brl"]) if variant == "B" else None)["categoria"]
                           for row in eligible]
            metrics = classification_metrics([row["categoria"] for row in eligible], predictions, classes)
            variants[variant] = {"transactions": metrics,
                                 "companies": company_metrics(eligible, predictions, classes),
                                 "catalogue_brand": subset_metrics(eligible, predictions, classes, True),
                                 "outside_catalogue_brand": subset_metrics(eligible, predictions, classes, False),
                                 "predictions": predictions}
            if seed == seeds[0]:
                preview_predictions[variant] = [model.predict(row["destinatario"],
                    float(row["valor_brl"]) if variant == "B" else None)["categoria"] for row in rows]
        results.append({"seed": seed, "models": variants})
    return eligible, results, preview_predictions


def markdown_report(report):
    lines = ["# Avaliação privada do extrato real", "",
             "## Escopo e privacidade", "",
             f"PDF: {report['extraction']['pages']} páginas, "
             f"{report['extraction']['outgoing_pix']} Pix enviados. "
             f"Foram retiradas {report['extraction']['recipient_types'].get('person', 0)} "
             "transferências para CPF e "
             f"{report['extraction']['recipient_types'].get('personal_name_mei', 0)} "
             "para MEI com nome pessoal. O CSV contém "
             f"{report['extraction']['business_rows']} transferências a "
             f"{report['extraction']['unique_businesses']} nomes empresariais. "
             "Pix recebidos e boletos não entram nesta análise. A soma dos Pix "
             "enviados com os boletos excluídos reconcilia com o total de saídas "
             f"do PDF: R$ {report['extraction']['reconciliation']['statement_total_outgoing_brl']}.", "",
             f"Há {report['evaluable_transactions']} transferências com rótulo sustentado "
             f"pelo tipo de destinatário, referentes a {report['evaluable_companies']} "
             "empresas. Rótulos sugeridos e indeterminados não entram na acurácia. "
             "A finalidade efetiva de uma transferência não é comprovada pelo nome "
             "da empresa; portanto, esta medição compara previsões com rótulos proxy.", "",
             "## Resultados dos modelos congelados", "",
             "| Seed | A acertos / transferências | A empresas corretas | B acertos / transferências | B empresas corretas |",
             "|---:|---:|---:|---:|---:|"]
    for item in report["per_seed"]:
        a, b = item["models"]["A"], item["models"]["B"]
        lines.append(f"| {item['seed']} | {round(a['transactions']['accuracy'] * a['transactions']['n'])}/{a['transactions']['n']} | "
                     f"{round(a['companies']['accuracy'] * a['companies']['n'])}/{a['companies']['n']} | "
                     f"{round(b['transactions']['accuracy'] * b['transactions']['n'])}/{b['transactions']['n']} | "
                     f"{round(b['companies']['accuracy'] * b['companies']['n'])}/{b['companies']['n']} |")
    lines += ["", "As cinco versões compartilham o mesmo catálogo sintético e este "
              "mesmo extrato; suas médias são apenas descritivas:", "",
              "| Variante | Acurácia média por transferência | Acurácia média por empresa | F1 macro médio (cinco classes) |",
              "|---|---:|---:|---:|"]
    for variant in ("A", "B"):
        item = report["aggregate"][variant]
        lines.append(f"| {variant} | {item['transaction_accuracy_mean']:.3f} | "
                     f"{item['company_accuracy_mean']:.3f} | {item['macro_f1_five_classes_mean']:.3f} |")
    lines += ["", "Erros da versão seed 101: " + "; ".join(
        f"{variant}: {', '.join(names) if names else 'nenhum'}" for variant, names in
        report["seed101_error_companies"].items()) + "."]
    lines += ["", "## Suporte e limites", "",
              "Distribuição dos 12 rótulos avaliáveis: " + ", ".join(
                  f"{category} {count}" for category, count in report["true_distribution"].items()) + ".", "",
              "Marcas já presentes no catálogo sintético foram marcadas separadamente. "
              "As métricas para nomes fora desse catálogo estão no JSON e têm amostra "
              "ainda menor. Transporte não possui rótulo sustentado neste extrato; "
              "o F1 macro de cinco classes inclui zero para essa classe sem suporte. "
              "As seis transferências à mesma concessionária não são seis empresas "
              "independentes. Nenhuma regra, peso ou limiar foi ajustado após ver "
              "este extrato.", "",
              "O modelo principal anterior foi treinado com outro mapeamento de "
              "classes e não cobre Saúde; a comparação aqui usa somente os modelos "
              "experimentais A e B da Etapa 2. A avaliação não comprova capacidade "
              "de classificar a finalidade de gastos bancários reais.", ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--report-prefix", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--predictions", type=Path, default=DEFAULT_PREDICTIONS)
    args = parser.parse_args(argv)
    rows = read_private_csv(args.csv)
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    if audit["business_rows"] != len(rows):
        raise ValueError("Contagem de linhas difere da auditoria de extração")
    eligible, results, preview = evaluate(rows, args.model_dir)
    if not eligible:
        raise ValueError("Nenhuma linha tem rótulo sustentado")
    summary = {variant: {
        "transaction_accuracy_mean": statistics.mean(item["models"][variant]["transactions"]["accuracy"] for item in results),
        "company_accuracy_mean": statistics.mean(item["models"][variant]["companies"]["accuracy"] for item in results),
        "macro_f1_five_classes_mean": statistics.mean(item["models"][variant]["transactions"]["macro_f1"] for item in results),
    } for variant in ("A", "B")}
    report = {"extraction": audit, "private_csv_sha256": hashlib.sha256(args.csv.read_bytes()).hexdigest(),
              "evaluable_transactions": len(eligible),
              "evaluable_companies": len({row["destinatario"] for row in eligible}),
              "true_distribution": dict(sorted(Counter(row["categoria"] for row in eligible).items())),
              "per_seed": results, "aggregate": summary,
              "seed101_error_companies": {variant: sorted({row["destinatario"] for row, predicted in
                  zip(eligible, results[0]["models"][variant]["predictions"])
                  if predicted != row["categoria"]}) for variant in ("A", "B")},
              "label_note": "Merchant-type proxy labels assigned before model inference; suggested or unknown labels excluded.",
              "no_retraining": True}
    prefix = args.report_prefix
    prefix.parent.mkdir(parents=True, exist_ok=True)
    prefix.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    prefix.with_suffix(".md").write_text(markdown_report(report), encoding="utf-8")
    args.predictions.parent.mkdir(parents=True, exist_ok=True)
    with args.predictions.open("w", encoding="utf-8", newline="") as file:
        fields = [*REQUIRED, "predicao_A_seed101", "predicao_B_seed101", "acerto_A", "acerto_B"]
        writer = csv.DictWriter(file, fieldnames=fields); writer.writeheader()
        for i, row in enumerate(rows):
            evaluable = row["avaliavel"] == "sim"
            writer.writerow({**row, "predicao_A_seed101": preview["A"][i],
                             "predicao_B_seed101": preview["B"][i],
                             "acerto_A": ("sim" if preview["A"][i] == row["categoria"] else "não") if evaluable else "",
                             "acerto_B": ("sim" if preview["B"][i] == row["categoria"] else "não") if evaluable else ""})
    print(json.dumps({"business_rows": len(rows), "evaluable": len(eligible),
                      "companies": report["evaluable_companies"],
                      "seed101": {variant: {"transaction_accuracy": results[0]["models"][variant]["transactions"]["accuracy"],
                                            "company_accuracy": results[0]["models"][variant]["companies"]["accuracy"]}
                                  for variant in ("A", "B")}, "aggregate": summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
