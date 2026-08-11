import json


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


def test_create_analysis_without_solution_text_is_accepted(client):
    """해설(solution_text)은 선택 입력이다."""
    payload = {"problem_text": "f(3)=0 일 때 f(1)의 값은?", "provided_answer": "5"}
    response = client.post("/api/v1/analyses", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["solution_review"] is None


def test_create_analysis_stream_emits_ndjson_progress_events(client):
    """실제 파이프라인 진행 상황을 실시간으로 보여주기 위한 스트리밍 endpoint.
    가짜 진행률이 아니라 각 단계가 실제로 끝날 때만 이벤트가 나가야 한다."""
    payload = {
        "problem_text": "f(3)=0 일 때 f(1)의 값은?",
        "solution_text": "f(3)=0이므로 f(1)=5이다.",
        "provided_answer": "5",
    }
    with client.stream("POST", "/api/v1/analyses/stream", json=payload) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/x-ndjson")
        lines = [json.loads(line) for line in response.iter_lines() if line]

    assert lines[0]["type"] == "created"
    analysis_id = lines[0]["analysis_id"]

    types = [line["type"] for line in lines]
    assert "stage_start" in types
    assert "stage_complete" in types
    assert types[-1] == "result"

    result_line = lines[-1]["result"]
    assert result_line["analysis_id"] == analysis_id
    assert result_line["status"] == "completed"

    # 스트리밍 endpoint도 일반 endpoint와 동일하게 DB에 결과를 저장해야 한다.
    got = client.get(f"/api/v1/analyses/{analysis_id}")
    assert got.status_code == 200
    assert got.json()["verdict"] == result_line["verdict"]
