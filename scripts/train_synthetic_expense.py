"""Benchmark an isolated expense classifier on the 10,000-row synthetic CSV.

The project has no scikit-learn installation, so this reuses its NumPy TF-IDF
vectorizer and SGD multinomial logistic classifier. All tuning uses validation;
test predictions are computed once per preregistered candidate after selection.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import platform
import random
import re
import statistics
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from generate_synthetic_transactions import FIELDS, read_merchants
from run_benchmark import Linear, Vectorizer, tokens

DEFAULT_DATA = ROOT / "data" / "synthetic" / "transacoes_bancarias_10000.csv"
DEFAULT_SOURCE = ROOT / "output" / "extrato_500_empresas_rascunho.csv"
DEFAULT_MODEL = ROOT / "models" / "synthetic_expense_experimental"
DEFAULT_REPORT = ROOT / "reports" / "synthetic_expense_experiment"
PRIMARY_MODEL = ROOT / "models" / "bank_transactions_v1"
ALPHAS = (0.001, 0.1)
KINDS = ("word", "char")
FEATURES_TEXT = "description"
FEATURES_EXTRA = "description_amount_hour_time"


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model_hashes(path: Path) -> dict[str, str]:
    return {file.name: file_hash(file) for file in sorted(path.iterdir()) if file.is_file()}


def clean_text(name: str, classes: list[str]) -> str:
    """Remove literal target-label words from a merchant name before modeling."""
    pattern = r"\b(?:" + "|".join(re.escape(label) for label in classes) + r")\b"
    return " ".join(re.sub(pattern, " ", name, flags=re.IGNORECASE).split())


def load_data(path: Path, source_path: Path, expected_count: int = 10000) -> tuple[list[dict], dict]:
    merchants, source = read_merchants(source_path)
    mapping = dict(merchants)
    classes = source["categories"]
    with path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, delimiter=",")
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"Colunas inesperadas: {reader.fieldnames}")
        raw_rows = list(reader)
    if len(raw_rows) != expected_count:
        raise ValueError(f"Esperadas {expected_count} linhas; encontradas {len(raw_rows)}")
    rows = []
    seen = set()
    for line, row in enumerate(raw_rows, 2):
        if None in row or any(row.get(field) is None or not row[field].strip() for field in FIELDS):
            raise ValueError(f"Linha {line}: campo ausente ou coluna extra")
        name, label = row["destinatario"], row["categoria"]
        if name not in mapping or mapping[name] != label:
            raise ValueError(f"Linha {line}: destinatário/categoria não corresponde à origem")
        fingerprint = tuple(row[field] for field in FIELDS)
        if fingerprint in seen:
            raise ValueError(f"Linha {line}: transação duplicada")
        seen.add(fingerprint)
        if not re.fullmatch(r"\d+\.\d{2}", row["valor_brl"]):
            raise ValueError(f"Linha {line}: valor inválido")
        try:
            amount = Decimal(row["valor_brl"])
            stamp = datetime.fromisoformat(row["data_hora"])
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Linha {line}: valor ou data inválidos") from exc
        if not amount.is_finite() or amount <= 0 or stamp.tzinfo is not None:
            raise ValueError(f"Linha {line}: valor ou fuso inválidos")
        text = clean_text(name, classes)
        if not text:
            raise ValueError(f"Linha {line}: nome vazio após retirar nomes de categorias")
        rows.append({"destinatario": name, "categoria": label,
                     "valor_brl": float(amount), "data_hora": row["data_hora"],
                     "hour": stamp.hour, "timestamp": row["data_hora"],
                     "text": text, "amount": float(amount)})
    counts = Counter(row["categoria"] for row in rows)
    if set(counts) != set(classes) or len({row["destinatario"] for row in rows}) != source["unique_companies"]:
        raise ValueError("Cobertura de categorias ou empresas difere da origem")
    if expected_count == 10000 and (source["unique_companies"] != 500 or any(counts[c] != 2000 for c in classes)):
        raise ValueError("O dataset esperado deve ter 500 empresas e 2.000 transações por categoria")
    provenance = {"dataset_path": str(path.resolve()), "dataset_sha256": file_hash(path),
                  "source": source, "rows": len(rows), "companies": len({row["destinatario"] for row in rows}),
                  "categories": dict(sorted(counts.items())), "invalid_rows": 0, "discarded_rows": 0,
                  "companies_with_label_word_removed": len({row["destinatario"] for row in rows
                                                             if row["text"] != row["destinatario"]})}
    return rows, provenance


def split_data(rows: list[dict], seed: int, grouped: bool) -> dict[str, list[dict]]:
    """Stratified 70/15/15, either within each merchant or across merchants."""
    rng = random.Random(seed)
    partitions = {"train": [], "validation": [], "test": []}
    by_category = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_category[row["categoria"]][row["destinatario"]].append(row)
    for category in sorted(by_category):
        companies = by_category[category]
        names = sorted(companies)
        rng.shuffle(names)
        if grouped:
            n = len(names)
            cuts = (int(n * .70), int(n * .85))
            if cuts[0] == 0 or cuts[1] == cuts[0] or cuts[1] == n:
                raise ValueError(f"Empresas insuficientes para três partições em {category}")
            for part, subset in zip(partitions, (names[:cuts[0]], names[cuts[0]:cuts[1]], names[cuts[1]:])):
                for name in subset:
                    partitions[part].extend(companies[name])
        else:
            for name in names:
                company_rows = list(companies[name])
                rng.shuffle(company_rows)
                n = len(company_rows)
                cuts = (int(n * .70), int(n * .85))
                if cuts[0] == 0 or cuts[1] == cuts[0] or cuts[1] == n:
                    raise ValueError(f"Transações insuficientes para três partições de {name}")
                for part, subset in zip(partitions, (company_rows[:cuts[0]], company_rows[cuts[0]:cuts[1]], company_rows[cuts[1]:])):
                    partitions[part].extend(subset)
    for part in partitions:
        rng.shuffle(partitions[part])
    verify_split(rows, partitions, grouped)
    return partitions


def verify_split(rows: list[dict], parts: dict[str, list[dict]], grouped: bool) -> None:
    assert set(parts) == {"train", "validation", "test"}
    assert sum(map(len, parts.values())) == len(rows)
    ids = [set(id(row) for row in part) for part in parts.values()]
    assert all(not ids[i] & ids[j] for i in range(3) for j in range(i + 1, 3))
    assert set.union(*ids) == set(id(row) for row in rows)
    labels = {row["categoria"] for row in rows}
    assert all({row["categoria"] for row in part} == labels for part in parts.values())
    if grouped:
        groups = [{row["destinatario"] for row in part} for part in parts.values()]
        assert all(not groups[i] & groups[j] for i in range(3) for j in range(i + 1, 3))


def classification_metrics(y_true: list[str], y_pred: list[str], classes: list[str]) -> dict:
    if len(y_true) != len(y_pred) or not y_true or any(y not in classes for y in y_true + y_pred):
        raise ValueError("Rótulos ou quantidade inválidos para métricas")
    cm = np.array([[sum(a == truth and b == pred for truth, pred in zip(y_true, y_pred))
                    for b in classes] for a in classes], dtype=int)
    per = {}
    for i, label in enumerate(classes):
        tp = int(cm[i, i]); support = int(cm[i].sum()); predicted = int(cm[:, i].sum())
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[label] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    n = len(y_true)
    return {"n": n, "accuracy": float(cm.trace() / n),
            "macro_precision": statistics.mean(v["precision"] for v in per.values()),
            "macro_recall": statistics.mean(v["recall"] for v in per.values()),
            "macro_f1": statistics.mean(v["f1"] for v in per.values()),
            "weighted_f1": sum(v["f1"] * v["support"] for v in per.values()) / n,
            "per_class": per, "confusion_matrix": cm.tolist(), "class_order": classes,
            "true_distribution": dict(sorted(Counter(y_true).items())),
            "predicted_distribution": dict(sorted(Counter(y_pred).items())),
            "zero_division": 0}


def fit_candidate(train: list[dict], kind: str, alpha: float, classes: list[str], fields: str = FEATURES_TEXT):
    if kind not in KINDS or fields not in (FEATURES_TEXT, FEATURES_EXTRA):
        raise ValueError("Características não permitidas")
    vectorizer = Vectorizer(kind, fields)
    # The existing Vectorizer.fit uses a set and Counter.most_common; equal-DF
    # tokens can change order across Python processes. Break ties by token.
    document_frequency = Counter()
    for row in train:
        document_frequency.update(set(tokens(row["text"], kind) + vectorizer.extras(row)))
    ranked = sorted(document_frequency, key=lambda token: (-document_frequency[token], token))[:6000]
    vectorizer.vocab = {token: index for index, token in enumerate(ranked)}
    vectorizer.idf = np.array(
        [math.log((1 + len(train)) / (1 + document_frequency[token])) + 1 for token in ranked],
        dtype=np.float32,
    )
    model = Linear("logistic", alpha, classes=classes)
    model.fit(vectorizer.transform(train), [row["categoria"] for row in train], len(vectorizer.vocab))
    return model, vectorizer


def predict_candidate(model, vectorizer, rows: list[dict]) -> tuple[list[str], list[float]]:
    pred, scores = model.predict(vectorizer.transform(rows))
    return pred.tolist(), scores.tolist()


def distinct_error_examples(errors: list[dict], limit: int = 5) -> list[dict]:
    examples = {}
    for error in errors:
        examples.setdefault(error["destinatario"], error)
        if len(examples) == limit:
            break
    return list(examples.values())


def run_experiment(parts: dict[str, list[dict]], classes: list[str], seed: int) -> tuple[dict, tuple]:
    train, val, test = (parts[name] for name in ("train", "validation", "test"))
    majority = sorted(classes, key=lambda c: (-sum(row["categoria"] == c for row in train), c))[0]
    candidates = []
    fitted = {}
    for kind in KINDS:
        for alpha in ALPHAS:
            model, vec = fit_candidate(train, kind, alpha, classes)
            pred, _ = predict_candidate(model, vec, val)
            score = classification_metrics([row["categoria"] for row in val], pred, classes)
            key = f"tfidf_{kind}_logistic_alpha_{alpha}"
            candidates.append({"model": key, "kind": kind, "alpha": alpha,
                               "features": ["destinatario"], "validation": score})
            fitted[key] = (model, vec)
    selected = max(candidates, key=lambda c: (c["validation"]["macro_f1"],
                                            c["validation"]["accuracy"],
                                            -KINDS.index(c["kind"]), -c["alpha"]))["model"]
    extra_kind = next(c["kind"] for c in candidates if c["model"] == selected)
    extra_alpha = next(c["alpha"] for c in candidates if c["model"] == selected)
    extra_model, extra_vec = fit_candidate(train, extra_kind, extra_alpha, classes, FEATURES_EXTRA)
    extra_pred, _ = predict_candidate(extra_model, extra_vec, val)
    extra_key = f"{selected}_plus_amount_time"
    candidates.append({"model": extra_key, "kind": extra_kind, "alpha": extra_alpha,
                       "features": ["destinatario", "valor_brl", "hora", "dia_semana", "mes"],
                       "validation": classification_metrics([row["categoria"] for row in val], extra_pred, classes),
                       "additional_features_experiment": True})
    fitted[extra_key] = (extra_model, extra_vec)
    for part_name, part in (("validation", val), ("test", test)):
        y = [row["categoria"] for row in part]
        for candidate in candidates:
            pred, scores = predict_candidate(*fitted[candidate["model"]], part)
            candidate[part_name] = classification_metrics(y, pred, classes)
            if part_name == "test":
                candidate["test_predictions"] = pred
                candidate["test_scores"] = scores
    baseline = {"model": "classe_majoritaria", "features": [], "majority_class": majority}
    for part_name, part in (("validation", val), ("test", test)):
        baseline[part_name] = classification_metrics(
            [row["categoria"] for row in part], [majority] * len(part), classes)
    chosen = next(item for item in candidates if item["model"] == selected)
    errors = [{"destinatario": row["destinatario"], "categoria_verdadeira": row["categoria"],
               "categoria_prevista": pred, "pontuacao_nao_calibrada": score}
              for row, pred, score in zip(test, chosen["test_predictions"], chosen["test_scores"])
              if row["categoria"] != pred]
    for candidate in candidates:
        candidate.pop("test_predictions")
        candidate.pop("test_scores")
    result = {"seed": seed, "sizes": {name: len(part) for name, part in parts.items()},
              "percentages": {name: len(part) / sum(map(len, parts.values())) for name, part in parts.items()},
              "company_counts": {name: len({row["destinatario"] for row in part}) for name, part in parts.items()},
              "category_counts": {name: dict(sorted(Counter(row["categoria"] for row in part).items()))
                                  for name, part in parts.items()},
              "selected_text_model": selected, "selection_metric": "validation macro_f1; accuracy and fixed order break ties",
              "baseline": baseline, "models": candidates,
              "test_delta_vs_majority": {metric: chosen["test"][metric] - baseline["test"][metric]
                                         for metric in ("accuracy", "macro_f1", "weighted_f1")},
              "extra_features_validation_delta_macro_f1": candidates[-1]["validation"]["macro_f1"] - chosen["validation"]["macro_f1"],
              "extra_features_test_delta_macro_f1": candidates[-1]["test"]["macro_f1"] - chosen["test"]["macro_f1"]}
    return result, fitted[selected], errors


def save_model(path: Path, fitted: tuple, classes: list[str], metadata: dict) -> None:
    model, vec = fitted
    path.mkdir(parents=True, exist_ok=True)
    # Fixed ZIP entry timestamps make the complete artifact byte-reproducible.
    with ZipFile(path / "weights.npz", "w") as archive:
        for key, array in (("w", model.w), ("b", model.b), ("idf", vec.idf)):
            buffer = BytesIO()
            np.save(buffer, array, allow_pickle=False)
            entry = ZipInfo(f"{key}.npy", date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            archive.writestr(entry, buffer.getvalue())
    (path / "metadata.json").write_text(json.dumps({**metadata, "kind": vec.kind,
        "fields": vec.fields, "classes": classes, "alpha": model.alpha,
        "vocab": vec.vocab}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def markdown_report(report: dict) -> str:
    lines = ["# Classificador experimental de gastos sintéticos", "",
             "## Objetivo e metodologia", "",
             "Reproduzir as cinco categorias do catálogo a partir do nome do destinatário. "
             "Foram feitos dois cenários estratificados (70/15/15): transações de empresas conhecidas "
             "e empresas inteiramente inéditas. O pré-processamento TF-IDF é ajustado apenas no treino. "
             "Hiperparâmetros são escolhidos na validação; o teste é consultado depois da seleção.", "",
             f"Nomes literais de categoria foram removidos do texto de entrada de "
             f"{report['dataset']['companies_with_label_word_removed']} empresas; o nome original permanece no CSV.", "",
             "## Origem e distribuição", "",
             f"CSV: `{report['dataset']['dataset_path']}`; SHA-256: `{report['dataset']['dataset_sha256']}`. "
             "O arquivo tem 10.000 linhas, 500 empresas e nenhum registro descartado.", "",
             "| Categoria | Transações |", "|---|---:|"]
    lines.extend(f"| {c} | {n} |" for c, n in report["dataset"]["categories"].items())
    lines += ["", "## Modelos e métricas", "",
              "TF-IDF por palavras ou caracteres + SGD de regressão logística multinomial, "
              "com alpha 0,001 e 0,1; classe majoritária como baseline. "
              "Divisão por zero nas métricas recebe 0. A pontuação softmax não é calibrada. "
              "scikit-learn não está instalado neste ambiente; a vetorização e o classificador "
              "são as implementações NumPy já existentes no projeto.", ""]
    for scenario, result in report["experiments"].items():
        lines += [f"### {scenario}", "",
                  f"Partições: {result['sizes']}; percentuais: " + ", ".join(
                      f"{part} {value:.1%}" for part, value in result["percentages"].items()) +
                  f". Empresas por partição: {result['company_counts']}.", "",
                  f"Categorias por partição: {result['category_counts']}.", "",
                  "| Modelo | Recursos | alpha | F1 macro val. | Acurácia teste | Precisão macro teste | Recall macro teste | F1 macro teste | F1 ponderado teste | N teste |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        items = [result["baseline"]] + result["models"]
        for item in items:
            v, t = item["validation"], item["test"]
            lines.append(f"| {item['model']} | {', '.join(item['features']) or 'nenhum'} | {item.get('alpha', '—')} | "
                         f"{v['macro_f1']:.3f} | {t['accuracy']:.3f} | {t['macro_precision']:.3f} | "
                         f"{t['macro_recall']:.3f} | {t['macro_f1']:.3f} | {t['weighted_f1']:.3f} | {t['n']} |")
        selected = next(item for item in result["models"] if item["model"] == result["selected_text_model"])
        lines += ["", f"Selecionado pela validação: **{result['selected_text_model']}**. "
                  f"Diferença absoluta no teste contra classe majoritária: {result['test_delta_vs_majority']}. "
                  f"Recursos adicionais (valor e tempo) mudaram o F1 macro em "
                  f"{result['extra_features_validation_delta_macro_f1']:+.3f} na validação e "
                  f"{result['extra_features_test_delta_macro_f1']:+.3f} no teste; não foram usados na seleção principal.", "",
                  "Resultados por categoria do modelo selecionado:", "",
                  "| Categoria | Suporte | Precisão | Recall | F1 |", "|---|---:|---:|---:|---:|"]
        for c, m in selected["test"]["per_class"].items():
            lines.append(f"| {c} | {m['support']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |")
        lines += ["", f"Distribuição verdadeira: {selected['test']['true_distribution']}. "
                  f"Prevista: {selected['test']['predicted_distribution']}.", "",
                  "Matriz de confusão do selecionado (linhas = verdade, colunas = previsão):", "",
                  "| Verdade / previsão | " + " | ".join(report["classes"]) + " |",
                  "|---|" + "---:|" * len(report["classes"])]
        for c, row in zip(report["classes"], selected["test"]["confusion_matrix"]):
            lines.append("| " + c + " | " + " | ".join(map(str, row)) + " |")
        confusions = sorted(((row[k], report["classes"][j], report["classes"][k])
                             for j, row in enumerate(selected["test"]["confusion_matrix"])
                             for k in range(len(row)) if k != j), reverse=True)
        top = "; ".join(f"{truth} → {pred}: {n}" for n, truth, pred in confusions[:5] if n)
        lines += ["", "Confusões mais frequentes: " + (top + "." if top else "nenhuma."), ""]
    lines += ["## Análise de erros", "",
              "Os erros do modelo selecionado em cada teste estão no CSV de erros. "
              "Como cada empresa gera 20 transações com o mesmo nome, erros de uma empresa "
              "tendem a repetir-se; o número efetivo de destinatários no teste B é 75.", ""]
    for scenario, item in report["error_analysis"].items():
        examples = "; ".join(f"{example['destinatario']} ({example['categoria_verdadeira']} → "
                             f"{example['categoria_prevista']})" for example in item["examples"])
        lines += [f"- {scenario}: {item['error_transactions']} transações incorretas em "
                  f"{item['error_companies']} empresas. " +
                  (f"Exemplos: {examples}." if examples else "Sem erros no teste.")]
    lines += [""]
    lines += ["## Comparação com o modelo principal", "",
              report["primary_comparison"], "",
              "## Limitações e próxima etapa", "",
              "Os dados e valores são sintéticos e os rótulos foram herdados do catálogo. "
              "Uma empresa pode originar gastos de finalidades distintas. O cenário de empresas conhecidas "
              "é otimista por compartilhar nomes entre partições; o cenário de empresas desconhecidas "
              "mede apenas generalização dentro desse catálogo. Coletar dados brasileiros rotulados "
              "independentemente e avaliar calibração antes de qualquer uso real. Não implantar este modelo.", "",
              "## Reprodução", "", "```powershell", "python scripts/train_synthetic_expense.py",
              "python -m unittest discover -s tests -v", "```", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--report-prefix", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    rows, provenance = load_data(args.dataset, args.source)
    classes = sorted(provenance["source"]["categories"])
    primary_before = model_hashes(PRIMARY_MODEL)
    experiments = {}
    selected_fits = {}
    errors = []
    for scenario, grouped in (("known_companies", False), ("unseen_companies", True)):
        parts = split_data(rows, args.seed, grouped)
        result, fitted, mistakes = run_experiment(parts, classes, args.seed)
        experiments[scenario] = result
        selected_fits[scenario] = fitted
        errors.extend({"experimento": scenario, **mistake} for mistake in mistakes)
    comparison = ("O modelo principal foi treinado em descrições do Reino Unido, usa rótulos "
                  "numéricos de outro mapeamento, não cobre Saúde e pode abster-se. "
                  "Não existe comparação válida de cinco categorias nos mesmos conjuntos; "
                  "as métricas históricas não são tratadas como melhoria ou piora deste experimento.")
    report = {"natureza": "Experimento em dados sintéticos, sem evidência de desempenho bancário real.",
              "dataset": provenance, "seed": args.seed, "classes": classes,
              "feature_policy": "principal: destinatario apenas; adicional: valor_brl, hora, dia da semana e mês",
              "hyperparameters": {"kinds": KINDS, "alphas": ALPHAS, "optimizer_seed": 42,
                                  "selection": "validation macro_f1, then accuracy; test not used"},
              "dependencies": {"python": platform.python_version(), "numpy": np.__version__,
                               "scikit_learn": None},
              "primary_model_sha256_before": primary_before,
              "primary_comparison": comparison, "experiments": experiments,
              "error_count": dict(sorted(Counter(item["experimento"] for item in errors).items())),
              "error_analysis": {scenario: {"error_transactions": len(mistakes),
                                            "error_companies": len({item["destinatario"] for item in mistakes}),
                                            "examples": distinct_error_examples(mistakes)}
                                 for scenario in experiments
                                 for mistakes in [[item for item in errors if item["experimento"] == scenario]]}}
    # The two selected models are separate artifacts. Neither changes the live API.
    for scenario, fitted in selected_fits.items():
        result = experiments[scenario]
        selected = next(item for item in result["models"] if item["model"] == result["selected_text_model"])
        save_model(args.model_dir / scenario, fitted, classes,
                   {"seed": args.seed, "dataset_sha256": provenance["dataset_sha256"],
                    "dataset_path": provenance["dataset_path"], "features": ["destinatario"],
                    "validation": selected["validation"], "test": selected["test"],
                    "selection": result["selection_metric"], "dependencies": report["dependencies"],
                    "score_note": "uncalibrated softmax score"})
        from src.inference.experimental_synthetic import ExperimentalSyntheticClassifier
        restored = ExperimentalSyntheticClassifier(args.model_dir / scenario)
        example = rows[0]["destinatario"]
        pred, _ = predict_candidate(*fitted, [{"text": example}])
        if restored.predict(example)["categoria"] != pred[0]:
            raise AssertionError("Modelo recarregado produz predição diferente")
    report["primary_model_sha256_after"] = model_hashes(PRIMARY_MODEL)
    if report["primary_model_sha256_after"] != primary_before:
        raise AssertionError("Artefato principal foi alterado")
    prefix = args.report_prefix
    prefix.parent.mkdir(parents=True, exist_ok=True)
    prefix.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    prefix.with_suffix(".md").write_text(markdown_report(report), encoding="utf-8")
    with prefix.with_name(prefix.name + "_metrics.csv").open("w", encoding="utf-8", newline="") as file:
        fields = ["experimento", "modelo", "recursos", "alpha", "selecionado", "particao", "n", "accuracy",
                  "macro_precision", "macro_recall", "macro_f1", "weighted_f1"]
        writer = csv.DictWriter(file, fieldnames=fields); writer.writeheader()
        for scenario, result in experiments.items():
            for item in [result["baseline"]] + result["models"]:
                for part in ("validation", "test"):
                    m = item[part]
                    writer.writerow({"experimento": scenario, "modelo": item["model"],
                                     "recursos": "+".join(item["features"]), "alpha": item.get("alpha", ""),
                                     "selecionado": item["model"] == result["selected_text_model"],
                                     "particao": part, **{key: m[key] for key in
                                         ("n", "accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")}})
    with prefix.with_name(prefix.name + "_errors.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["experimento", "destinatario", "categoria_verdadeira",
                                                 "categoria_prevista", "pontuacao_nao_calibrada"])
        writer.writeheader(); writer.writerows(errors)
    print(json.dumps({"dataset_rows": len(rows), "dataset_sha256": provenance["dataset_sha256"],
                      "selected": {k: {"model": v["selected_text_model"],
                                      "test_macro_f1": next(item["test"]["macro_f1"] for item in v["models"]
                                                            if item["model"] == v["selected_text_model"])}
                                   for k, v in experiments.items()},
                      "report": str(prefix.with_suffix(".md"))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
