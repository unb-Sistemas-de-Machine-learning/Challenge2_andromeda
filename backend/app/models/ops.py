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
    ForeignKeyConstraint,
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
        ForeignKeyConstraint(
            ["alert_id", "user_id"],
            ["ops.alerts.alert_id", "ops.alerts.user_id"],
            name="fk_alert_state_alert_user",
            ondelete="CASCADE",
        ),
        {"schema": "ops"},
    )

    alert_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
    )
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
    category_type: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )


class FinancialAlert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "fingerprint",
            name="uq_alerts_user_fingerprint",
        ),
        UniqueConstraint(
            "alert_id",
            "user_id",
            name="uq_alerts_id_user",
        ),
        CheckConstraint(
            "type IN ('compra-incomum', 'duplicidade', 'mudanca-habito')",
            name="alerts_type_check",
        ),
        CheckConstraint(
            "level IN ('atencao', 'verificar', 'informativo')",
            name="alerts_level_check",
        ),
        Index("idx_alerts_user_occurred", "user_id", "occurred_at"),
        {"schema": "ops"},
    )

    alert_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    fingerprint: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    transaction_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )
    method: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
