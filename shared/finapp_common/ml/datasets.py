"""Preparação versionada de datasets para treinamento do FinApp."""

import csv
import hashlib
import io
import json
import unicodedata

from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation


OUTPUT_FIELDS = [
    "description_norm",
    "amount",
    "tx_date",
    "category",
]

SOURCE_FIELDS = {"destinatario", "valor_brl", "data_hora", "categoria"}
CATEGORY_MAP = {
    "ALIMENTACAO": "ALIMENTACAO",
    "TRANSPORTE": "TRANSPORTE",
    "CASA_SERVIÇOS": "CASA_SERVICOS",
    "LAZER": "LAZER",
    "EDUCACAO": "EDUCACAO",
    "SAUDE": "SAUDE",
    "OUTRAS_DESPESAS": "OUTRAS_DESPESAS",
}


def normalize_description(value):
    return " ".join(
        unicodedata.normalize("NFKC", value).split()
    )


def encode_csv(rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer,
        fieldnames=OUTPUT_FIELDS,
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def build_training_artifacts(
    content,
    source_key,
    allowed_categories,
    seed=42,
):
    """Valida rótulos e cria splits agrupados por destinatário."""

    allowed_categories = set(allowed_categories)
    if not allowed_categories:
        raise ValueError("O catálogo de categorias está vazio.")

    source_sha = hashlib.sha256(content).hexdigest()
    original_categories = Counter()
    records = []

    with io.TextIOWrapper(
        io.BytesIO(content),
        encoding="utf-8-sig",
        newline="",
    ) as stream:
        reader = csv.DictReader(stream)

        fields = reader.fieldnames or []
        if len(fields) != len(SOURCE_FIELDS) or set(fields) != SOURCE_FIELDS:
            raise ValueError(
                f"O CSV deve conter exatamente as colunas: {sorted(SOURCE_FIELDS)}"
            )

        total_rows = 0

        for line_number, row in enumerate(reader, start=2):
            total_rows += 1
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Quantidade de colunas inválida na linha {line_number}.")

            original_category = (
                row.get("categoria") or ""
            ).strip().upper()
            original_categories[original_category] += 1

            description = normalize_description(
                row.get("destinatario") or ""
            )
            category = CATEGORY_MAP.get(original_category)

            if not description:
                raise ValueError(
                    f"Destinatário vazio na linha {line_number}."
                )

            if category is None or category not in allowed_categories:
                raise ValueError(
                    f"Categoria sem mapeamento ativo na linha {line_number}: "
                    f"{original_category}"
                )

            try:
                amount = Decimal(
                    (row.get("valor_brl") or "").strip()
                )
                amount_rounded = amount.quantize(
                    Decimal("0.01")
                )
            except (InvalidOperation, ValueError):
                raise ValueError(
                    f"Valor inválido na linha {line_number}."
                ) from None

            if not amount.is_finite() or amount != amount_rounded:
                raise ValueError(
                    f"Valor financeiro inválido na linha {line_number}."
                )

            if abs(amount) >= Decimal("1000000000000"):
                raise ValueError(
                    f"Valor excede NUMERIC(14,2) na linha {line_number}."
                )

            try:
                tx_date = datetime.fromisoformat(
                    (row.get("data_hora") or "").strip()
                    .replace("Z", "+00:00")
                ).date()
            except ValueError:
                raise ValueError(
                    f"Data inválida na linha {line_number}."
                ) from None

            records.append({
                "description_norm": description,
                "amount": format(amount, ".2f"),
                "tx_date": tx_date.isoformat(),
                "category": category,
                "_group": description.casefold(),
            })

    if not records:
        raise ValueError("Nenhuma transação rotulada disponível.")

    # Um mesmo destinatário não pode aparecer em classes diferentes.
    group_labels = defaultdict(set)

    for row in records:
        group_labels[row["_group"]].add(row["category"])

    conflicts = {
        group: labels
        for group, labels in group_labels.items()
        if len(labels) > 1
    }

    if conflicts:
        examples = list(conflicts.items())[:5]
        raise ValueError(
            "Destinatários com categorias conflitantes: "
            f"{examples}"
        )

    groups_by_category = defaultdict(list)

    for group, labels in group_labels.items():
        category = next(iter(labels))
        groups_by_category[category].append(group)

    group_to_split = {}
    train_only_categories = []

    # Divide por destinatário, preservando todos os seus registros
    # no mesmo conjunto.
    for category, groups in groups_by_category.items():
        ordered = sorted(
            groups,
            key=lambda group: hashlib.sha256(
                f"{seed}:{category}:{group}".encode()
            ).hexdigest(),
        )

        n = len(ordered)

        # Categorias com menos de 3 destinatários ficam somente
        # no treinamento, sem avaliação independente.
        if n < 3:
            train_only_categories.append(category)
            for group in ordered:
                group_to_split[group] = "train"
            continue

        n_train = max(1, int(n * 0.70))
        n_validation = max(1, int(n * 0.15))

        if n_train + n_validation >= n:
            n_train = n - 2
            n_validation = 1

        for group in ordered[:n_train]:
            group_to_split[group] = "train"

        for group in ordered[
            n_train:n_train + n_validation
        ]:
            group_to_split[group] = "validation"

        for group in ordered[n_train + n_validation:]:
            group_to_split[group] = "test"

    splits = {
        "train": [],
        "validation": [],
        "test": [],
    }

    for row in records:
        split = group_to_split[row["_group"]]
        splits[split].append({
            field: row[field]
            for field in OUTPUT_FIELDS
        })

    if not splits["train"] or not splits["validation"] or not splits["test"]:
        raise ValueError(
            "Não foi possível gerar os três conjuntos de dados."
        )

    category_counts = {
        split: dict(sorted(Counter(
            row["category"] for row in rows
        ).items()))
        for split, rows in splits.items()
    }

    group_counts = {
        category: len(groups)
        for category, groups in sorted(groups_by_category.items())
    }

    version_input = json.dumps({
        "source_sha256": source_sha,
        "category_mapping": CATEGORY_MAP,
        "categories": sorted(allowed_categories),
        "seed": seed,
        "split": [0.70, 0.15, 0.15],
    }, sort_keys=True).encode()

    version_hash = hashlib.sha256(
        version_input
    ).hexdigest()[:12]

    dataset_version = f"v3-{version_hash}"

    artifacts = {
        f"{split}.csv": encode_csv(rows)
        for split, rows in splits.items()
    }

    manifest = {
        "dataset_name": "tx_synth_v3",
        "dataset_version": dataset_version,
        "source_type": "synthetic",
        "source_key": source_key,
        "source_sha256": source_sha,
        "total_source_rows": total_rows,
        "labeled_rows": len(records),
        "excluded_rows": total_rows - len(records),
        "category_mapping": CATEGORY_MAP,
        "original_category_counts": dict(
            sorted(original_categories.items())
        ),
        "category_counts": category_counts,
        "unique_recipients_by_category": group_counts,
        "train_only_categories": sorted(train_only_categories),
        "split_method": "grouped_by_recipient",
        "split_ratios": {
            "train": 0.70,
            "validation": 0.15,
            "test": 0.15,
        },
        "random_seed": seed,
        "feature_columns": [
            "description_norm",
            "amount",
            "tx_date",
        ],
        "target_column": "category",
        "output_sha256": {
            name: hashlib.sha256(body).hexdigest()
            for name, body in artifacts.items()
        },
    }

    artifacts["manifest.json"] = json.dumps(
        manifest,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    return artifacts, manifest
