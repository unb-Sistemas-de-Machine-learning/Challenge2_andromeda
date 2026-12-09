from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


def insert_transactions(stack, user_id, rows):
    """Insere transações sintéticas usando a conexão administrativa."""

    from app.models.silver import Transaction

    transaction_ids = []

    with Session(stack["owner"]) as db:
        for row in rows:
            transaction_id = uuid4()
            transaction_ids.append(transaction_id)

            db.add(
                Transaction(
                    transaction_id=transaction_id,
                    import_id=uuid4(),
                    user_id=user_id,
                    tx_date=row["tx_date"],
                    method="CSV",
                    description=row["description"],
                    description_norm=row.get(
                        "description_norm",
                        row["description"].casefold(),
                    ),
                    amount=Decimal(str(row["amount"])),
                    account_key=row.get("account_key", "checking"),
                    tx_hash=uuid4().hex,
                    occurrence=1,
                )
            )

        db.commit()

    return transaction_ids


def insert_alert(stack, user_id):
    """Insere um alerta sintético para testar as rotas da API."""

    from app.models.ops import AlertState, FinancialAlert

    alert_id = uuid4()

    with Session(stack["owner"]) as db:
        alert = FinancialAlert(
            alert_id=alert_id,
            user_id=user_id,
            fingerprint=uuid4().hex,
            type="duplicidade",
            level="verificar",
            occurred_at=date(2026, 12, 8),
            title="Possível cobrança duplicada",
            description="Alerta sintético para teste.",
            evidence={"test": True},
            transaction_ids=[],
            method="CSV",
        )

        db.add(alert)

        # Persiste o alerta antes de criar seu estado,
        # respeitando a chave estrangeira composta.
        db.flush()

        db.add(
            AlertState(
                alert_id=alert_id,
                user_id=user_id,
                status="pending",
            )
        )

        db.commit()

    return alert_id



def test_detects_and_persists_duplicate_transactions(stack):
    """Detecta duplicidade e cria alerta com estado inicial."""

    from app.models.ops import AlertState, FinancialAlert
    from app.services.anomaly_detection import detect_and_persist_anomalies

    user_id = stack["user"]()
    tx_date = date(2026, 12, 1)

    transaction_ids = insert_transactions(
        stack,
        user_id,
        [
            {
                "tx_date": tx_date,
                "description": "Mercado Central",
                "description_norm": "mercado central",
                "amount": "-25.90",
            },
            {
                "tx_date": tx_date,
                "description": "MERCADO CENTRAL",
                "description_norm": "mercado central",
                "amount": "-25.90",
            },
        ],
    )

    with Session(stack["backend"]) as db:
        result = detect_and_persist_anomalies(db, user_id)

    assert result["transactions_analyzed"] == 2
    assert result["alerts_created"] == 1
    assert result["insufficient_history"] is True

    with Session(stack["owner"]) as db:
        alerts = db.scalars(
            select(FinancialAlert).where(
                FinancialAlert.user_id == user_id
            )
        ).all()

        assert len(alerts) == 1

        alert = alerts[0]

        assert alert.type == "duplicidade"
        assert alert.level == "verificar"
        assert alert.evidence["occurrences"] == 2
        assert set(alert.transaction_ids) == {
            str(transaction_id) for transaction_id in transaction_ids
        }

        state = db.get(AlertState, alert.alert_id)

        assert state is not None
        assert state.user_id == user_id
        assert state.status == "pending"


def test_detection_is_idempotent(stack):
    """Executar a detecção novamente não duplica o mesmo alerta."""

    from app.models.ops import FinancialAlert
    from app.services.anomaly_detection import detect_and_persist_anomalies

    user_id = stack["user"]()
    tx_date = date(2026, 12, 2)

    insert_transactions(
        stack,
        user_id,
        [
            {
                "tx_date": tx_date,
                "description": "Farmácia Exemplo",
                "amount": "-80.00",
            },
            {
                "tx_date": tx_date,
                "description": "Farmácia Exemplo",
                "amount": "-80.00",
            },
        ],
    )

    with Session(stack["backend"]) as db:
        first = detect_and_persist_anomalies(db, user_id)

    with Session(stack["backend"]) as db:
        second = detect_and_persist_anomalies(db, user_id)

    assert first["alerts_created"] == 1
    assert second["alerts_created"] == 0

    with Session(stack["owner"]) as db:
        alerts = db.scalars(
            select(FinancialAlert).where(
                FinancialAlert.user_id == user_id
            )
        ).all()

        assert len(alerts) == 1


def test_detects_unusual_spending_after_sufficient_history(stack):
    """Detecta uma compra muito acima das oito observações anteriores."""

    from app.models.ops import FinancialAlert
    from app.services.anomaly_detection import detect_and_persist_anomalies

    user_id = stack["user"]()
    first_day = date(2026, 11, 1)

    rows = [
        {
            "tx_date": first_day + timedelta(days=index),
            "description": "Mercado Exemplo",
            "amount": "-10.00",
        }
        for index in range(8)
    ]

    rows.append(
        {
            "tx_date": first_day + timedelta(days=8),
            "description": "Mercado Exemplo",
            "amount": "-50.00",
        }
    )

    insert_transactions(stack, user_id, rows)

    with Session(stack["backend"]) as db:
        result = detect_and_persist_anomalies(db, user_id)

    assert result["transactions_analyzed"] == 9
    assert result["alerts_created"] == 1
    assert result["insufficient_history"] is False

    with Session(stack["owner"]) as db:
        alerts = db.scalars(
            select(FinancialAlert).where(
                FinancialAlert.user_id == user_id
            )
        ).all()

        assert len(alerts) == 1
        assert alerts[0].type == "compra-incomum"
        assert alerts[0].level == "atencao"
        assert alerts[0].evidence["amount"] == "50.00"
        assert alerts[0].evidence["history_count"] == 8


def test_detection_does_not_cross_user_boundaries(stack):
    """Transações de outro usuário não geram alertas para o usuário consultado."""

    from app.models.ops import FinancialAlert
    from app.services.anomaly_detection import detect_and_persist_anomalies

    target_user = stack["user"]()
    other_user = stack["user"]()

    tx_date = date(2026, 12, 3)

    insert_transactions(
        stack,
        other_user,
        [
            {
                "tx_date": tx_date,
                "description": "Loja Exemplo",
                "amount": "-40.00",
            },
            {
                "tx_date": tx_date,
                "description": "Loja Exemplo",
                "amount": "-40.00",
            },
        ],
    )

    with Session(stack["backend"]) as db:
        result = detect_and_persist_anomalies(db, target_user)

    assert result["transactions_analyzed"] == 0
    assert result["alerts_created"] == 0
    assert result["insufficient_history"] is True

    with Session(stack["owner"]) as db:
        alerts = db.scalars(select(FinancialAlert)).all()
        assert alerts == []


def test_alert_api_enforces_ownership_and_updates_status(api, stack):
    """A API lista somente alertas próprios e impede alteração de terceiros."""

    client, user_id = api
    other_user = stack["user"]()

    own_alert_id = insert_alert(stack, user_id)
    other_alert_id = insert_alert(stack, other_user)

    response = client.get("/alerts")

    assert response.status_code == 200

    alerts = response.json()

    assert len(alerts) == 1
    assert alerts[0]["alert_id"] == str(own_alert_id)
    assert alerts[0]["status"] == "pending"

    # Um usuário não pode alterar o estado de um alerta de terceiros.
    response = client.patch(
        f"/alerts/{other_alert_id}/status",
        params={"status": "resolved"},
    )

    assert response.status_code == 404

    # O próprio usuário pode atualizar seu alerta.
    response = client.patch(
        f"/alerts/{own_alert_id}/status",
        params={"status": "resolved"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "resolved"

    response = client.get("/alerts")

    assert response.status_code == 200
    assert response.json()[0]["status"] == "resolved"

def test_detect_endpoint_generates_alerts_and_is_idempotent(api, stack):
    """O endpoint executa a detecção e não duplica alertas."""

    client, user_id = api

    tx_date = date(2026, 12, 4)

    insert_transactions(
        stack,
        user_id,
        [
            {
                "tx_date": tx_date,
                "description": "Mercado Teste API",
                "amount": "-35.00",
            },
            {
                "tx_date": tx_date,
                "description": "Mercado Teste API",
                "amount": "-35.00",
            },
        ],
    )

    first = client.post("/alerts/detect")

    assert first.status_code == 200
    assert first.json()["transactions_analyzed"] == 2
    assert first.json()["alerts_created"] == 1

    second = client.post("/alerts/detect")

    assert second.status_code == 200
    assert second.json()["alerts_created"] == 0

    response = client.get("/alerts")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["type"] == "duplicidade"
    assert response.json()[0]["status"] == "pending"

def test_insufficient_history_uses_merchant_groups(stack):
    """Histórico total não significa histórico suficiente por estabelecimento."""

    from app.services.anomaly_detection import detect_and_persist_anomalies

    user_id = stack["user"]()
    first_day = date(2026, 11, 1)

    rows = []

    for merchant in ("Mercado A", "Mercado B"):
        for index in range(4):
            rows.append({
                "tx_date": first_day + timedelta(days=index),
                "description": merchant,
                "amount": "-20.00",
            })

    insert_transactions(stack, user_id, rows)

    with Session(stack["backend"]) as db:
        result = detect_and_persist_anomalies(db, user_id)

    assert result["transactions_analyzed"] == 8
    assert result["alerts_created"] == 0
    assert result["insufficient_history"] is True