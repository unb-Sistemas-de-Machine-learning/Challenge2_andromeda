def test_profile_assessments_persist_current_profile_and_history(api):
    client, user_id = api

    questionnaire = client.get("/profiles/questionnaire")
    assert questionnaire.status_code == 200
    assert questionnaire.json()["versao"] == "v1"
    assert len(questionnaire.json()["perguntas"]) == 20

    first = client.post(
        "/profiles/assessments",
        json={"respostas": [1] * 10 + [None] * 10},
    )
    assert first.status_code == 201
    assert first.json()["result"]["status"] == "classificado"

    current = client.get("/profiles/me")
    assert current.status_code == 200
    assert current.json()["user_id"] == str(user_id)
    assert current.json()["data"]["principal"] == "Construtor"

    second = client.post(
        "/profiles/assessments",
        json={"respostas": [2] * 20},
    )
    assert second.status_code == 201

    history = client.get("/profiles/assessments?limit=10")
    assert history.status_code == 200
    assert len(history.json()) == 2
    assert {item["assessment_id"] for item in history.json()} == {
        first.json()["assessment_id"],
        second.json()["assessment_id"],
    }
    assert client.get("/profiles/me").json()["data"]["principal"] == "Camaleão"


def test_profile_assessment_rejects_invalid_payload(api):
    client, _ = api

    response = client.post(
        "/profiles/assessments",
        json={"respostas": [6] * 20},
    )

    assert response.status_code == 422
