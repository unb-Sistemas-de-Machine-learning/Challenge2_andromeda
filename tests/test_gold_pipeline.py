from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from finapp_common.contracts import GoldInput
from finapp_common.gold import build_gold_predictions


def test_build_predictions_maps_model_labels_to_transactions():
    transaction = GoldInput(
        transaction_id=uuid4(),
        user_id=uuid4(),
        account_key="checking",
        data=date(2026, 12, 1),
        nome="Mercado",
        valor=Decimal("-12.50"),
        description="Mercado",
    )

    result = build_gold_predictions(
        transactions=[transaction],
        model_output=[{"category": "ALIMENTACAO", "confidence": 0.9}],
        model_name="expense-classifier",
        model_version="1",
        pipeline_run_id="run-1",
        active_categories={"ALIMENTACAO"},
    )

    assert result[0].transaction_id == transaction.transaction_id
    assert result[0].category == "ALIMENTACAO"
    assert result[0].confidence == 0.9
    assert result[0].label_source == "model"


def test_build_predictions_rejects_wrong_count_and_unknown_categories():
    transaction = GoldInput(
        transaction_id=uuid4(),
        user_id=uuid4(),
        account_key="checking",
        data=date(2026, 12, 1),
        nome="Mercado",
        valor=Decimal("-12.50"),
        description="Mercado",
    )
    args = {
        "transactions": [transaction],
        "model_name": "expense-classifier",
        "model_version": "1",
        "pipeline_run_id": "run-1",
        "active_categories": {"ALIMENTACAO"},
    }

    with pytest.raises(ValueError, match="one result per transaction"):
        build_gold_predictions(model_output=[], **args)

    with pytest.raises(ValueError, match="outside the active catalog"):
        build_gold_predictions(model_output=["UNKNOWN"], **args)


def test_build_predictions_rejects_invalid_confidence():
    transaction = GoldInput(
        transaction_id=uuid4(),
        user_id=uuid4(),
        account_key="checking",
        data=date(2026, 12, 1),
        nome="Mercado",
        valor=Decimal("-12.50"),
        description="Mercado",
    )

    with pytest.raises(ValueError):
        build_gold_predictions(
            transactions=[transaction],
            model_output=[{"category": "ALIMENTACAO", "confidence": 1.5}],
            model_name="expense-classifier",
            model_version="1",
            pipeline_run_id="run-1",
            active_categories={"ALIMENTACAO"},
        )


def test_build_predictions_normalizes_legacy_accented_category():
    transaction = GoldInput(
        transaction_id=uuid4(),
        user_id=uuid4(),
        account_key="checking",
        data=date(2026, 12, 1),
        nome="Enel Ceará",
        valor=Decimal("-100.00"),
        description="Enel Ceará",
    )

    result = build_gold_predictions(
        transactions=[transaction],
        model_output=["CASA_SERVIÇOS"],
        model_name="legacy-classifier",
        model_version="1",
        pipeline_run_id="run-legacy",
        active_categories={"CASA_SERVICOS"},
    )

    assert result[0].category == "CASA_SERVICOS"
    assert result[0].label_source == "model"
