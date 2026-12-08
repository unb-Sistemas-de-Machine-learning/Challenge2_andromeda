"""Binary person decision for the recipient text produced by Silver."""

import re
import unicodedata

LEGAL_FORM = re.compile(
    r"\b(?:LTDA|LIMITADA|S\s*/?\s*A|SA|EIRELI|MEI|COMERCIO|COMÉRCIO|"
    r"SERVICOS|SERVIÇOS|RESTAURANTE|MERCADO|FARMACIA|FARMÁCIA|LOJA|"
    r"ASSOCIACAO|ASSOCIAÇÃO|INSTITUTO|CLINICA|CLÍNICA)\b",
    re.IGNORECASE,
)
CPF_SUFFIX = re.compile(r"(?:CPF\s*[:#-]?\s*)?\d{3}\.?\d{3}\.?\d{3}-?\d{2}", re.IGNORECASE)
CNPJ = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
NAME_WORD = re.compile(r"^[^\W\d_]+(?:[-'][^\W\d_]+)*$", re.UNICODE)
PARTICLES = {"de", "da", "do", "das", "dos", "e"}


def person_name(value: str, entities: list[dict]) -> str | None:
    """Require a full NOME span or a CPF with an explicit full name.

    The conservative binary fallback is non-person. A first name, two arbitrary
    words, or a NOME span embedded in a company name never creates a person.
    """
    recipient = " ".join(unicodedata.normalize("NFKC", value).split())
    if not recipient or LEGAL_FORM.search(recipient) or CNPJ.search(recipient):
        return None
    if any(item.get("entity_group") == "CNPJ" for item in entities):
        return None

    names = [
        item for item in entities if item.get("entity_group") == "NOME"
    ]
    for item in names:
        start, end = item.get("start"), item.get("end")
        if not isinstance(start, int) or not isinstance(end, int):
            continue
        candidate = recipient[start:end].strip(" ,.;:-")
        words = candidate.split()
        substantial = [w for w in words if w.casefold() not in PARTICLES]
        if len(substantial) < 2 or any(not NAME_WORD.fullmatch(w) for w in words):
            continue
        outside = (recipient[:start] + " " + recipient[end:]).strip(" ,.;:-")
        if not outside or (CPF_SUFFIX.fullmatch(outside) and not CNPJ.search(outside)):
            return candidate
    return None


def normalized_person_key(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def load_pii_pipeline(model_dir: str):
    """Load tokenizer, published configuration and safetensors from models/pii_br."""
    from pathlib import Path

    from safetensors.torch import load_file
    from transformers import AutoConfig, AutoModelForTokenClassification, AutoTokenizer, pipeline

    directory = Path(model_dir)
    config = AutoConfig.from_pretrained(directory, local_files_only=True)
    labels = set(config.id2label.values())
    if not {"B-NOME", "I-NOME", "B-CPF", "B-CNPJ"} <= labels:
        raise ValueError("PII-BR label mapping is incomplete.")
    tokenizer = AutoTokenizer.from_pretrained(directory, use_fast=True, local_files_only=True)
    model = AutoModelForTokenClassification.from_config(config)
    weights = load_file(str(directory / "PII-BR.safetensors"), device="cpu")
    model.load_state_dict(weights, strict=True)
    model.eval()
    return pipeline("token-classification", model=model, tokenizer=tokenizer,
                    aggregation_strategy="first", device=-1)
