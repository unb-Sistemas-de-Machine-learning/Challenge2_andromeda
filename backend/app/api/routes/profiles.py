from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.models.ops import ProfileAssessment, User
from app.repositories import profiles as repository
from app.schemas.profiles import (
    AssessmentIn,
    AssessmentOut,
    CurrentProfileOut,
    QuestionOut,
    QuestionnaireOut,
)
from app.services.profile_questionnaire import (
    PERGUNTAS,
    QUESTIONNAIRE_VERSION,
    classificar_respostas,
)

router = APIRouter(prefix="/profiles", tags=["Profiles"])
Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/questionnaire", response_model=QuestionnaireOut)
def questionnaire() -> QuestionnaireOut:
    return QuestionnaireOut(
        versao=QUESTIONNAIRE_VERSION,
        perguntas=[
            QuestionOut(
                id=index,
                pergunta=question["pergunta"],
                opcoes=[text for text, _ in question["opcoes"]],
            )
            for index, question in enumerate(PERGUNTAS, start=1)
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
) -> ProfileAssessment:
    result = classificar_respostas(payload.respostas)
    return repository.save_assessment(
        db=db,
        user_id=user.user_id,
        answers=payload.respostas,
        result=result,
        questionnaire_version=QUESTIONNAIRE_VERSION,
    )


@router.get("/me", response_model=CurrentProfileOut)
def current_profile(db: Database, user: CurrentUser):
    profile = repository.get_current_profile(db, user.user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Perfil ainda não preenchido.")
    return profile


@router.get("/assessments", response_model=list[AssessmentOut])
def assessment_history(
    db: Database,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[ProfileAssessment]:
    return repository.list_assessments(db, user.user_id, limit)
