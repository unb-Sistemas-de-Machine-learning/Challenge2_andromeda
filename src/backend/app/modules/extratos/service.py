from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database.models import ImportacaoExtrato, Transacao

from .schemas import ImportacaoIn


class DuplicateImport(Exception):
    pass


def save_import(db: Session, payload: ImportacaoIn) -> ImportacaoExtrato:
    """One commit for the document and all rows; database uniqueness handles races."""
    batch = ImportacaoExtrato(
        arquivo_sha256=payload.arquivo_sha256,
        transacoes=[
            Transacao(ordem=i, **row.model_dump()) for i, row in enumerate(payload.transacoes, 1)
        ],
    )
    try:
        db.add(batch)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(ImportacaoExtrato.id).where(
                ImportacaoExtrato.arquivo_sha256 == payload.arquivo_sha256
            )
        )
        if existing is not None:
            raise DuplicateImport from None
        raise
    except Exception:
        db.rollback()
        raise
    return batch


def get_import(db: Session, import_id: int):
    return db.scalar(
        select(ImportacaoExtrato)
        .options(selectinload(ImportacaoExtrato.transacoes))
        .where(ImportacaoExtrato.id == import_id)
    )
