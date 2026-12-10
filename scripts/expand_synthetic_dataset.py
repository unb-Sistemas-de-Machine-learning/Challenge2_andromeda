"""Script para expansão do dataset sintético para 10.000+ estabelecimentos únicos."""

import csv
import hashlib
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

def expand_dataset():
    random.seed(42)
    np.random.seed(42)

    original_path = Path("data/synthetic/transacoes_bancarias_15000.csv")
    if not original_path.exists():
        raise FileNotFoundError(f"Dataset original não encontrado em {original_path}")

    orig_df = pd.read_csv(original_path)
    print(f"Dataset original carregado: {len(orig_df)} transações.")

    orig_merchants = orig_df[['destinatario', 'categoria']].drop_duplicates()
    print(f"Estabelecimentos originais únicos: {len(orig_merchants)}")

    categories = sorted(orig_df['categoria'].unique())
    existing_names = set(orig_merchants['destinatario'])

    prefixes = [
        "Empresa", "Comercio", "Loja", "Servicos", "Grupo", "Mercado", "Posto",
        "Clinica", "Escola", "Restaurante", "Bar", "Padaria", "Farmacia", "Otica",
        "Studio", "Instituto", "Centro", "Solucoes", "Digital", "Global", "Prime",
        "Express", "Tech", "Inovacao", "Quality", "Master", "Alpha", "Beta",
        "Omega", "Delta", "Nova", "Central", "Nacional", "Ativa", "Integra"
    ]
    suffixes = [
        "Brasil", "SP", "Rio", "Sul", "Nordeste", "Paulista", "Metropolis",
        "Vip", "Plus", "Campinas", "Belo", "Curitiba", "Porto", "Especializada",
        "Solutions", "Ltda", "S.A.", "Me", "Epp", "Consultoria"
    ]

    target_new = 9300
    per_cat = target_new // len(categories)
    remainder = target_new % len(categories)

    new_merchants = []
    for i, cat in enumerate(categories):
        count = per_cat + (1 if i < remainder else 0)
        cat_added = 0
        attempts = 0
        while cat_added < count and attempts < 100000:
            attempts += 1
            p = random.choice(prefixes)
            s = random.choice(suffixes)
            num = random.randint(100, 999999)
            cat_clean = cat.title().replace("_", " ")
            name = f"{p} {cat_clean} {s} {num}"
            if name not in existing_names:
                existing_names.add(name)
                new_merchants.append({"destinatario": name, "categoria": cat})
                cat_added += 1

    new_merchants_df = pd.DataFrame(new_merchants)
    print(f"Novos estabelecimentos gerados: {len(new_merchants_df)}")

    all_merchants = pd.concat([orig_merchants, new_merchants_df], ignore_index=True)
    print(f"Total de estabelecimentos únicos: {len(all_merchants)}")

    # Gerar transações adicionais para os novos estabelecimentos
    # Média de ~10 a 15 transações por novo estabelecimento para manter proporção e realismo
    start_date = datetime(2025, 12, 1)
    end_date = datetime(2026, 11, 30)
    delta_seconds = int((end_date - start_date).total_seconds())

    new_transactions = []
    for _, row in new_merchants_df.iterrows():
        dest = row["destinatario"]
        cat = row["categoria"]

        # Variar quantidade de transações por estabelecimento entre 5 e 15
        n_tx = random.randint(5, 15)
        for _ in range(n_tx):
            # Valor coerente
            if cat == "ALIMENTACAO":
                val = round(random.uniform(15.0, 350.0), 2)
            elif cat == "TRANSPORTE":
                val = round(random.uniform(10.0, 200.0), 2)
            elif cat == "CASA_SERVIÇOS":
                val = round(random.uniform(50.0, 1500.0), 2)
            elif cat == "LAZER":
                val = round(random.uniform(40.0, 600.0), 2)
            elif cat == "EDUCACAO":
                val = round(random.uniform(150.0, 3000.0), 2)
            elif cat == "SAUDE":
                val = round(random.uniform(50.0, 1200.0), 2)
            else: # OUTRAS_DESPESAS
                val = round(random.uniform(20.0, 800.0), 2)

            rand_sec = random.randint(0, delta_seconds)
            tx_dt = start_date + timedelta(seconds=rand_sec)

            new_transactions.append({
                "destinatario": dest,
                "valor_brl": f"{val:.2f}",
                "data_hora": tx_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "categoria": cat
            })

    new_tx_df = pd.DataFrame(new_transactions)
    print(f"Novas transações geradas: {len(new_tx_df)}")

    expanded_df = pd.concat([orig_df, new_tx_df], ignore_index=True)
    print(f"Dataset expandido total: {len(expanded_df)} transações.")

    output_dir = Path("data/synthetic")
    output_dir.mkdir(parents=True, exist_ok=True)

    expanded_path = output_dir / "transacoes_bancarias_expandido_10k.csv"
    expanded_df.to_csv(expanded_path, index=False, encoding="utf-8")
    print(f"Dataset salvo em: {expanded_path}")

    # Manifesto e distribuição
    manifest = {
        "dataset_name": "transacoes_bancarias_expandido_10k",
        "total_transactions": len(expanded_df),
        "total_unique_merchants": int(expanded_df['destinatario'].nunique()),
        "original_transactions": len(orig_df),
        "original_unique_merchants": int(orig_df['destinatario'].nunique()),
        "new_transactions": len(new_tx_df),
        "new_unique_merchants": int(new_merchants_df['destinatario'].nunique()),
        "category_distribution": expanded_df['categoria'].value_counts().to_dict(),
        "merchant_distribution_per_category": expanded_df[['destinatario', 'categoria']].drop_duplicates()['categoria'].value_counts().to_dict(),
        "generation_timestamp": datetime.utcnow().isoformat(),
        "generator_version": "v3-generative-expansion"
    }

    manifest_path = output_dir / "transacoes_bancarias_expandido_10k.manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Manifesto salvo em: {manifest_path}")

if __name__ == "__main__":
    expand_dataset()
