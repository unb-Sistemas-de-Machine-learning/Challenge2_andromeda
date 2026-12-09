import hashlib
import statistics
from collections import defaultdict
from decimal import Decimal

from app.models.ops import AlertState, FinancialAlert
from app.models.silver import Transaction
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

MIN_HISTORY = 8


def _fingerprint(user_id, alert_type, transaction_ids, suffix=""):
    raw = "|".join(
        [
            str(user_id),
            alert_type,
            ",".join(sorted(map(str, transaction_ids))),
            suffix,
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _normalize(value):
    return " ".join((value or "").casefold().split())


def _build_alert(
    user_id,
    alert_type,
    level,
    occurred_at,
    title,
    description,
    evidence,
    transaction_ids,
    method,
):
    return {
        "user_id": user_id,
        "fingerprint": _fingerprint(
            user_id, alert_type, transaction_ids
        ),
        "type": alert_type,
        "level": level,
        "occurred_at": occurred_at,
        "title": title,
        "description": description,
        "evidence": evidence,
        "transaction_ids": [str(value) for value in transaction_ids],
        "method": method,
    }


def detect_and_persist_anomalies(db, user_id):
    """
    Detecta possíveis anomalias apenas no histórico do usuário informado.

    A rotina é idempotente: fingerprints repetidos não criam alertas duplicados.
    """
    transactions = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.tx_date, Transaction.transaction_id)
    ).all()

    if not transactions:
        return {
            "transactions_analyzed": 0,
            "alerts_created": 0,
            "insufficient_history": True,
        }

    alerts = []

    # Duplicidades: mesma conta, data, descrição normalizada e valor.
    duplicate_groups = defaultdict(list)

    for tx in transactions:
        amount = Decimal(tx.amount)
        merchant = _normalize(tx.description_norm or tx.description)

        if not merchant or amount == 0:
            continue

        key = (
            tx.account_key,
            tx.tx_date,
            amount,  # Preserva o sinal para não confundir crédito com débito.
            merchant,
        )
        duplicate_groups[key].append(tx)

    for key, group in duplicate_groups.items():
        if len(group) < 2:
            continue

        account, tx_date, amount, merchant = key
        ids = [tx.transaction_id for tx in group]

        alerts.append(
            _build_alert(
                user_id=user_id,
                alert_type="duplicidade",
                level="verificar",
                occurred_at=tx_date,
                title="Possível cobrança duplicada",
                description=(
                    f"Foram encontradas {len(group)} transações com "
                    f"mesmo estabelecimento, valor e data."
                ),
                evidence={
                    "merchant": merchant,
                    "amount": str(amount),
                    "account_key": account,
                    "occurrences": len(group),
                },
                transaction_ids=ids,
                method=group[0].method,
            )
        )

    # Gastos incomuns: considera apenas valores negativos nesta versão.
    # Agrupa por conta e descrição para comparar transações semelhantes.
    spending_groups = defaultdict(list)

    for tx in transactions:
        amount = Decimal(tx.amount)

        if amount >= 0:
            continue

        merchant = _normalize(tx.description_norm or tx.description)
        if merchant:
            spending_groups[(tx.account_key, merchant)].append(tx)

    for (account, merchant), group in spending_groups.items():
        group.sort(key=lambda tx: (tx.tx_date, str(tx.transaction_id)))

        for index, current in enumerate(group):
            history = [
                abs(Decimal(tx.amount))
                for tx in group[:index]
            ]

            if len(history) < MIN_HISTORY:
                continue

            value = abs(Decimal(current.amount))
            median = Decimal(str(statistics.median(history)))
            deviations = [
                abs(float(item - median)) for item in history
            ]
            mad = statistics.median(deviations)

            if mad == 0:
                unusual = value > median * Decimal("2")
                score = None
            else:
                score = (
                    float(value - median) / (1.4826 * mad)
                )
                unusual = score > 3.5

            if not unusual or value <= Decimal(
                str(sorted(history)[int((len(history) - 1) * 0.90)])
            ):
                continue

            alerts.append(
                _build_alert(
                    user_id=user_id,
                    alert_type="compra-incomum",
                    level="atencao",
                    occurred_at=current.tx_date,
                    title="Compra incomum identificada",
                    description=(
                        f"Uma transação de R$ {value:.2f} em {merchant} "
                        "ficou acima do padrão histórico observado."
                    ),
                    evidence={
                        "merchant": merchant,
                        "amount": str(value),
                        "historical_median": str(median),
                        "history_count": len(history),
                        "robust_z_score": score,
                        "account_key": account,
                    },
                    transaction_ids=[current.transaction_id],
                    method=current.method,
                )
            )

    created = 0

    try:
        for alert in alerts:
            statement = (
                insert(FinancialAlert)
                .values(**alert)
                .on_conflict_do_nothing(
                    index_elements=[
                        FinancialAlert.user_id,
                        FinancialAlert.fingerprint,
                    ]
                )
                .returning(FinancialAlert.alert_id)
            )

            alert_id = db.scalar(statement)

            if alert_id is None:
                continue

            db.add(
                AlertState(
                    alert_id=alert_id,
                    user_id=user_id,
                    status="pending",
                )
            )
            created += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    has_sufficient_spending_history = any(
        len(group) > MIN_HISTORY
        for group in spending_groups.values()
    )

    return {
        "transactions_analyzed": len(transactions),
        "alerts_created": created,
        "insufficient_history": not has_sufficient_spending_history,
    }