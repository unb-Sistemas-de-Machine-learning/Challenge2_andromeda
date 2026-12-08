from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    REAL,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class Alerta(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('info', 'warning', 'critical')",
            name="ck_alerts_severity",
        ),
        UniqueConstraint("alert_id", "user_id", name="uq_alerts_id_user"),
        UniqueConstraint(
            "user_id",
            "deduplication_key",
            name="uq_alerts_user_deduplication",
        ),
        ForeignKeyConstraint(
            ["transaction_id", "user_id"],
            ["silver.transactions.transaction_id", "silver.transactions.user_id"],
            name="fk_alerts_transaction_owner",
        ),
        Index("idx_alerts_user_created", "user_id", text("generated_at DESC")),
        {"schema": "gold"},
    )

    alert_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    transaction_id: Mapped[UUID | None] = mapped_column()
    alert_type: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default=text("'warning'"),
    )
    deduplication_key: Mapped[str | None] = mapped_column(String(160))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class EstadoAlerta(Base):
    __tablename__ = "alert_state"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'expected', 'resolved')",
            name="ck_alert_state_status",
        ),
        ForeignKeyConstraint(
            ["alert_id", "user_id"],
            ["gold.alerts.alert_id", "gold.alerts.user_id"],
            ondelete="CASCADE",
            name="fk_alert_state_alert_owner",
        ),
        {"schema": "ops"},
    )

    alert_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default=text("'pending'"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class MonitoramentoModelo(Base):
    __tablename__ = "model_monitoring"
    __table_args__ = (
        CheckConstraint("n_predictions >= 0", name="ck_monitor_predictions"),
        CheckConstraint(
            "n_corrected >= 0 AND n_corrected <= n_predictions",
            name="ck_monitor_corrected",
        ),
        CheckConstraint(
            "correction_rate BETWEEN 0 AND 1",
            name="ck_monitor_correction_rate",
        ),
        CheckConstraint(
            "low_conf_share BETWEEN 0 AND 1",
            name="ck_monitor_low_conf_share",
        ),
        {"schema": "gold"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    model_version: Mapped[str] = mapped_column(Text, nullable=False)
    n_predictions: Mapped[int] = mapped_column(Integer, nullable=False)
    n_corrected: Mapped[int] = mapped_column(Integer, nullable=False)
    correction_rate: Mapped[float] = mapped_column(REAL, nullable=False)
    low_conf_share: Mapped[float] = mapped_column(REAL, nullable=False)
