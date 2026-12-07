from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.ops import Profile, ProfileAssessment


def save_assessment(
    db: Session,
    user_id: UUID,
    answers: list[int | None],
    result: dict[str, Any],
    questionnaire_version: str,
) -> ProfileAssessment:
    assessment = ProfileAssessment(
        user_id=user_id,
        questionnaire_version=questionnaire_version,
        answers=answers,
        result=result,
    )
    db.add(assessment)

    profile_upsert = (
        insert(Profile)
        .values(user_id=user_id, data=result, updated_at=func.now())
        .on_conflict_do_update(
            index_elements=[Profile.user_id],
            set_={"data": result, "updated_at": func.now()},
        )
    )

    try:
        db.execute(profile_upsert)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(assessment)
    return assessment


def get_current_profile(db: Session, user_id: UUID) -> Profile | None:
    return db.get(Profile, user_id)


def list_assessments(
    db: Session,
    user_id: UUID,
    limit: int,
) -> list[ProfileAssessment]:
    statement = (
        select(ProfileAssessment)
        .where(ProfileAssessment.user_id == user_id)
        .order_by(
            ProfileAssessment.completed_at.desc(),
            ProfileAssessment.assessment_id.desc(),
        )
        .limit(limit)
    )
    return list(db.scalars(statement))
