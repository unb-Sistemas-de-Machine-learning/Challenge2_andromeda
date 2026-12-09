
from pathlib import Path
from datetime import datetime, timezone
import json
import random
import shutil
import string

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

BASELINE = ROOT / "data/synthetic/transacoes_bancarias_15000.csv"
EXPANDED = ROOT / "data/synthetic/transacoes_bancarias_expandido_10k.csv"
MANIFEST = ROOT / "data/synthetic/transacoes_bancarias_expandido_10k.manifest.json"

SEED = 42
PREFIX = "Estabelecimento"

def main():
    if not BASELINE.exists() or not EXPANDED.exists():
        raise FileNotFoundError("Não encontrei os arquivos CSV esperados.")

    original = pd.read_csv(BASELINE)
    expanded = pd.read_csv(EXPANDED)

    required = {"destinatario", "categoria"}
    if not required.issubset(expanded.columns):
        raise ValueError(f"Colunas ausentes: {required - set(expanded.columns)}")

    original_names = set(original["destinatario"].dropna().astype(str))
    expanded_names = set(expanded["destinatario"].dropna().astype(str))

    synthetic_names = sorted(expanded_names - original_names)

    if len(synthetic_names) != 9300:
        raise ValueError(
            f"Esperava 9300 estabelecimentos artificiais, "
            f"mas encontrei {len(synthetic_names)}. "
            "Interrompendo para evitar alteração incorreta."
        )

    rng = random.Random(SEED)
    alphabet = string.ascii_uppercase + string.digits

    identifiers = set()

    while len(identifiers) < len(synthetic_names):
        identifier = "".join(rng.choices(alphabet, k=8))
        identifiers.add(identifier)

    identifiers = list(identifiers)
    rng.shuffle(identifiers)

    # Cada estabelecimento recebe um nome aleatório,
    # sem qualquer informação sobre sua categoria.
    name_mapping = {
        old_name: f"{PREFIX} {identifier}"
        for old_name, identifier in zip(synthetic_names, identifiers)
    }

    # Backup antes de alterar o dataset original.
    backup = EXPANDED.with_suffix(".csv.bak")
    if not backup.exists():
        shutil.copy2(EXPANDED, backup)

    expanded["destinatario"] = (
        expanded["destinatario"]
        .astype(str)
        .replace(name_mapping)
    )

    # Validações de integridade.
    if expanded["destinatario"].nunique() != 10000:
        raise ValueError("A quantidade final de estabelecimentos não é 10.000.")

    if expanded.isnull().any().any():
        raise ValueError("O dataset contém valores nulos.")

    # Confirma que nenhum estabelecimento possui categorias conflitantes.
    category_counts = expanded.groupby("destinatario")["categoria"].nunique()
    if (category_counts > 1).any():
        raise ValueError("Existem estabelecimentos com categorias conflitantes.")

    expanded.to_csv(EXPANDED, index=False, encoding="utf-8")

    manifest = {}
    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    manifest.update({
        "generator_version": "v4-neutral-names",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_transactions": len(expanded),
        "total_establishments": 10000,
        "original_establishments": len(original_names),
        "synthetic_establishments": len(synthetic_names),
        "synthetic_name_strategy": (
            "Random neutral identifiers independent of category labels"
        ),
        "category_leakage_in_synthetic_names": False,
        "random_seed": SEED
    })

    MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("Dataset corrigido!")
    print(f"Transações: {len(expanded)}")
    print(f"Estabelecimentos: {expanded['destinatario'].nunique()}")
    print(f"Originais preservados: {len(original_names)}")
    print(f"Artificiais renomeados: {len(synthetic_names)}")
    print(f"Backup: {backup}")
    print(f"Arquivo: {EXPANDED}")


if __name__ == "__main__":
    main()
