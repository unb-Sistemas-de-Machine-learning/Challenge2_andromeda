"""Materialize a reviewed, code-based mapping from the official CNAE table."""
import json
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
PREFIXES = {
    "ALIMENTACAO": ("4711", "4712", "472", "561", "562", "1091", "1092"),
    "TRANSPORTE": ("49", "50", "51", "52", "532"),
    "CASA_SERVIÇOS": ("41", "42", "43", "68", "81", "95", "970"),
    "LAZER": ("55", "79", "90", "91", "92", "93"),
    "EDUCACAO": ("85",),
    "SAUDE": ("86", "87", "88", "47717", "47725"),
}


def main():
    source = "https://huggingface.co/datasets/cnpjaberto/cnpj-dados-receita-brasil-2026-11/resolve/main/cnaes/cnaes.parquet"
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs")
    rows = [dict(zip(("codigo", "descricao"), row)) for row in con.execute("SELECT codigo, descricao FROM read_parquet(?)", [source]).fetchall()]
    mapping = {}
    for row in rows:
        code = row["codigo"]
        matches = [name for name, prefixes in PREFIXES.items() if code.startswith(prefixes)]
        if len(matches) > 1:
            raise ValueError(f"CNAE ambíguo: {code}: {matches}")
        if matches:
            mapping[code] = {"categoria": matches[0], "descricao": row["descricao"]}
    output = ROOT / "config/cnpj_cnaes_2026_11.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps({"fonte": "cnpjaberto/cnpj-dados-receita-brasil-2026-11/cnaes/cnaes.parquet", "prefixos": PREFIXES, "cnaes": mapping}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(mapping)} códigos em {output}")


if __name__ == "__main__":
    main()
