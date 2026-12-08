from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from finapp_common.contracts import GoldInput
from finapp_common.routing import route_batch


def transaction(name, amount, user=None):
    return GoldInput(
        transaction_id=uuid4(), user_id=user or uuid4(), account_key="checking",
        data=date(2026, 12, 1), nome=name, valor=Decimal(amount), description=name,
    )


class FakeNER:
    def __call__(self, names, batch_size):
        return [
            [{"entity_group": "NOME", "start": 0, "end": len(name)}]
            if name in {"João Silva", "Maria Souza"} else []
            for name in names
        ]


class FakeClassifier:
    def __init__(self, label="CASA_SERVIÇOS"):
        self.calls = []
        self.label = label

    def predict(self, frame):
        self.calls.append(frame.to_dict(orient="list"))
        return [self.label] * len(frame)


def test_routes_income_person_expense_person_and_business_expense():
    user = uuid4()
    rows = [
        transaction("João Silva", "-10", user),
        transaction("João Silva", "20", user),
        transaction("Empresa Aurora", "30", user),
        transaction("Mercado Central", "-40", user),
    ]
    classifier = FakeClassifier()
    decisions, people = route_batch(
        rows, FakeNER(), classifier, {"GANHOS", "CASA_SERVICOS"},
        "routing", "1", "run",
    )
    assert [item.category for item in decisions] == [None, "GANHOS", "GANHOS", "CASA_SERVICOS"]
    assert [item.label_source for item in decisions] == ["rule", "rule", "rule", "model"]
    assert people == ["João Silva", "João Silva", None, None]
    assert classifier.calls == [{"description_norm": ["Mercado Central"]}]


def test_single_name_goes_to_expense_classifier():
    classifier = FakeClassifier("SAUDE")
    decisions, people = route_batch(
        [transaction("João", "-12")], FakeNER(), classifier,
        {"GANHOS", "SAUDE"}, "routing", "1", "run",
    )
    assert people == [None]
    assert decisions[0].category == "SAUDE"


def test_rejects_invalid_model_label_and_zero_amount():
    with pytest.raises(ValueError, match="outside the active catalog"):
        route_batch(
            [transaction("Mercado", "-12")], FakeNER(), FakeClassifier("INVALIDO"),
            {"GANHOS", "SAUDE"}, "routing", "1", "run",
        )
    with pytest.raises(ValueError, match="sem valor"):
        transaction("Mercado", "0")
