from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user, get_db
from app.models.ops import ImportRecord, User
from app.services.ingestion import dispatch_to_airflow, receive_file
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from finapp_common.contracts import MAX_UPLOAD_BYTES
from finapp_common.ingestion import classified_transactions_for_import
from finapp_common.storage import s3_client
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(prefix="/imports", tags=["Imports"])
DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


class ImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    import_id: UUID
    source: str
    account_key: str
    reference_year: int | None
    status: str
    error_code: str | None
    rows_total: int | None
    rows_inserted: int | None
    rows_duplicate: int | None
    rows_invalid: int | None
    silver_completed_at: datetime | None
    created_at: datetime
    dispatch: str = "not_required"


class RetryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reference_year: int | None = Field(default=None, ge=1900, le=2100)


class ImportTransactionOut(BaseModel):
    transaction_id: UUID
    data: date
    nome: str
    method: str | None
    description: str
    valor: Decimal
    categoria: str | None
    category_type: str
    person_counterparty_id: UUID | None
    person_name: str | None
    classified: bool


def owned(db, user, import_id, lock=False):
    statement = select(ImportRecord).where(
        ImportRecord.import_id == import_id, ImportRecord.user_id == user.user_id
    )
    if lock:
        statement = statement.with_for_update()
    record = db.scalar(statement)
    if record is None:
        raise HTTPException(404, "Importação não encontrada.")
    return record


def response_for(record):
    result = ImportOut.model_validate(record)
    if record.status == "received":
        result.dispatch = (
            "queued" if dispatch_to_airflow(record.import_id, record.attempt) else "pending"
        )
    return result


@router.post("", response_model=ImportOut)
def upload(
    response: Response,
    db: DB,
    user: CurrentUser,
    arquivo: UploadFile,
    account_key: Annotated[str, Form(min_length=1, max_length=80)],
    reference_year: Annotated[int | None, Form(ge=1900, le=2100)] = None,
):
    try:
        content = arquivo.file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        arquivo.file.close()
    try:
        record, created = receive_file(
            db, s3_client(), user.user_id, arquivo.filename, content, account_key, reference_year
        )
    except (BotoCoreError, ClientError):
        db.rollback()
        raise HTTPException(503, "Bronze indisponível. O recebimento não foi confirmado.") from None
    response.status_code = 202 if created else 200
    return response_for(record)


@router.get("", response_model=list[ImportOut])
def list_imports(db: DB, user: CurrentUser):
    return list(
        db.scalars(
            select(ImportRecord)
            .where(ImportRecord.user_id == user.user_id)
            .order_by(ImportRecord.created_at.desc())
            .limit(100)
        )
    )


@router.get("/{import_id}", response_model=ImportOut)
def detail(import_id: UUID, db: DB, user: CurrentUser):
    return owned(db, user, import_id)


@router.post("/{import_id}/retry", response_model=ImportOut, status_code=202)
def retry(import_id: UUID, payload: RetryIn, db: DB, user: CurrentUser):
    record = owned(db, user, import_id, lock=True)
    if record.status not in {"received", "failed", "rejected"}:
        raise HTTPException(409, "Esta importação não está disponível para reprocessamento.")
    if "reference_year" in payload.model_fields_set:
        if record.status == "received":
            raise HTTPException(409, "Aguarde o processamento antes de alterar o ano.")
        record.reference_year = payload.reference_year
    if record.status != "received":
        record.attempt += 1
    record.status = "received"
    record.error_code = None
    db.commit()
    db.refresh(record)
    return response_for(record)


@router.get("/{import_id}/transactions", response_model=list[ImportTransactionOut])
def transactions(import_id: UUID, db: DB, user: CurrentUser):
    owned(db, user, import_id)
    return classified_transactions_for_import(db, import_id)
