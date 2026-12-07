from datetime import date, datetime
from typing import Any
from uuid import UUID

from app.database import Base
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "ops"}

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    consent_training: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = {"schema": "ops"}

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.users.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    data: Mapped[Any] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class ProfileAssessment(Base):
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
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    questionnaire_version: Mapped[str] = mapped_column(Text, nullable=False)
    answers: Mapped[list[int | None]] = mapped_column(JSONB, nullable=False)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class ImportRecord(Base):
    __tablename__ = "imports"
    __table_args__ = (
        CheckConstraint(
            "source IN ('csv', 'ofx', 'pdf', 'open_finance')",
            name="imports_source_check",
        ),
        CheckConstraint(
            """
            status IN (
                'received',
                'validated',
                'processing',
                'silver_ready',
                'classified',
                'done',
                'failed',
                'rejected'
            )
            """,
            name="imports_status_check",
        ),
        CheckConstraint(
            "reference_year BETWEEN 1900 AND 2100",
            name="imports_reference_year_check",
        ),
        CheckConstraint("attempt >= 0", name="imports_attempt_check"),
        UniqueConstraint(
            "user_id",
            "file_sha256",
            name="imports_user_id_file_sha256_key",
        ),
        {"schema": "ops"},
    )

    import_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    source: Mapped[str] = mapped_column(Text, nullable=False)
    file_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    bronze_key: Mapped[str] = mapped_column(Text, nullable=False)
    account_key: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'legacy'"))
    reference_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    quarantine_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    silver_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'received'"))
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    rows_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rows_inserted: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rows_duplicate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rows_invalid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class CategoryCorrection(Base):
    __tablename__ = "category_corrections"
    __table_args__ = (
        Index(
            "idx_category_corrections_transaction",
            "transaction_id",
            text("corrected_at DESC"),
        ),
        {"schema": "ops"},
    )

    correction_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    transaction_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    old_category: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_category: Mapped[str] = mapped_column(Text, nullable=False)
    model_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class AlertState(Base):
    __tablename__ = "alert_state"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'expected', 'resolved')",
            name="alert_state_status_check",
        ),
        {"schema": "ops"},
    )

    alert_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("display_order >= 0", name="categories_display_order_check"),
        CheckConstraint(
            "code ~ '^[A-Z][A-Z0-9_]*$'",
            name="categories_code_format_check",
        ),
        {"schema": "ops"},
    )

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )


class MovementType(Base):
    __tablename__ = "movement_types"
    __table_args__ = (
        CheckConstraint("display_order >= 0", name="movement_types_display_order_check"),
        CheckConstraint(
            "code ~ '^[A-Z][A-Z0-9_]*$'",
            name="movement_types_code_format_check",
        ),
        {"schema": "ops"},
    )

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )


class CategoryMovementType(Base):
    __tablename__ = "category_movement_types"
    __table_args__ = (
        Index(
            "idx_category_movement_types_movement_type",
            "movement_type_code",
        ),
        {"schema": "ops"},
    )

    category_code: Mapped[str] = mapped_column(
        Text,
        ForeignKey(
            "ops.categories.code",
            onupdate="CASCADE",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )

    movement_type_code: Mapped[str] = mapped_column(
        Text,
        ForeignKey(
            "ops.movement_types.code",
            onupdate="CASCADE",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )