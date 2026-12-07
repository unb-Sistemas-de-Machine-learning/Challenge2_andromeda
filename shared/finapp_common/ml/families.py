"""Conservative, label-independent brand families for recipient evaluation."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata


RULE_VERSION = "recipient-families-v1"
# Exact brand tokens only. Generic words such as Hospital, Universidade,
# Postos, SAAE and Águas are deliberately not treated as one corporate family.
CONFIRMED_BRANDS = frozenset({
    "amazon", "amil", "apple", "azul", "bradesco", "carrefour", "claro",
    "cpfl", "edp", "enel", "energisa", "equatorial", "neoenergia",
    "sulamerica", "unimed", "vivo",
})
UNCERTAIN_PREFIXES = frozenset({
    "aguas", "dae", "dmae", "hospital", "puc", "saae", "universidade",
})


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def family_key(name: str) -> str:
    normalized = normalize_name(name)
    if not normalized:
        raise ValueError("Destinatário vazio")
    first = normalized.split()[0]
    if first in CONFIRMED_BRANDS:
        return f"brand:{first}"
    return f"name:{normalized}"


def build_family_manifest(names: list[str], dataset_version: str, source_sha256: str, seed: int = 42) -> dict:
    unique = sorted(set(names), key=normalize_name)
    entries = [{"recipient": name, "family": family_key(name)} for name in unique]
    families = {entry["family"] for entry in entries}
    uncertain = sorted({
        normalize_name(name).split()[0]
        for name in unique
        if normalize_name(name).split()[0] in UNCERTAIN_PREFIXES
    })
    manifest = {
        "rule_version": RULE_VERSION,
        "dataset_version": dataset_version,
        "source_sha256": source_sha256,
        "seed": seed,
        "formation_rule": "Exact accent/punctuation-insensitive name, or a confirmed brand first token; labels are not consulted.",
        "confirmed_brands": sorted(CONFIRMED_BRANDS),
        "uncertain_prefixes_not_merged": uncertain,
        "recipients": entries,
        "recipient_count": len(entries),
        "family_count": len(families),
    }
    payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode("utf-8")
    manifest["manifest_sha256"] = hashlib.sha256(payload).hexdigest()
    return manifest
