from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.perfil import PERGUNTAS


class QuestionOut(BaseModel):
    id: int
    pergunta: str
    opcoes: list[str]


class QuestionnaireOut(BaseModel):
    versao: str
    perguntas: list[QuestionOut]


class AssessmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    respostas: list[StrictInt | None] = Field(
        min_length=len(PERGUNTAS),
        max_length=len(PERGUNTAS),
    )

    @field_validator("respostas")
    @classmethod
    def validar_respostas(cls, respostas: list[int | None]) -> list[int | None]:
        for indice, resposta in enumerate(respostas):
            if resposta is not None and not 0 <= resposta <= len(
                PERGUNTAS[indice]["opcoes"]
            ):
                raise ValueError(f"Resposta inválida para a pergunta {indice + 1}.")
        return [None if resposta == 0 else resposta for resposta in respostas]


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assessment_id: UUID
    questionnaire_version: str
    answers: list[int | None]
    result: dict[str, Any]
    completed_at: datetime


class CurrentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    data: dict[str, Any]
    updated_at: datetime
