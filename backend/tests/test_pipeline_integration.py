import json

import pytest

from app.schemas.analysis_request import AnalysisRequest
from app.schemas.common import EvidenceType, SolutionStatus, Subject, Verdict
from app.schemas.independent_solution import IndependentSolution
from app.services import pipeline as pipeline_module
from tests.fakes import FakeLLMProvider

PROBLEM_IR_RESPONSE = json.dumps(
    {
        "objects": [{"id": "f", "type": "QuadraticFunction", "domain": "Real", "description": "이차함수"}],
        "variables": [],
        "constraints": [
            {"id": "c1", "natural_language": "f(0)=1", "formal": "Eq(f(0),1)", "kind": "equation", "source_span": "f(0)=1"},
            {"id": "c2", "natural_language": "f(1)=4", "formal": "Eq(f(1),4)", "kind": "equation", "source_span": "f(1)=4"},
        ],
        "query": {"natural_language": "f(2)의 값을 구하여라", "formal": "evaluate(f, 2)", "answer_type": "Real"},
        "ambiguities": [],
        "parse_warnings": [],
    },
    ensure_ascii=False,
)


def _solved_independent_solution(final_answer: str) -> str:
    return json.dumps(
        {
            "status": "solved",
            "strategy": "조건을 이용해 f를 구한 뒤 대입",
            "steps": [
                {
                    "index": 1,
                    "statement": "f(0)=1, f(1)=4 조건을 사용해 f를 결정한다.",
                    "expressions": [],
                    "depends_on_constraints": ["c1", "c2"],
                }
            ],
            "final_answer": final_answer,
            "answer_normalized": final_answer,
            "self_check": "대입하여 확인함",
            "uncertainties": [],
        },
        ensure_ascii=False,
    )


def _fixture_request(solution_text: str = "해설", provided_answer: str = "9") -> AnalysisRequest:
    return AnalysisRequest(
        problem_text="최고차항의 계수가 1인 이차함수 f(x)가 f(0)=1, f(1)=4를 만족할 때 f(2)의 값을 구하여라.",
        solution_text=solution_text,
        provided_answer=provided_answer,
        subject=Subject.MATH_2,
    )


def _install_fake_provider(monkeypatch, responses: dict[str, str]) -> FakeLLMProvider:
    fake = FakeLLMProvider(responses)
    monkeypatch.setattr(pipeline_module, "get_llm_provider", lambda: fake)
    return fake


@pytest.mark.asyncio
async def test_scenario_all_correct_yields_pass(monkeypatch):
    solution_review = json.dumps(
        {
            "steps": [
                {
                    "index": 1,
                    "original_text": "f(x)=x^2+2x+1로 두면 f(0)=1, f(1)=4이다.",
                    "normalized_claim": "f(x)=x^2+2x+1",
                    "status": "valid",
                    "reason": "c1, c2에서 직접 따라온다.",
                    "depends_on": ["c1", "c2"],
                    "evidence_type": "LLM_JUDGMENT",
                    "sympy_check_candidate": None,
                }
            ],
            "first_suspected_error_step": None,
            "missing_justifications": [],
            "unused_condition_candidates": [],
            "overall_notes": [],
        },
        ensure_ascii=False,
    )
    _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": _solved_independent_solution("9"),
            "solution_review": solution_review,
        },
    )

    result = await pipeline_module.run_analysis_pipeline(
        _fixture_request(provided_answer="9"), analysis_id="test-pass"
    )

    assert result.verdict == Verdict.PASS_
    assert result.answer_comparison.matched is True
    assert result.failures == []


@pytest.mark.asyncio
async def test_scenario_sign_error_refuted_by_sympy_yields_likely_error(monkeypatch):
    """중간 계산에 명백한 부호 오류가 있는 해설: (x-1)^2 = x^2+2x+1 이라는 거짓 주장을
    SymPy가 직접 반증하므로 LIKELY_ERROR가 되어야 한다."""
    solution_review = json.dumps(
        {
            "steps": [
                {
                    "index": 1,
                    "original_text": "(x-1)^2 = x^2+2x+1 이므로 ...",
                    "normalized_claim": "(x-1)^2 = x^2+2x+1",
                    "status": "valid",
                    "reason": "전개 공식 적용",
                    "depends_on": [],
                    "evidence_type": "LLM_JUDGMENT",
                    "sympy_check_candidate": {
                        "kind": "equivalence",
                        "lhs": "(x-1)**2",
                        "rhs": "x**2 + 2*x + 1",
                        "assumptions": [],
                    },
                }
            ],
            "first_suspected_error_step": None,
            "missing_justifications": [],
            "unused_condition_candidates": [],
            "overall_notes": [],
        },
        ensure_ascii=False,
    )
    _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": _solved_independent_solution("9"),
            "solution_review": solution_review,
        },
    )

    result = await pipeline_module.run_analysis_pipeline(
        _fixture_request(provided_answer="9"), analysis_id="test-sign-error"
    )

    assert result.verdict == Verdict.LIKELY_ERROR
    assert result.verification_results[0].outcome == "refuted"
    # LLM이 스스로 LLM_JUDGMENT라 주장했더라도, 실제 반증되었으므로 SYMPY_REFUTED로 격상되어야 한다.
    assert result.solution_review.steps[0].evidence_type.value == "SYMPY_REFUTED"


@pytest.mark.asyncio
async def test_scenario_correct_answer_but_logical_leap_yields_review_required(monkeypatch):
    solution_review = json.dumps(
        {
            "steps": [
                {
                    "index": 1,
                    "original_text": "f(0)=1, f(1)=4",
                    "normalized_claim": "f(0)=1, f(1)=4",
                    "status": "valid",
                    "reason": "조건 그대로",
                    "depends_on": ["c1", "c2"],
                    "evidence_type": "LLM_JUDGMENT",
                    "sympy_check_candidate": None,
                },
                {
                    "index": 2,
                    "original_text": "따라서 f(2)=9이다.",
                    "normalized_claim": "f(2)=9",
                    "status": "insufficient_justification",
                    "reason": "f를 구체적으로 구하는 과정 없이 결론으로 건너뛴다.",
                    "depends_on": [],
                    "evidence_type": "LLM_JUDGMENT",
                    "sympy_check_candidate": None,
                },
            ],
            "first_suspected_error_step": 2,
            "missing_justifications": ["f(x)의 구체적인 형태를 구하는 과정이 생략됨"],
            "unused_condition_candidates": [],
            "overall_notes": [],
        },
        ensure_ascii=False,
    )
    _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": _solved_independent_solution("9"),
            "solution_review": solution_review,
        },
    )

    result = await pipeline_module.run_analysis_pipeline(
        _fixture_request(provided_answer="9"), analysis_id="test-review-required"
    )

    assert result.verdict == Verdict.REVIEW_REQUIRED
    assert result.answer_comparison.matched is True
    assert result.solution_review.first_suspected_error_step == 2


@pytest.mark.asyncio
async def test_scenario_unsolved_independent_solution_yields_inconclusive(monkeypatch):
    independent_solution = json.dumps(
        {
            "status": "unsolved",
            "strategy": None,
            "steps": [],
            "final_answer": None,
            "answer_normalized": None,
            "self_check": None,
            "uncertainties": ["문제의 조건만으로는 f가 유일하게 결정되지 않는 것으로 보인다."],
        },
        ensure_ascii=False,
    )
    solution_review = json.dumps(
        {
            "steps": [],
            "first_suspected_error_step": None,
            "missing_justifications": [],
            "unused_condition_candidates": [],
            "overall_notes": ["독립 풀이가 없어 비교할 수 없다."],
        },
        ensure_ascii=False,
    )
    _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": independent_solution,
            "solution_review": solution_review,
        },
    )

    result = await pipeline_module.run_analysis_pipeline(
        _fixture_request(provided_answer="9"), analysis_id="test-inconclusive"
    )

    assert result.verdict == Verdict.INCONCLUSIVE


@pytest.mark.asyncio
async def test_independent_solver_never_receives_solution_text_or_provided_answer(monkeypatch):
    """section 2.1 핵심 회귀 테스트: 독립 풀이 provider 호출 payload에 해설/정답이 절대
    포함되어서는 안 된다."""
    secret_solution = "이것은 절대 유출되면 안 되는 해설 텍스트 SECRET_SOLUTION_MARKER 입니다."
    secret_answer = "SECRET_ANSWER_MARKER_42"

    fake = _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": _solved_independent_solution("9"),
            "solution_review": json.dumps(
                {
                    "steps": [],
                    "first_suspected_error_step": None,
                    "missing_justifications": [],
                    "unused_condition_candidates": [],
                    "overall_notes": [],
                },
                ensure_ascii=False,
            ),
        },
    )

    await pipeline_module.run_analysis_pipeline(
        _fixture_request(solution_text=secret_solution, provided_answer=secret_answer),
        analysis_id="test-no-leakage",
    )

    independent_solver_calls = [
        call for call in fake.calls if "IndependentSolution" in call["system_prompt"]
    ]
    assert len(independent_solver_calls) == 1
    call = independent_solver_calls[0]
    assert secret_solution not in call["system_prompt"]
    assert secret_solution not in call["user_prompt"]
    assert secret_answer not in call["system_prompt"]
    assert secret_answer not in call["user_prompt"]

    # 반대로 해설 검토 단계에는 당연히 전달되어야 한다.
    review_calls = [call for call in fake.calls if "SolutionReview" in call["system_prompt"]]
    assert len(review_calls) == 1
    assert secret_solution in review_calls[0]["user_prompt"]
    assert secret_answer in review_calls[0]["user_prompt"]


@pytest.mark.asyncio
async def test_no_solution_text_skips_review_stage_and_still_yields_pass(monkeypatch):
    """해설(solution_text)은 선택 입력이다. 생략해도 문제 IR/독립 풀이/정답 비교/판정은
    정상 동작해야 하고, 해설 검토 단계는 실패가 아니라 건너뛴 것으로 처리되어야 한다."""
    fake = _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": _solved_independent_solution("9"),
            # "solution_review"는 의도적으로 넣지 않는다: 만약 파이프라인이 실수로 이
            # 단계를 호출한다면 KeyError로 바로 드러난다.
        },
    )

    result = await pipeline_module.run_analysis_pipeline(
        _fixture_request(solution_text=None, provided_answer="9"), analysis_id="test-no-solution"
    )

    assert result.verdict == Verdict.PASS_
    assert result.solution_review is None
    assert result.failures == []
    review_calls = [call for call in fake.calls if "SolutionReview" in call["system_prompt"]]
    assert review_calls == []


@pytest.mark.asyncio
async def test_stream_emits_events_in_order_and_skips_solution_review_when_absent(monkeypatch):
    fake = _install_fake_provider(
        monkeypatch,
        {
            "problem_ir": PROBLEM_IR_RESPONSE,
            "independent_solution": _solved_independent_solution("9"),
        },
    )

    events = [
        event
        async for event in pipeline_module.stream_analysis_pipeline(
            _fixture_request(solution_text=None, provided_answer="9"), analysis_id="test-stream"
        )
    ]

    assert events[0] == {"type": "stage_start", "stage": "problem_ir", "label": "문제 구조화"}
    types_and_stages = [(e["type"], e.get("stage")) for e in events]
    assert ("stage_complete", "problem_ir") in types_and_stages
    assert ("stage_complete", "independent_solution") in types_and_stages
    assert ("stage_skipped", "solution_review") in types_and_stages
    assert ("stage_complete", "verdict") in types_and_stages
    assert events[-1]["type"] == "result"
    assert events[-1]["result"].verdict == Verdict.PASS_
    assert fake.calls  # provider가 실제로 호출됐는지(가짜 진행률이 아님을 뒷받침)


def test_compare_answers_uncertain_status_does_not_claim_sympy_verified():
    """독립 풀이가 스스로 확신하지 못한 채(uncertain) 내놓은 서술형 답('undetermined' 등)이
    provided_answer와 우연히 다르게 파싱되더라도, SYMPY_VERIFIED로 과대 표기해서는 안 된다."""
    independent = IndependentSolution(
        status=SolutionStatus.UNCERTAIN,
        final_answer="undetermined",
        answer_normalized="undetermined",
    )
    comparison = pipeline_module._compare_answers("0", independent)
    assert comparison.matched is False
    assert comparison.evidence_type == EvidenceType.UNVERIFIED


def test_compare_answers_solved_status_still_claims_sympy_verified():
    independent = IndependentSolution(
        status=SolutionStatus.SOLVED, final_answer="9", answer_normalized="9"
    )
    comparison = pipeline_module._compare_answers("9", independent)
    assert comparison.matched is True
    assert comparison.evidence_type == EvidenceType.SYMPY_VERIFIED
