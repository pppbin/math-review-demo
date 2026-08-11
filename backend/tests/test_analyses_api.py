def test_create_analysis_with_mock_provider_is_honestly_inconclusive(client):
    """MockLLMProvider는 실제로 풀이하지 않으므로, 파이프라인은 결과를 지어내지 않고
    독립 풀이가 unsolved라는 사실에 근거해 INCONCLUSIVE를 반환해야 한다."""
    payload = {
        "problem_text": "f(3)=0 일 때 f(1)의 값은?",
        "solution_text": "f(3)=0이므로 f(1)=5이다.",
        "provided_answer": "5",
        "subject": "미적분",
    }
    response = client.post("/api/v1/analyses", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["verdict"] == "INCONCLUSIVE"
    assert body["independent_solution"]["status"] == "unsolved"
    assert body["failures"] == []
    assert body["model_info"]["provider"] == "mock"


def test_create_analysis_rejects_missing_fields(client):
    response = client.post("/api/v1/analyses", json={"problem_text": "문제"})
    assert response.status_code == 422


def test_get_and_list_and_delete_analysis(client):
    payload = {
        "problem_text": "문제",
        "solution_text": "해설",
        "provided_answer": "1",
    }
    created = client.post("/api/v1/analyses", json=payload).json()
    analysis_id = created["analysis_id"]

    got = client.get(f"/api/v1/analyses/{analysis_id}")
    assert got.status_code == 200
    assert got.json()["analysis_id"] == analysis_id

    listed = client.get("/api/v1/analyses")
    assert listed.status_code == 200
    assert any(item["analysis_id"] == analysis_id for item in listed.json())

    deleted = client.delete(f"/api/v1/analyses/{analysis_id}")
    assert deleted.status_code == 204

    missing = client.get(f"/api/v1/analyses/{analysis_id}")
    assert missing.status_code == 404
