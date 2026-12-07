import unittest

from app.perfil import PERGUNTAS, classificar_respostas
from app.modules.profiles.schemas import AssessmentIn
from pydantic import ValidationError


class QuestionnaireTests(unittest.TestCase):
    def test_requires_exactly_one_answer_per_question(self):
        with self.assertRaises(ValueError):
            classificar_respostas([1] * (len(PERGUNTAS) - 1))

    def test_fewer_than_ten_valid_answers_are_insufficient(self):
        result = classificar_respostas([1] * 9 + [None] * (len(PERGUNTAS) - 9))

        self.assertEqual(result["status"], "insuficiente")
        self.assertEqual(result["respostas_validas"], 9)

    def test_close_scores_are_reported_as_mixed(self):
        answers = [1, 2] * 5 + [None] * (len(PERGUNTAS) - 10)

        result = classificar_respostas(answers)

        self.assertEqual(result["status"], "misto")
        self.assertEqual(result["principal"], "Construtor")
        self.assertEqual(result["secundario"], "Camaleão")

    def test_payload_rejects_out_of_range_answers(self):
        answers = [1] * len(PERGUNTAS)
        answers[4] = 6

        with self.assertRaises(ValidationError):
            AssessmentIn(respostas=answers)

    def test_payload_converts_zero_to_unanswered(self):
        payload = AssessmentIn(respostas=[0] + [1] * (len(PERGUNTAS) - 1))

        self.assertIsNone(payload.respostas[0])


if __name__ == "__main__":
    unittest.main()
