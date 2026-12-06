from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class Perfil(Base):
    __tablename__ = "profiles"
    __table_args__ = {"schema": "ops"}

    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class AvaliacaoPerfil(Base):
    __tablename__ = "profile_assessments"
    __table_args__ = (
        Index(
            "idx_profile_assessments_user_date",
            "user_id",
            text("completed_at DESC"),
        ),
        {"schema": "ops"},
    )

    assessment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    questionnaire_version: Mapped[str] = mapped_column(String(32), nullable=False)
    answers: Mapped[list[int | None]] = mapped_column(JSONB, nullable=False)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
