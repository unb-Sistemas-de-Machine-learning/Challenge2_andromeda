from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class ContaFinanceira(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "account_key", name="uq_accounts_user_key"),
        UniqueConstraint("account_id", "user_id", name="uq_accounts_id_user"),
        {"schema": "ops"},
    )

    account_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    account_key: Mapped[str] = mapped_column(String(80), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class Importacao(Base):
    __tablename__ = "imports"
    __table_args__ = (
        CheckConstraint(
            "source IN ('csv', 'ofx', 'pdf', 'open_finance')",
            name="ck_imports_source",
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
            name="ck_imports_status",
        ),
        CheckConstraint("attempt >= 0", name="ck_imports_attempt"),
        CheckConstraint(
            "reference_year IS NULL OR reference_year BETWEEN 1900 AND 2100",
            name="ck_imports_reference_year",
        ),
        UniqueConstraint("user_id", "file_sha256", name="uq_imports_user_sha256"),
        UniqueConstraint("import_id", "user_id", name="uq_imports_id_user"),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["ops.accounts.account_id", "ops.accounts.user_id"],
            name="fk_imports_account_owner",
        ),
        Index("idx_imports_user_created", "user_id", text("created_at DESC")),
        {"schema": "ops"},
    )

    import_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    account_id: Mapped[UUID] = mapped_column(
        nullable=False,
    )
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    bronze_key: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'received'"),
    )
    reference_year: Mapped[int | None] = mapped_column(Integer)
    attempt: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
    error_code: Mapped[str | None] = mapped_column(Text)
    quarantine_key: Mapped[str | None] = mapped_column(Text)
    rows_total: Mapped[int | None] = mapped_column(Integer)
    rows_inserted: Mapped[int | None] = mapped_column(Integer)
    rows_duplicate: Mapped[int | None] = mapped_column(Integer)
    rows_invalid: Mapped[int | None] = mapped_column(Integer)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    silver_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Transacao(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("occurrence > 0", name="ck_transactions_occurrence"),
        UniqueConstraint(
            "account_id",
            "tx_hash",
            "occurrence",
            name="uq_transactions_account_hash_occurrence",
        ),
        UniqueConstraint(
            "transaction_id",
            "user_id",
            name="uq_transactions_id_user",
        ),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["ops.accounts.account_id", "ops.accounts.user_id"],
            name="fk_transactions_account_owner",
        ),
        ForeignKeyConstraint(
            ["import_id", "user_id"],
            ["ops.imports.import_id", "ops.imports.user_id"],
            name="fk_transactions_import_owner",
        ),
        Index("idx_transactions_user_date", "user_id", "tx_date"),
        Index("idx_transactions_import", "import_id"),
        {"schema": "silver"},
    )

    transaction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    import_id: Mapped[UUID] = mapped_column(
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("ops.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    account_id: Mapped[UUID] = mapped_column(
        nullable=False,
    )
    tx_date: Mapped[date] = mapped_column(Date, nullable=False)
    description_norm: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tx_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    occurrence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1"),
    )


class ImportacaoTransacao(Base):
    __tablename__ = "import_transactions"
    __table_args__ = (
        CheckConstraint("row_number > 0", name="ck_import_transactions_row_number"),
        ForeignKeyConstraint(
            ["import_id", "user_id"],
            ["ops.imports.import_id", "ops.imports.user_id"],
            ondelete="CASCADE",
            name="fk_import_transactions_import_owner",
        ),
        ForeignKeyConstraint(
            ["transaction_id", "user_id"],
            ["silver.transactions.transaction_id", "silver.transactions.user_id"],
            ondelete="CASCADE",
            name="fk_import_transactions_transaction_owner",
        ),
        Index("idx_import_transactions_transaction", "transaction_id"),
        PrimaryKeyConstraint("import_id", "row_number"),
        {"schema": "silver"},
    )

    import_id: Mapped[UUID] = mapped_column(
        nullable=False,
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    user_id: Mapped[int] = mapped_column(nullable=False)
    transaction_id: Mapped[UUID] = mapped_column(
        nullable=False,
    )
