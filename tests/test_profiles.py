import pytest
from pydantic import ValidationError

from app.schemas.profiles import AssessmentIn
from app.services.profile_questionnaire import (
    PERGUNTAS,
    classificar_respostas,
)


def test_questionnaire_requires_twenty_answers():
    with pytest.raises(ValidationError):
        AssessmentIn(respostas=[1] * (len(PERGUNTAS) - 1))


def test_zero_is_normalized_to_unanswered_and_booleans_are_rejected():
    payload = AssessmentIn(respostas=[0] + [1] * (len(PERGUNTAS) - 1))
    assert payload.respostas[0] is None

    answers = [1] * len(PERGUNTAS)
    answers[0] = True
    with pytest.raises(ValidationError):
        AssessmentIn(respostas=answers)


def test_fewer_than_ten_valid_answers_are_insufficient():
    result = classificar_respostas([1] * 9 + [None] * 11)

    assert result["status"] == "insuficiente"
    assert result["respostas_validas"] == 9


def test_close_scores_are_reported_as_mixed():
    result = classificar_respostas([1, 2] * 5 + [None] * 10)

    assert result["status"] == "misto"
    assert result["principal"] == "Construtor"
    assert result["secundario"] == "Camaleão"
