from datetime import date
from decimal import Decimal
from uuid import UUID

from app.database import Base
from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "tx_hash",
            "occurrence",
            name="transactions_user_id_tx_hash_occurrence_key",
        ),
        Index(
            "idx_silver_transactions_user_date",
            "user_id",
            "tx_date",
        ),
        Index(
            "idx_silver_transactions_import",
            "import_id",
        ),
        {"schema": "silver"},
    )

    transaction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    import_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )
    tx_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    method: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    description_norm: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )
    account_key: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'legacy'"))
    source_transaction_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    tx_hash: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    occurrence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1"),
    )


class ImportTransaction(Base):
    __tablename__ = "import_transactions"
    __table_args__ = (
        CheckConstraint("row_number > 0", name="import_transactions_row_number_check"),
        Index("idx_import_transactions_transaction", "transaction_id"),
        {"schema": "silver"},
    )

    import_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("ops.imports.import_id"),
        primary_key=True,
    )
    row_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("silver.transactions.transaction_id"),
        nullable=False,
    )
