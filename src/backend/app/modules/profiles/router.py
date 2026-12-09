from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import AvaliacaoPerfil, Perfil, Usuario
from app.modules.profiles import repository
from app.modules.profiles.schemas import (
    AssessmentIn,
    AssessmentOut,
    CurrentProfileOut,
    QuestionOut,
    QuestionnaireOut,
)
from app.modules.users.dependencies import get_current_user
from app.perfil import PERGUNTAS, QUESTIONNAIRE_VERSION, classificar_respostas

router = APIRouter(prefix="/profiles", tags=["profiles"])

Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(get_current_user)]


@router.get("/questionnaire", response_model=QuestionnaireOut)
def questionnaire() -> QuestionnaireOut:
    return QuestionnaireOut(
        versao=QUESTIONNAIRE_VERSION,
        perguntas=[
            QuestionOut(
                id=indice,
                pergunta=questao["pergunta"],
                opcoes=[texto for texto, _ in questao["opcoes"]],
            )
            for indice, questao in enumerate(PERGUNTAS, start=1)
        ],
    )


@router.post(
    "/assessments",
    response_model=AssessmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    payload: AssessmentIn,
    db: Database,
    user: CurrentUser,
) -> AvaliacaoPerfil:
    result = classificar_respostas(payload.respostas)
    return repository.salvar_avaliacao(
        db=db,
        user_id=user.id,
        respostas=payload.respostas,
        resultado=result,
        versao=QUESTIONNAIRE_VERSION,
    )


@router.get("/me", response_model=CurrentProfileOut)
def get_current_profile(db: Database, user: CurrentUser) -> Perfil:
    perfil = repository.buscar_perfil_atual(db, user.id)
    if perfil is None:
        raise HTTPException(status_code=404, detail="Perfil ainda não preenchido.")
    return perfil


@router.get("/assessments", response_model=list[AssessmentOut])
def list_assessments(
    db: Database,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AvaliacaoPerfil]:
    return repository.listar_avaliacoes(db, user.id, limit)
