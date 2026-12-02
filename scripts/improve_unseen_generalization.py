"""Stage 2: grouped, repeated evaluation without any temporal predictors.

Exploratory text selection uses only grouped validation partitions. Final A/B
comparison shares every split and text hyperparameter; B alone adds a train-
fitted log-amount feature. No timestamp is read into the modeling records.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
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
import time
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from generate_synthetic_transactions import FIELDS, read_merchants
from run_benchmark import Linear
from train_synthetic_expense import classification_metrics, clean_text, model_hashes, split_data

DATASET = ROOT / "data" / "synthetic" / "transacoes_bancarias_10000.csv"
SOURCE = ROOT / "output" / "extrato_500_empresas_rascunho.csv"
PREVIOUS = ROOT / "reports" / "synthetic_expense_experiment.json"
REPORT_DIR = ROOT / "reports"
MODEL_DIR = ROOT / "models" / "unseen_generalization_stage2"
PRIMARY = ROOT / "models" / "bank_transactions_v1"
SEEDS = (101, 211, 307, 401, 503)
FEATURES_A = ("destinatario",)
FEATURES_B = ("destinatario", "valor_brl")
FEATURE_SETS = {"A": FEATURES_A, "B": FEATURES_B}
CONFIGS = (
    {"name": "word_1", "kind": "word", "word_ngrams": (1,), "char_ngrams": (), "normalization": "basic", "alpha": .001},
    {"name": "word_1_2", "kind": "word", "word_ngrams": (1, 2), "char_ngrams": (), "normalization": "basic", "alpha": .001},
    {"name": "char_2_4", "kind": "char", "word_ngrams": (), "char_ngrams": (2, 3, 4), "normalization": "basic", "alpha": .001},
    {"name": "char_3_5", "kind": "char", "word_ngrams": (), "char_ngrams": (3, 4, 5), "normalization": "basic", "alpha": .001},
    {"name": "combined_1_2_2_4", "kind": "combined", "word_ngrams": (1, 2), "char_ngrams": (2, 3, 4), "normalization": "basic", "alpha": .001},
    {"name": "combined_1_2_3_5_norm", "kind": "combined", "word_ngrams": (1, 2), "char_ngrams": (3, 4, 5), "normalization": "commercial", "alpha": .001},
    {"name": "char_3_5_norm_reg", "kind": "char", "word_ngrams": (), "char_ngrams": (3, 4, 5), "normalization": "commercial", "alpha": .1},
    {"name": "combined_1_2_3_5_norm_reg", "kind": "combined", "word_ngrams": (1, 2), "char_ngrams": (3, 4, 5), "normalization": "commercial", "alpha": .1},
)
METRIC_KEYS = ("macro_f1", "accuracy", "macro_precision", "macro_recall", "weighted_f1")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_dataset(path: Path = DATASET, source_path: Path = SOURCE, expected_count: int = 10000):
    """Retain only the explicit modeling fields; ignore data_hora entirely."""
    merchants, source = read_merchants(source_path)
    mapping = dict(merchants)
    with path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, delimiter=",")
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Esquema do dataset diferente do esperado")
        original = list(reader)
    if len(original) != expected_count:
        raise ValueError("Quantidade de transações diferente do esperado")
    rows = []
    for number, item in enumerate(original, 2):
        if None in item or any(item.get(field) is None or not item[field].strip()
                               for field in ("destinatario", "valor_brl", "categoria")):
            raise ValueError(f"Linha {number}: campo vazio ou coluna adicional")
        name, label = item["destinatario"], item["categoria"]
        if mapping.get(name) != label:
            raise ValueError(f"Linha {number}: destinatário ou categoria inválido")
        try:
            amount = Decimal(item["valor_brl"])
        except InvalidOperation as exc:
            raise ValueError(f"Linha {number}: valor inválido") from exc
        if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent != -2:
            raise ValueError(f"Linha {number}: valor precisa ser positivo com duas casas")
        # Intentionally no timestamp key, parsing, sorting, or temporal transform.
        rows.append({"destinatario": name, "valor_brl": float(amount), "categoria": label})
    counts = Counter(row["categoria"] for row in rows)
    groups = {row["destinatario"] for row in rows}
    if set(counts) != set(source["categories"]) or len(groups) != source["unique_companies"]:
        raise ValueError("Cobertura de empresas ou categorias incorreta")
    if expected_count == 10000 and (len(groups) != 500 or set(counts.values()) != {2000}):
        raise ValueError("O dataset esperado tem 500 empresas e 2.000 transações por classe")
    info = {"path": str(path.resolve()), "sha256": sha256(path), "rows": len(rows),
            "companies": len(groups), "categories": dict(sorted(counts.items())),
            "source_sha256": source["sha256"]}
    return rows, info


def normalize_name(name: str, classes: list[str], mode: str) -> str:
    text = clean_text(name, classes).casefold()
    if mode == "basic":
        return " ".join(text.split())
    if mode != "commercial":
        raise ValueError("Normalização desconhecida")
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    # Generic legal endings only; never append or infer a target label.
    words = text.split()
    while words and words[-1] in {"ltda", "me", "eireli"}:
        words.pop()
    return " ".join(words)


def tokens_for(text: str, config: dict) -> list[str]:
    result = []
    words = re.findall(r"\w+", text, flags=re.UNICODE)
    for n in config["word_ngrams"]:
        result.extend("w:" + "_".join(words[i:i+n]) for i in range(max(0, len(words) - n + 1)))
    for n in config["char_ngrams"]:
        result.extend("c:" + text[i:i+n] for i in range(max(0, len(text) - n + 1)))
    return result


class TextVectorizer:
    def __init__(self, config: dict, classes: list[str]):
        self.config = dict(config)
        self.classes = list(classes)
        self.vocab = {}
        self.idf = np.empty(0, dtype=np.float32)

    def _tokens(self, row: dict) -> list[str]:
        if set(row) - {"destinatario", "valor_brl", "categoria"}:
            raise ValueError("Registro contém campo não permitido")
        return tokens_for(normalize_name(row["destinatario"], self.classes,
                                         self.config["normalization"]), self.config)

    def fit(self, train: list[dict]):
        df = Counter()
        for row in train:
            df.update(set(self._tokens(row)))
        ranked = sorted(df, key=lambda token: (-df[token], token))[:6000]
        self.vocab = {token: i for i, token in enumerate(ranked)}
        self.idf = np.array([math.log((1 + len(train)) / (1 + df[token])) + 1 for token in ranked], dtype=np.float32)
        return self

    def transform(self, rows: list[dict]):
        result = []
        for row in rows:
            counts = Counter(self.vocab[token] for token in self._tokens(row) if token in self.vocab)
            indices = np.fromiter(counts.keys(), dtype=np.int32)
            values = np.fromiter(counts.values(), dtype=np.float32) * self.idf[indices]
            norm = np.linalg.norm(values)
            if norm:
                values /= norm
            result.append((indices, values))
        return result


def amount_scaler(train: list[dict]) -> dict:
    values = [math.log1p(row["valor_brl"]) for row in train]
    mean = statistics.mean(values)
    std = statistics.pstdev(values) or 1.0
    return {"transform": "log1p_zscore_clip3", "mean": mean, "std": std,
            "fit_rows": len(train)}


def add_amount(x, rows: list[dict], scaler: dict, index: int):
    result = []
    for (indices, values), row in zip(x, rows):
        z = (math.log1p(row["valor_brl"]) - scaler["mean"]) / scaler["std"]
        z = max(-3.0, min(3.0, z))
        result.append((np.append(indices, index).astype(np.int32),
                       np.append(values, np.float32(z)).astype(np.float32)))
    return result


def fit_model(train: list[dict], classes: list[str], config: dict, variant: str,
              vectorizer: TextVectorizer | None = None):
    if variant not in FEATURE_SETS:
        raise ValueError("Variante desconhecida")
    vec = vectorizer or TextVectorizer(config, classes).fit(train)
    x = vec.transform(train)
    scaler = amount_scaler(train) if variant == "B" else None
    if scaler:
        x = add_amount(x, train, scaler, len(vec.vocab))
    model = Linear("logistic", config["alpha"], classes=classes)
    started = time.perf_counter()
    model.fit(x, [row["categoria"] for row in train], len(vec.vocab) + (variant == "B"))
    seconds = time.perf_counter() - started
    return model, vec, scaler, seconds


def predict(model, vec: TextVectorizer, scaler, rows: list[dict]):
    started = time.perf_counter()
    x = vec.transform(rows)
    if scaler is not None:
        x = add_amount(x, rows, scaler, len(vec.vocab))
    predictions, scores = model.predict(x)
    seconds = time.perf_counter() - started
    return predictions.tolist(), scores.tolist(), seconds / len(rows)


def deterministic_npz(path: Path, arrays: dict):
    with ZipFile(path, "w") as archive:
        for key, array in arrays.items():
            buffer = BytesIO(); np.save(buffer, array, allow_pickle=False)
            entry = ZipInfo(f"{key}.npy", date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            archive.writestr(entry, buffer.getvalue())


def save_pipeline(path: Path, fitted: tuple, classes: list[str], config: dict,
                  variant: str, seed: int, dataset_hash: str):
    model, vec, scaler, _ = fitted
    path.mkdir(parents=True, exist_ok=True)
    deterministic_npz(path / "weights.npz", {"w": model.w, "b": model.b, "idf": vec.idf})
    metadata = {"stage": 2, "variant": variant, "features": list(FEATURE_SETS[variant]),
                "config": config, "classes": classes, "vocab": vec.vocab, "scaler": scaler,
                "seed": seed, "dataset_sha256": dataset_hash,
                "score_note": "softmax ranking score, not calibrated probability"}
    (path / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def summary(values: list[float]) -> dict:
    return {"mean": statistics.mean(values), "std": statistics.pstdev(values), "values": values}


def explore(parts_by_seed: dict[int, dict], classes: list[str]):
    records = []
    for seed, parts in parts_by_seed.items():
        print(f"Exploração textual: seed {seed}", flush=True)
        train, val = parts["train"], parts["validation"]
        true = [row["categoria"] for row in val]
        for config in CONFIGS:
            fitted = fit_model(train, classes, config, "A")
            pred, _, latency = predict(*fitted[:3], val)
            records.append({"seed": seed, "config": config["name"],
                            "validation": classification_metrics(true, pred, classes),
                            "train_seconds": fitted[3], "validation_inference_seconds_per_row": latency})
    ranking = []
    for config in CONFIGS:
        subset = [item for item in records if item["config"] == config["name"]]
        ranking.append({"config": config, "validation_macro_f1": summary(
            [item["validation"]["macro_f1"] for item in subset]),
            "validation_accuracy": summary([item["validation"]["accuracy"] for item in subset])})
    chosen = max(ranking, key=lambda x: (x["validation_macro_f1"]["mean"],
                                         x["validation_accuracy"]["mean"],
                                         -next(i for i, c in enumerate(CONFIGS) if c["name"] == x["config"]["name"])))
    return records, ranking, chosen["config"]


def alter_name(name: str, style: str) -> str:
    if style == "uppercase":
        return name.upper()
    if style == "accents_punctuation":
        text = "".join(ch for ch in unicodedata.normalize("NFKD", name) if not unicodedata.combining(ch))
        return re.sub(r"[^A-Za-z0-9]+", " ", text).strip()
    if style == "abbreviated":
        return " ".join(word[:max(2, len(word)//2)] for word in name.split())
    if style == "statement_wrapper":
        return "PAG*" + name + " BR"
    if style == "spacing":
        return "  /  ".join(name.split())
    if style == "controlled_noise":
        return name[:-1] + ("X" if name[-1:].casefold() != "x" else "Z") if name else name
    raise ValueError("Transformação desconhecida")


def altered_rows(rows: list[dict], style: str) -> list[dict]:
    # Original group identity and assigned label are unchanged; only name text differs.
    return [{**row, "destinatario": alter_name(row["destinatario"], style)} for row in rows]


def bootstrap_group_delta(rows: list[dict], a: list[str], b: list[str], classes: list[str],
                          seed: int, repetitions: int = 200) -> dict:
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        groups[row["destinatario"]].append(index)
    names = sorted(groups)
    rng = random.Random(seed + 10000)
    differences = []
    for _ in range(repetitions):
        selected = [index for _ in names for index in groups[rng.choice(names)]]
        truth = [rows[i]["categoria"] for i in selected]
        am = classification_metrics(truth, [a[i] for i in selected], classes)["macro_f1"]
        bm = classification_metrics(truth, [b[i] for i in selected], classes)["macro_f1"]
        differences.append(bm - am)
    differences.sort()
    return {"low_2_5_percent": differences[int(.025 * repetitions)],
            "high_97_5_percent": differences[min(repetitions - 1, int(.975 * repetitions))],
            "repetitions": repetitions, "unit": "destinatario", "groups": len(names)}


def quality_audit(rows: list[dict], classes: list[str]):
    by_company = defaultdict(list)
    for row in rows:
        by_company[row["destinatario"]].append(row)
    normalized = defaultdict(set)
    for name in by_company:
        normalized[normalize_name(name, classes, "commercial")].add(name)
    amounts = {label: [row["valor_brl"] for row in rows if row["categoria"] == label]
               for label in classes}
    return {"fixed_category_per_company": all(len({row["categoria"] for row in group}) == 1
                                               for group in by_company.values()),
            "transactions_per_company": dict(sorted(Counter(map(len, by_company.values())).items())),
            "names_with_literal_category_removed": sorted(name for name in by_company
                                                            if clean_text(name, classes) != name),
            "normalized_name_collisions": [sorted(group) for group in normalized.values() if len(group) > 1],
            "amount_by_category": {label: {"median": statistics.median(values),
                                           "mean": statistics.mean(values)}
                                   for label, values in amounts.items()},
            "commercial_information": "No independent verified merchant-activity field is available; none was used."}


def final_comparison(parts_by_seed: dict[int, dict], classes: list[str], config: dict,
                     dataset_hash: str, model_dir: Path):
    evaluations = []
    error_rows = []
    robustness = []
    for seed, parts in parts_by_seed.items():
        print(f"Comparação pareada: seed {seed}", flush=True)
        train, val, test = (parts[key] for key in ("train", "validation", "test"))
        vec = TextVectorizer(config, classes).fit(train)
        a_fit = fit_model(train, classes, config, "A", vec)
        b_fit = fit_model(train, classes, config, "B", vec)
        models = {"A": a_fit, "B": b_fit}
        selected = {}
        predictions = {}
        scores = {}
        for variant, fitted in models.items():
            validation_pred, _, validation_latency = predict(*fitted[:3], val)
            test_pred, test_scores, test_latency = predict(*fitted[:3], test)
            predictions[variant] = test_pred
            scores[variant] = test_scores
            selected[variant] = {"features": list(FEATURE_SETS[variant]),
                                 "validation": classification_metrics(
                                     [row["categoria"] for row in val], validation_pred, classes),
                                 "test": classification_metrics(
                                     [row["categoria"] for row in test], test_pred, classes),
                                 "train_seconds": fitted[3],
                                 "validation_inference_seconds_per_row": validation_latency,
                                 "test_inference_seconds_per_row": test_latency,
                                 "amount_scaler": fitted[2]}
            path = model_dir / f"seed_{seed}" / variant
            save_pipeline(path, fitted, classes, config, variant, seed, dataset_hash)
            from src.inference.unseen_generalization_stage2 import Stage2Classifier
            restored = Stage2Classifier(path)
            sample = test[0]
            answer = restored.predict(sample["destinatario"],
                                      sample["valor_brl"] if variant == "B" else None)
            if answer["categoria"] != test_pred[0]:
                raise AssertionError("Artefato recarregado divergiu da predição original")
        y = [row["categoria"] for row in test]
        a, b = predictions["A"], predictions["B"]
        by_name = defaultdict(list)
        for index, row in enumerate(test):
            by_name[row["destinatario"]].append(index)
        for name, indices in sorted(by_name.items()):
            a_errors = sum(a[i] != y[i] for i in indices)
            b_errors = sum(b[i] != y[i] for i in indices)
            if a_errors or b_errors:
                error_rows.append({"seed": seed, "destinatario": name, "categoria_verdadeira": y[indices[0]],
                                   "transacoes": len(indices), "erros_A": a_errors, "erros_B": b_errors,
                                   "predicao_A_mais_comum": Counter(a[i] for i in indices).most_common(1)[0][0],
                                   "predicao_B_mais_comum": Counter(b[i] for i in indices).most_common(1)[0][0],
                                   "melhoras_B": sum(a[i] != y[i] and b[i] == y[i] for i in indices),
                                   "pioras_B": sum(a[i] == y[i] and b[i] != y[i] for i in indices)})
        baseline_class = min(classes)  # balanced training labels; deterministic tie.
        baseline_pred = [baseline_class] * len(test)
        evaluation = {"seed": seed, "sizes": {part: len(items) for part, items in parts.items()},
                      "company_counts": {part: len({row["destinatario"] for row in items})
                                         for part, items in parts.items()},
                      "category_counts": {part: dict(sorted(Counter(row["categoria"] for row in items).items()))
                                          for part, items in parts.items()},
                      "majority_baseline": classification_metrics(y, baseline_pred, classes),
                      "models": selected, "different_predictions": sum(x != z for x, z in zip(a, b)),
                      "B_corrects_A": sum(x != truth and z == truth for x, z, truth in zip(a, b, y)),
                      "B_breaks_A": sum(x == truth and z != truth for x, z, truth in zip(a, b, y)),
                      "delta_macro_f1_B_minus_A": selected["B"]["test"]["macro_f1"] - selected["A"]["test"]["macro_f1"],
                      "group_bootstrap_delta_95pct": bootstrap_group_delta(test, a, b, classes, seed)}
        evaluations.append(evaluation)
        for style in ("uppercase", "accents_punctuation", "abbreviated",
                      "statement_wrapper", "spacing", "controlled_noise"):
            changed = altered_rows(test, style)
            if any(original["categoria"] != altered["categoria"] for original, altered in zip(test, changed)):
                raise AssertionError("Transformação de texto alterou categoria")
            for variant, fitted in models.items():
                pred, _, _ = predict(*fitted[:3], changed)
                robustness.append({"seed": seed, "variant": variant, "transformation": style,
                                   "macro_f1": classification_metrics(y, pred, classes)["macro_f1"]})
    return evaluations, error_rows, robustness


def aggregate(evaluations: list[dict]) -> dict:
    result = {}
    for variant in FEATURE_SETS:
        result[variant] = {metric: summary([item["models"][variant]["test"][metric]
                                              for item in evaluations]) for metric in METRIC_KEYS}
        result[variant]["train_seconds"] = summary([item["models"][variant]["train_seconds"]
                                                      for item in evaluations])
        result[variant]["inference_ms_per_row"] = summary([
            item["models"][variant]["test_inference_seconds_per_row"] * 1000 for item in evaluations])
        result[variant]["per_class"] = {label: {metric: summary([
            item["models"][variant]["test"]["per_class"][label][metric] for item in evaluations])
            for metric in ("precision", "recall", "f1")} for label in evaluations[0]["models"][variant]["test"]["class_order"]}
    result["paired_delta_macro_f1"] = summary([item["delta_macro_f1_B_minus_A"] for item in evaluations])
    result["different_predictions"] = sum(item["different_predictions"] for item in evaluations)
    result["B_corrects_A"] = sum(item["B_corrects_A"] for item in evaluations)
    result["B_breaks_A"] = sum(item["B_breaks_A"] for item in evaluations)
    return result


def markdown_report(report: dict) -> str:
    a = report["aggregate"]["A"]
    b = report["aggregate"]["B"]
    previous = report["previous_evaluation"]
    lines = ["# Etapa 2 — generalização para empresas desconhecidas", "",
             "## Protocolo e origem", "",
             f"Dataset sintético imutável: `{report['dataset']['path']}`; SHA-256 "
             f"`{report['dataset']['sha256']}`. São 10.000 transações, 500 empresas, "
             "cinco categorias equilibradas e 20 transações por empresa. Os rótulos "
             "são associações artificiais fixas por destinatário.", "",
             f"Sementes: {report['seeds']}. Cada divisão usa 350 empresas para treino, "
             "75 para validação e 75 para teste, com 70/15/15 empresas por categoria. "
             "Nenhum destinatário cruza partições. As cinco divisões se sobrepõem; "
             "médias e desvios-padrão são descritivos, sem tratar as 20 transações "
             "da empresa como observações independentes.", "",
             "Atributos explicitamente permitidos: A = `destinatario`; B = "
             "`destinatario` e `valor_brl`. Datas e horários não entram no registro "
             "de modelagem, na partição, na normalização, no ajuste ou na seleção. "
             "O valor usa log1p, padronização pela média e desvio do treino, "
             "e corte em [-3, 3]. O mesmo vocabulário TF-IDF, classificador SGD "
             "multinomial, regularização e divisões são usados em A e B.", "",
             "## Linha de base anterior", "",
             f"Na avaliação anterior da seed 42, o modelo de caracteres obteve F1 macro "
             f"{previous['text_macro_f1']:.3f}, acurácia {previous['text_accuracy']:.3f}, "
             f"precisão macro {previous['text_macro_precision']:.3f} e recall macro "
             f"{previous['text_macro_recall']:.3f}. Havia 350/75/75 empresas e "
             f"{previous['errors']} erros em 38 destinatários. A variante antiga "
             f"com valor e tempo teve F1 macro {previous['amount_time_macro_f1']:.3f}; "
             "continha recursos temporais e foi excluída desta etapa. A avaliação "
             "anterior já orientou a escolha de famílias textuais; os testes atuais "
             "não são uma validação externa independente.", "",
             "## Auditoria de dados e vazamento", "",
             f"Categoria fixa por empresa: {report['quality']['fixed_category_per_company']}. "
             f"Nomes que contêm literalmente uma categoria: "
             f"{len(report['quality']['names_with_literal_category_removed'])}; esse termo "
             "é retirado apenas do texto preditivo. Colisões após normalização comercial: "
             f"{len(report['quality']['normalized_name_collisions'])}. A geração anterior "
             "registrou zero duplicatas integrais. Marcas aparentadas podem continuar "
             "correlacionadas entre grupos; não foram tratadas como empresas idênticas "
             "sem evidência independente.", "",
             "Medianas de valor por categoria (R$): " + ", ".join(
                 f"{label} {item['median']:.2f}" for label, item in
                 report["quality"]["amount_by_category"].items()) +
             ". Essas faixas são artificiais e podem favorecer B.", "",
             "Não há campo independente e verificado de atividade comercial; "
             "nenhum dado comercial foi incorporado. Um baseline de regras lexicais "
             "não foi adotado, pois criar regras a partir dos rótulos deste catálogo "
             "introduziria conhecimento do alvo na avaliação.", "",
             "## Busca textual exploratória", "",
             "Somente `destinatario` foi usado. A seleção considera a média do F1 macro "
             "nas cinco validações agrupadas; nenhuma métrica de teste participa da escolha. "
             "Normalização comercial remove acentos, pontuação e sufixos jurídicos "
             "genéricos; nomes originais e grupos são preservados.", "",
             "| Configuração | Representação | Normalização | alpha | F1 macro val. médio | DP |",
             "|---|---|---|---:|---:|---:|"]
    for item in report["exploration"]["ranking"]:
        c, m = item["config"], item["validation_macro_f1"]
        lines.append(f"| {c['name']} | {c['kind']} | {c['normalization']} | {c['alpha']} | "
                     f"{m['mean']:.3f} | {m['std']:.3f} |")
    lines += ["", f"Configuração textual selecionada: **{report['selected_config']['name']}**. "
              f"F1 macro médio de validação "
              f"{report['exploration']['selected_validation_macro_f1']['mean']:.3f}. "
              f"O baseline de classe majoritária obteve F1 macro médio de teste "
              f"{report['majority_macro_f1_mean']:.3f}.", "",
              "## Comparação final pareada", "",
              "| Métrica | A: destinatário | B: destinatário + valor | B − A |",
              "|---|---:|---:|---:|"]
    for label, key in (("F1 macro médio", "macro_f1"), ("DP do F1 macro", "macro_f1_std"),
                       ("Acurácia média", "accuracy"), ("Precisão macro média", "macro_precision"),
                       ("Recall macro médio", "macro_recall"), ("F1 ponderado médio", "weighted_f1"),
                       ("Treino médio (s)", "train_seconds"), ("Inferência média (ms/linha)", "inference_ms_per_row")):
        if key == "macro_f1_std":
            av = a["macro_f1"]["std"]; bv = b["macro_f1"]["std"]
        else:
            av = a[key]["mean"]; bv = b[key]["mean"]
        lines.append(f"| {label} | {av:.4f} | {bv:.4f} | {bv-av:+.4f} |")
    delta = report["aggregate"]["paired_delta_macro_f1"]
    lines += ["", "Resultados por divisão:", "",
              "| Seed | F1 macro A | F1 macro B | Diferença | Previsões diferentes | B corrige A | B piora A |",
              "|---:|---:|---:|---:|---:|---:|---:|"]
    for item in report["final_splits"]:
        lines.append(f"| {item['seed']} | {item['models']['A']['test']['macro_f1']:.3f} | "
                     f"{item['models']['B']['test']['macro_f1']:.3f} | "
                     f"{item['delta_macro_f1_B_minus_A']:+.3f} | {item['different_predictions']} | "
                     f"{item['B_corrects_A']} | {item['B_breaks_A']} |")
    lines += ["", f"Diferença pareada média de F1 macro B − A: {delta['mean']:+.4f}; "
              f"DP {delta['std']:.4f}. Total de previsões diferentes nas cinco "
              f"avaliações: {report['aggregate']['different_predictions']}. "
              "Cada intervalo de reamostragem por seed usa destinatários inteiros "
              "como unidade; são intervalos descritivos, não inferência sobre bancos reais.", "",
              "| Seed | IC descritivo 95% da diferença B − A, por empresa |",
              "|---:|---:|"]
    for item in report["final_splits"]:
        interval = item["group_bootstrap_delta_95pct"]
        lines.append(f"| {item['seed']} | [{interval['low_2_5_percent']:+.3f}, "
                     f"{interval['high_97_5_percent']:+.3f}] |")
    lines += ["", "## Resultados por categoria e matrizes de confusão", "",
              "Médias de precisão, recall e F1 nos cinco testes:", "",
              "| Categoria | Precisão A | Recall A | F1 A | Precisão B | Recall B | F1 B |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for label in report["classes"]:
        left = a["per_class"][label]; right = b["per_class"][label]
        lines.append(f"| {label} | {left['precision']['mean']:.3f} | {left['recall']['mean']:.3f} | "
                     f"{left['f1']['mean']:.3f} | {right['precision']['mean']:.3f} | "
                     f"{right['recall']['mean']:.3f} | {right['f1']['mean']:.3f} |")
    lines += ["", "Matrizes de confusão por seed e variante, com linhas verdadeiras e colunas "
              "previstas na ordem " + ", ".join(report["classes"]) + ":", ""]
    for item in report["final_splits"]:
        lines.append(f"- Seed {item['seed']}: A = `{item['models']['A']['test']['confusion_matrix']}`; "
                     f"B = `{item['models']['B']['test']['confusion_matrix']}`.")
    lines += ["", "## Erros e robustez", "",
              f"O CSV de erros resume destinatários com ao menos uma previsão incorreta. "
              f"Nas cinco divisões, B corrigiu {report['aggregate']['B_corrects_A']} "
              f"transações que A errou e piorou {report['aggregate']['B_breaks_A']} "
              "que A acertou. Isso não equivale a observações independentes: cada "
              "empresa possui 20 transações.", "",
              "Erros por categoria verdadeira nas cinco divisões: " + "; ".join(
                  f"{label}: A {counts['A']}, B {counts['B']}" for label, counts in
                  report["errors_by_category"].items()) + ".", "",
              "Empresas com mais erros no conjunto de divisões: " + "; ".join(
                  f"{item['destinatario']} ({item['categoria']}, A {item['erros_A']}, B {item['erros_B']})"
                  for item in report["top_errors"][:8]) + ".", "",
              "Robustez textual: médias de F1 macro por transformação, mantendo "
              "categoria e grupo de origem:", "",
              "| Transformação | A | B |", "|---|---:|---:|"]
    for style, values in report["robustness_summary"].items():
        lines.append(f"| {style} | {values['A']:.3f} | {values['B']:.3f} |")
    lines += ["", "## Conclusão e limites", "",
              report["conclusion"], "",
              "O conjunto sintético fixa um rótulo por empresa e gera valores com "
              "faixas relacionadas à categoria; o desempenho mede essas regras "
              "artificiais. Os destinatários das cinco divisões se repetem entre "
              "avaliações. O modelo principal e sua API não foram alterados. "
              "A próxima etapa com maior potencial é coletar transações brasileiras "
              "autorizadas e rotuladas de forma independente, incluindo finalidade "
              "da compra. Não implantar estes artefatos com base neste experimento.", "",
              "## Reprodução", "", "```powershell",
              "python scripts/improve_unseen_generalization.py",
              "python -m unittest discover -s tests -q", "```", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--previous", type=Path, default=PREVIOUS)
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    args = parser.parse_args(argv)
    if len(set(args.seeds)) < 5:
        raise ValueError("São necessárias pelo menos cinco sementes distintas")
    rows, dataset = load_dataset(args.dataset, args.source)
    original = json.loads(args.previous.read_text(encoding="utf-8"))
    if original["dataset"]["dataset_sha256"] != dataset["sha256"]:
        raise ValueError("A avaliação anterior usa outro hash de dataset")
    prior_run = original["experiments"]["unseen_companies"]
    prior_selected = next(item for item in prior_run["models"] if item["model"] == prior_run["selected_text_model"])
    prior_temporal = next(item for item in prior_run["models"] if item.get("additional_features_experiment"))
    previous = {"seed": original["seed"], "text_model": prior_run["selected_text_model"],
                "text_macro_f1": prior_selected["test"]["macro_f1"],
                "text_accuracy": prior_selected["test"]["accuracy"],
                "text_macro_precision": prior_selected["test"]["macro_precision"],
                "text_macro_recall": prior_selected["test"]["macro_recall"],
                "text_per_class": prior_selected["test"]["per_class"],
                "text_confusion_matrix": prior_selected["test"]["confusion_matrix"],
                "text_true_distribution": prior_selected["test"]["true_distribution"],
                "companies_per_partition": prior_run["company_counts"],
                "errors": original["error_count"].get("unseen_companies", 0),
                "amount_time_macro_f1": prior_temporal["test"]["macro_f1"],
                "status": "Previously inspected; used to motivate text families, not a fresh holdout."}
    classes = sorted(dataset["categories"])
    quality = quality_audit(rows, classes)
    parts_by_seed = {seed: split_data(rows, seed, True) for seed in args.seeds}
    before = model_hashes(PRIMARY)
    exploratory, ranking, selected_config = explore(parts_by_seed, classes)
    final_splits, errors, robust = final_comparison(parts_by_seed, classes, selected_config,
                                                      dataset["sha256"], args.model_dir)
    after = model_hashes(PRIMARY)
    if before != after or dataset["sha256"] != sha256(args.dataset):
        raise AssertionError("Modelo principal ou dataset de origem foi alterado")
    aggregated = aggregate(final_splits)
    top = defaultdict(lambda: {"erros_A": 0, "erros_B": 0, "categoria": ""})
    for item in errors:
        entry = top[item["destinatario"]]
        entry["categoria"] = item["categoria_verdadeira"]
        entry["erros_A"] += item["erros_A"]
        entry["erros_B"] += item["erros_B"]
    top_errors = sorted(({"destinatario": name, **entry} for name, entry in top.items()),
                        key=lambda x: (-(x["erros_A"] + x["erros_B"]), x["destinatario"]))
    errors_by_category = {label: {variant: sum(item[f"erros_{variant}"] for item in errors
                                                    if item["categoria_verdadeira"] == label)
                                   for variant in FEATURE_SETS} for label in classes}
    styles = sorted({item["transformation"] for item in robust})
    robustness_summary = {style: {variant: statistics.mean(item["macro_f1"] for item in robust
                                                         if item["transformation"] == style and item["variant"] == variant)
                                  for variant in FEATURE_SETS} for style in styles}
    delta = aggregated["paired_delta_macro_f1"]
    positive = sum(item["delta_macro_f1_B_minus_A"] > 0 for item in final_splits)
    if positive == len(final_splits) and delta["mean"] > 0:
        conclusion = (f"O valor aumentou o F1 macro nas {positive} divisões, com ganho médio "
                     f"de {delta['mean']:+.3f} e DP {delta['std']:.3f}. O ganho observado "
                     "é consistente nestas divisões sintéticas, mas pode refletir faixas "
                     "de valor geradas por categoria; não demonstra generalização bancária real.")
    else:
        conclusion = (f"O valor melhorou {positive} de {len(final_splits)} divisões, com "
                     f"diferença média de F1 macro {delta['mean']:+.3f} e DP {delta['std']:.3f}. "
                     "O ganho não foi consistente; prefira A, somente destinatário, "
                     "como opção mais simples até obter dados independentes.")
    if aggregated["A"]["macro_f1"]["mean"] < .60 and aggregated["B"]["macro_f1"]["mean"] < .60:
        conclusion += " A meta de F1 macro médio 0,60 não foi alcançada."
    report = {"dataset": dataset, "classes": classes, "seeds": args.seeds,
              "features": {key: list(value) for key, value in FEATURE_SETS.items()},
              "temporal_features_used": False, "primary_model_sha256_before": before,
              "primary_model_sha256_after": after, "quality": quality,
              "previous_evaluation": previous,
              "exploration": {"records": exploratory, "ranking": ranking,
                              "selected_validation_macro_f1": next(item["validation_macro_f1"]
                                  for item in ranking if item["config"]["name"] == selected_config["name"])},
              "selected_config": selected_config, "final_splits": final_splits,
              "aggregate": aggregated, "robustness": robust, "robustness_summary": robustness_summary,
              "top_errors": top_errors, "errors_by_category": errors_by_category,
              "majority_macro_f1_mean": statistics.mean(item["majority_baseline"]["macro_f1"]
                                                        for item in final_splits),
              "conclusion": conclusion,
              "dependencies": {"python": platform.python_version(), "numpy": np.__version__,
                               "scikit_learn": None},
              "selection_note": "Selected from grouped validation means only; test metrics computed afterward."}
    args.report_dir.mkdir(parents=True, exist_ok=True)
    (args.report_dir / "unseen_generalization_results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.report_dir / "unseen_generalization_experiment.md").write_text(
        markdown_report(report), encoding="utf-8")
    with (args.report_dir / "unseen_generalization_metrics.csv").open("w", encoding="utf-8", newline="") as file:
        columns = ["stage", "seed", "config", "variant", "partition", "n", *METRIC_KEYS,
                   "train_seconds", "inference_ms_per_row"]
        writer = csv.DictWriter(file, fieldnames=columns); writer.writeheader()
        for item in exploratory:
            metric = item["validation"]
            writer.writerow({"stage": "exploration", "seed": item["seed"], "config": item["config"],
                             "variant": "A", "partition": "validation", "n": metric["n"],
                             **{key: metric[key] for key in METRIC_KEYS},
                             "train_seconds": item["train_seconds"],
                             "inference_ms_per_row": item["validation_inference_seconds_per_row"] * 1000})
        for item in final_splits:
            for variant, model in item["models"].items():
                for partition in ("validation", "test"):
                    metric = model[partition]
                    writer.writerow({"stage": "final", "seed": item["seed"],
                                     "config": selected_config["name"], "variant": variant,
                                     "partition": partition, "n": metric["n"],
                                     **{key: metric[key] for key in METRIC_KEYS},
                                     "train_seconds": model["train_seconds"],
                                     "inference_ms_per_row": model[f"{partition}_inference_seconds_per_row"] * 1000})
    with (args.report_dir / "unseen_generalization_errors.csv").open("w", encoding="utf-8", newline="") as file:
        columns = ["seed", "destinatario", "categoria_verdadeira", "transacoes", "erros_A", "erros_B",
                   "predicao_A_mais_comum", "predicao_B_mais_comum", "melhoras_B", "pioras_B"]
        writer = csv.DictWriter(file, fieldnames=columns); writer.writeheader(); writer.writerows(errors)
    print(json.dumps({"selected": selected_config["name"],
                      "A_macro_f1_mean": aggregated["A"]["macro_f1"]["mean"],
                      "B_macro_f1_mean": aggregated["B"]["macro_f1"]["mean"],
                      "paired_delta": delta, "report": str(args.report_dir / "unseen_generalization_experiment.md")},
                     ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
