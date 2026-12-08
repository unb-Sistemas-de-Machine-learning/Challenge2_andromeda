
from datetime import datetime
from uuid import UUID

from app.database import Base
from sqlalchemy import (
    REAL,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class TransactionCategory(Base):
    __tablename__ = "transaction_category"
    __table_args__ = (
        CheckConstraint(
            "label_source IN ('model', 'rule')",
            name="transaction_category_label_source_check",
        ),
        Index(
            "idx_gold_transaction_category",
            "transaction_id",
            text("predicted_at DESC"),
        ),
        UniqueConstraint(
            "transaction_id",
            "model_name",
            "model_version",
            name="uq_gold_transaction_model_version",
        ),
        {"schema": "gold"},
    )

    prediction_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    transaction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )
    category: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    confidence: Mapped[float | None] = mapped_column(
        REAL,
        nullable=True,
    )
    model_name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    model_version: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    label_source: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    pipeline_run_id: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )


class ModelMonitoring(Base):
    __tablename__ = "model_monitoring"
    __table_args__ = {"schema": "gold"}

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
    model_version: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    n_predictions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    n_corrected: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    correction_rate: Mapped[float] = mapped_column(
        REAL,
        nullable=False,
    )
    low_conf_share: Mapped[float] = mapped_column(
        REAL,
        nullable=False,
    )
    breached: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )
