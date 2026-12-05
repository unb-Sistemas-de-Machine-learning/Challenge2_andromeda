from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database.models import ImportacaoExtrato, Transacao

from .schemas import ImportacaoIn, PreviewOut


class DuplicateImport(Exception):
    def __init__(self, import_id):
        self.import_id = import_id
        super().__init__("Este arquivo já foi importado.")


def save_import(db: Session, payload: ImportacaoIn) -> ImportacaoExtrato:
    return _save(db, payload.arquivo_sha256, payload.transacoes)


def save_extracted(db: Session, extraction: PreviewOut) -> ImportacaoExtrato:
    if not extraction.importacao_automatica:
        raise ValueError("A extração exige revisão antes de salvar.")
    return _save(db, extraction.arquivo_sha256, extraction.transacoes)


def _save(db, arquivo_sha256, transacoes):
    """One commit for the document and all rows; database uniqueness handles races."""
    batch = ImportacaoExtrato(
        arquivo_sha256=arquivo_sha256,
        transacoes=[Transacao(ordem=i, **row.model_dump()) for i, row in enumerate(transacoes, 1)],
    )
    try:
        db.add(batch)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(ImportacaoExtrato.id).where(ImportacaoExtrato.arquivo_sha256 == arquivo_sha256)
        )
        if existing is not None:
            raise DuplicateImport(existing) from None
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
