"""Silver v1 contract. No classifier or Gold writes belong in this module."""

import hashlib
import json
import unicodedata
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

CONTRACT_VERSION = 2
SILVER_DATASET_URI = "x-finapp://silver/transactions/v2"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5000


class GoldInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: UUID
    user_id: UUID
    account_key: str
    data: date
    nome: str = Field(min_length=1)
    valor: Decimal = Field(max_digits=14, decimal_places=2, allow_inf_nan=False)
    description: str = Field(min_length=1)
    method: str | None = None
    categoria: None = None

    @field_validator("valor")
    @classmethod
    def nonzero_amount(cls, value):
        if value == 0:
            raise ValueError("Transações sem valor não são ganho nem despesa.")
        return value


class GoldPrediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: UUID
    category: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]*$")
    confidence: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    model_name: str = Field(min_length=1, max_length=255)
    model_version: str = Field(min_length=1, max_length=255)
    label_source: Literal["model", "rule"] = "model"
    pipeline_run_id: str = Field(min_length=1, max_length=255)


def normalized_name(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def normalized_account(value):
    result = normalized_name(value).casefold()
    if not 1 <= len(result) <= 80 or any(ord(c) < 32 for c in result):
        raise ValueError("Identificação da conta deve ter entre 1 e 80 caracteres.")
    return result


def transaction_hash(account_key, row):
    if row.source_id:
        values = [CONTRACT_VERSION, "source_id", account_key, row.source_id]
    else:
        values = [
            CONTRACT_VERSION,
            "content",
            account_key,
            row.data.isoformat(),
            normalized_name(getattr(row, "method", None) or "").casefold(),
            normalized_name(row.destinatario).casefold(),
            format(row.valor, ".2f"),
        ]
    return hashlib.sha256(
        json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def advisory_key(value):
    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:8], "big", signed=True)
