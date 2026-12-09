
from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user, get_db
from app.models.ops import AlertState, FinancialAlert, User
from app.services.anomaly_detection import detect_and_persist_anomalies
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(prefix="/alerts", tags=["Alerts"])

Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]

VALID_STATUSES = {"pending", "expected", "resolved"}


@router.get("")
def list_alerts(db: Database, current_user: CurrentUser):
    results = db.execute(
        select(FinancialAlert, AlertState.status, AlertState.updated_at)
        .outerjoin(
            AlertState,
            AlertState.alert_id == FinancialAlert.alert_id,
        )
        .where(FinancialAlert.user_id == current_user.user_id)
        .order_by(FinancialAlert.occurred_at.desc())
    ).all()

    return [
        {
            "alert_id": str(alert.alert_id),
            "type": alert.type,
            "level": alert.level,
            "occurred_at": alert.occurred_at.isoformat(),
            "title": alert.title,
            "description": alert.description,
            "evidence": alert.evidence,
            "transaction_ids": alert.transaction_ids,
            "method": alert.method,
            "status": state_status or "pending",
            "status_updated_at": state_updated_at.isoformat() if state_updated_at else None,
        }
        for alert, state_status, state_updated_at in results
    ]


@router.post("/detect")
def detect_alerts(db: Database, current_user: CurrentUser):
    return detect_and_persist_anomalies(
        db=db,
        user_id=current_user.user_id,
    )


@router.patch("/{alert_id}/status")
def update_alert_status(
    alert_id: UUID,
    status: str,
    db: Database,
    current_user: CurrentUser,
):
    if status not in VALID_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"Status inválido. Valores permitidos: {sorted(VALID_STATUSES)}",
        )

    alert = db.scalar(
        select(FinancialAlert).where(
            FinancialAlert.alert_id == alert_id,
            FinancialAlert.user_id == current_user.user_id,
        )
    )

    if alert is None:
        raise HTTPException(
            status_code=404,
            detail="Alerta não encontrado.",
        )

    state = db.get(AlertState, alert_id)

    if state is None:
        state = AlertState(
            alert_id=alert_id,
            user_id=current_user.user_id,
            status=status,
        )
        db.add(state)
    else:
        state.status = status

    db.commit()

    return {
        "alert_id": str(alert_id),
        "status": status,
    }
