from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database.models import AvaliacaoPerfil, Perfil


def salvar_avaliacao(
    db: Session,
    user_id: int,
    respostas: list[int | None],
    resultado: dict[str, Any],
    versao: str,
) -> AvaliacaoPerfil:
    avaliacao = AvaliacaoPerfil(
        user_id=user_id,
        questionnaire_version=versao,
        answers=respostas,
        result=resultado,
    )
    db.add(avaliacao)

    upsert_perfil = (
        insert(Perfil)
        .values(user_id=user_id, data=resultado, updated_at=func.now())
        .on_conflict_do_update(
            index_elements=[Perfil.user_id],
            set_={"data": resultado, "updated_at": func.now()},
        )
    )
    db.execute(upsert_perfil)

    db.commit()
    db.refresh(avaliacao)
    return avaliacao


def buscar_perfil_atual(db: Session, user_id: int) -> Perfil | None:
    return db.get(Perfil, user_id)


def listar_avaliacoes(
    db: Session,
    user_id: int,
    limite: int,
) -> list[AvaliacaoPerfil]:
    statement = (
        select(AvaliacaoPerfil)
        .where(AvaliacaoPerfil.user_id == user_id)
        .order_by(AvaliacaoPerfil.completed_at.desc())
        .limit(limite)
    )
    return list(db.scalars(statement))
