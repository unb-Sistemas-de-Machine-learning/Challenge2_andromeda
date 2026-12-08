from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user, get_db
from app.models.ops import User
from app.repositories import transactions as repository
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

router = APIRouter(prefix="/transactions", tags=["Transactions"])
DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


class TransactionOut(BaseModel):
    transaction_id: UUID
    data: date
    nome: str
    method: str | None
    description: str
    valor: Decimal
    account_key: str
    categoria: str | None
    pessoa_id: UUID | None
    pessoa_nome: str | None


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    next_offset: int | None


class PersonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nome: str = Field(min_length=1, max_length=160)

    @field_validator("nome")
    @classmethod
    def nonblank_name(cls, value):
        value = repository.normalize_name(value)
        if not value or any(character < " " for character in value):
            raise ValueError("Informe o nome da pessoa.")
        return value


class PersonOut(BaseModel):
    pessoa_id: UUID
    pessoa_nome: str


@router.get("", response_model=TransactionPage)
def list_transactions(
    db: DB,
    user: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    return repository.list_transactions(db, user.user_id, offset, limit)


@router.put("/{transaction_id}/person", response_model=PersonOut)
def assign_person(transaction_id: UUID, payload: PersonIn, db: DB, user: CurrentUser):
    if not repository.owns_transaction(db, user.user_id, transaction_id):
        raise HTTPException(404, "Transação não encontrada.")
    return repository.assign_person(db, user.user_id, transaction_id, payload.nome)


@router.delete("/{transaction_id}/person", status_code=204)
def unlink_person(transaction_id: UUID, db: DB, user: CurrentUser):
    if not repository.owns_transaction(db, user.user_id, transaction_id):
        raise HTTPException(404, "Transação não encontrada.")
    repository.unlink_person(db, user.user_id, transaction_id)
    return Response(status_code=204)
