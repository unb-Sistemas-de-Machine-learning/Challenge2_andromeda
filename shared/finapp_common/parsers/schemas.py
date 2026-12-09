from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TransacaoIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)

    destinatario: str = Field(min_length=1, max_length=255)
    method: str | None = Field(default=None)
    valor: Decimal = Field(max_digits=15, decimal_places=2, allow_inf_nan=False)
    data: date
    source_id: str | None = Field(default=None, max_length=255, exclude=True)

    @field_validator("valor", mode="before")
    @classmethod
    def reject_float(cls, value):
        if isinstance(value, (float, bool)):
            raise ValueError("Envie valor como texto decimal, por exemplo '1234.56'.")
        return value

    @field_validator("data")
    @classmethod
    def valid_year(cls, value):
        if not 1900 <= value.year <= 2100:
            raise ValueError("Ano deve estar entre 1900 e 2100.")
        return value


class PreviewOut(BaseModel):
    arquivo_sha256: str
    paginas: int
    transacoes: list[TransacaoIn]
    avisos: list[str]
    parser: str = "generico"
    conciliado: bool = False
    importacao_automatica: bool = False


class ImportacaoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arquivo_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    transacoes: Annotated[list[TransacaoIn], Field(min_length=1, max_length=5000)]
    revisado: Literal[True]


class TransacaoOut(TransacaoIn):
    id: int


class ImportacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    arquivo_sha256: str
    criado_em: datetime
    transacoes: list[TransacaoOut]


class ResultadoImportacao(BaseModel):
    status: Literal["importado", "ja_importado", "revisao_necessaria"]
    extracao: PreviewOut
    importacao: ImportacaoOut | None = None
