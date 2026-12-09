"""Binary person decision for the recipient text produced by Silver."""

import re
import unicodedata

LEGAL_FORM = re.compile(
    r"\b(?:LTDA|LIMITADA|S\s*/?\s*A|SA|EIRELI|MEI|COMERCIO|COMÉRCIO|"
    r"SERVICOS|SERVIÇOS|RESTAURANTE|MERCADO|FARMACIA|FARMÁCIA|LOJA|"
    r"ASSOCIACAO|ASSOCIAÇÃO|INSTITUTO|CLINICA|CLÍNICA)\b",
    re.IGNORECASE,
)

CPF_EVIDENCE = re.compile(
    r"^(?:CPF\s*[:#-]?\s*)?"
    r"(?:\d{3}\.?\d{3}\.?\d{3}-?\d{2}"
    r"|[\u2022*Xx]{3}\.?\d{3}\.?\d{3}-?[\u2022*Xx]{2})"
    r"(?=$|[\s\-–—,.;])",
    re.IGNORECASE,
)

CNPJ = re.compile(
    r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"
)

NAME_WORD = re.compile(
    r"^[^\W\d_]+(?:[-'][^\W\d_]+)*$",
    re.UNICODE,
)

PARTICLES = {"de", "da", "do", "das", "dos", "e"}

PERSON_CONTEXT_PREFIX = re.compile(
    r"^(?:"
    r"transfer[êe]ncia\s+(?:(?:enviada|recebida)(?:\s+pelo\s+pix)?"
    r"(?:\s+(?:para|de))?|para|de)"
    r"|pix\s+(?:recebido|enviado)(?:\s+(?:de|para))?"
    r")$",
    re.IGNORECASE,
)


def person_name(value: str, entities: list[dict]) -> str | None:
    """Identify complete person names in standalone or banking descriptions."""

    recipient = " ".join(
        unicodedata.normalize("NFKC", value).split()
    )

    if not recipient or CNPJ.search(recipient):
        return None

    if any(
        item.get("entity_group") == "CNPJ"
        for item in entities
    ):
        return None

    names = [
        item
        for item in entities
        if item.get("entity_group") == "NOME"
    ]

    for item in names:
        start = item.get("start")
        end = item.get("end")

        if (
            not isinstance(start, int)
            or not isinstance(end, int)
            or start < 0
            or end <= start
            or end > len(recipient)
        ):
            continue

        candidate = recipient[start:end].strip(" ,.;:-")

        words = candidate.split()

        substantial = [
            word
            for word in words
            if word.casefold() not in PARTICLES
        ]

        if (
            len(substantial) < 2
            or any(
                not NAME_WORD.fullmatch(word)
                for word in words
            )
        ):
            continue

        before = recipient[:start].strip(" ,.;:-–—")
        after = recipient[end:].strip(" ,.;:-–—")

        cpf_after_name = bool(
            CPF_EVIDENCE.match(after)
        )

        banking_prefix = bool(
            PERSON_CONTEXT_PREFIX.fullmatch(before)
        )

        # Uma razão social continua sendo rejeitada,
        # salvo quando há evidência explícita de CPF.
        if LEGAL_FORM.search(recipient) and not cpf_after_name:
            continue

        if (
            (not before and not after)
            or (banking_prefix and (not after or cpf_after_name))
            or (not before and cpf_after_name)
        ):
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
