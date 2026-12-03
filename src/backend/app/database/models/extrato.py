from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class ImportacaoExtrato(Base):
    __tablename__ = "importacoes_extrato"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    id: Mapped[int] = mapped_column(primary_key=True)
    arquivo_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    transacoes: Mapped[list["Transacao"]] = relationship(
        back_populates="importacao", cascade="all, delete-orphan", order_by="Transacao.ordem"
    )


class Transacao(Base):
    __tablename__ = "transacoes"
    __table_args__ = (
        UniqueConstraint("importacao_id", "ordem", name="uq_transacao_importacao_ordem"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    importacao_id: Mapped[int] = mapped_column(
        ForeignKey("importacoes_extrato.id", ondelete="CASCADE"), index=True
    )
    ordem: Mapped[int] = mapped_column(Integer)
    destinatario: Mapped[str] = mapped_column(String(255))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2, asdecimal=True))
    data: Mapped[date] = mapped_column(Date, index=True)
    importacao: Mapped[ImportacaoExtrato] = relationship(back_populates="transacoes")
