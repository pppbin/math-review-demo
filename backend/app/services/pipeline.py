"""분석 파이프라인 조립 지점 (section 7의 단계 A~F).

    A. 입력 검증 및 정규화 — schemas.AnalysisRequest가 이미 처리
    B. 문제 IR 생성 — 문제 원문만 LLM에 전달
    C. 독립 풀이 — 문제 원문과 IR만 전달. solution_text/provided_answer는 절대 전달하지 않는다
    D. 해설 검토 — 해설(solution_text)이 제공된 경우에만 실행. 문제, IR, 해설, 정답, 독립
       풀이를 함께 전달한다. 해설은 선택 입력이므로 없으면 이 단계를 건너뛴다(실패 아님).
    E. SymPy 검증 — services.sympy_verifier 사용. 화이트리스트 밖 연산은 unsupported로 기록
    F. 판정 종합 — services.verdict의 규칙 기반 함수 사용. LLM에 최종 판정을 맡기지 않는다

각 단계는 별도의 모델 호출로 분리되어 있다. 모델 응답은 Pydantic 스키마로 검증하고,
실패하면 동일 스키마로 1회 재시도한 뒤 그래도 실패하면 AnalysisFailure로 정직하게
기록한다(임의의 정규식으로 JSON을 복구하지 않는다).

`stream_analysis_pipeline()`은 각 단계가 시작/완료/실패/건너뜀될 때마다 진행 상황
이벤트를 실시간으로 yield하는 async generator다(실제 진행 과정을 그대로 보여주기
위함이며, 가짜 진행률이 아니다). `run_analysis_pipeline()`은 이 제너레이터를 소비해
최종 결과만 반환하는 얇은 래퍼로, 스트리밍이 필요 없는 호출자를 위해 유지한다.
"""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Literal, TypedDict

import json

from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.llm.base import LLMProvider, LLMProviderError, get_llm_provider
from app.schemas.analysis_request import AnalysisRequest
from app.schemas.analysis_result import (
    AnalysisFailure,
    AnalysisResult,
    AnswerComparison,
    ConditionUsage,
    ModelInfo,
    VerificationResult,
)
from app.schemas.common import AnalysisStatus, EvidenceType, SolutionStatus
from app.schemas.independent_solution import IndependentSolution
from app.schemas.problem_ir import ProblemIR
from app.schemas.solution_review import SolutionReview
from app.services.sympy_verifier import normalize_answer, verify_candidate
from app.services.verdict import determine_verdict

PROMPT_VERSION = "v1"

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _load_prompt(filename: str) -> str:
    return (_PROMPTS_DIR / filename).read_text(encoding="utf-8")


PROBLEM_IR_PROMPT = _load_prompt("problem_ir.md")
INDEPENDENT_SOLVER_PROMPT = _load_prompt("independent_solver.md")
SOLUTION_REVIEWER_PROMPT = _load_prompt("solution_reviewer.md")

_RETRY_NOTE = (
    "\n\n[이전 응답이 요구된 JSON 스키마를 따르지 않았습니다. "
    "설명이나 코드 블록 표시 없이, 스키마에 맞는 JSON 객체만 다시 반환하세요.]"
)

_MAX_ATTEMPTS = 2

StageName = Literal["problem_ir", "independent_solution", "solution_review", "sympy_verification", "verdict"]

STAGE_LABELS: dict[StageName, str] = {
    "problem_ir": "문제 구조화",
    "independent_solution": "독립 풀이",
    "solution_review": "해설 검토",
    "sympy_verification": "SymPy 검증",
    "verdict": "판정 종합",
}


class PipelineEvent(TypedDict, total=False):
    type: Literal["stage_start", "stage_complete", "stage_failed", "stage_skipped", "result"]
    stage: StageName
    label: str
    detail: str
    message: str
    reason: str
    result: AnalysisResult


def _event(type_: str, stage: StageName, **extra: Any) -> PipelineEvent:
    event: PipelineEvent = {"type": type_, "stage": stage, "label": STAGE_LABELS[stage]}  # type: ignore[typeddict-item]
    event.update(extra)  # type: ignore[typeddict-item]
    return event


async def _call_structured(
    provider: LLMProvider,
    *,
    stage: str,
    system_prompt: str,
    user_prompt: str,
    schema: type[BaseModel],
) -> tuple[BaseModel | None, AnalysisFailure | None]:
    """provider를 호출하고 응답을 schema로 검증한다.

    JSON 파싱 또는 스키마 검증에 실패하면 정규식으로 복구를 시도하지 않고,
    동일 스키마를 첨부한 채로 1회만 재시도한다. 그래도 실패하면 실패를 숨기지
    않고 AnalysisFailure로 반환한다.
    """
    current_user_prompt = user_prompt
    last_error_message = ""
    for attempt in range(_MAX_ATTEMPTS):
        try:
            raw = await provider.complete(system_prompt=system_prompt, user_prompt=current_user_prompt)
        except LLMProviderError as exc:
            last_error_message = str(exc)
            if attempt == _MAX_ATTEMPTS - 1:
                return None, AnalysisFailure(
                    stage=stage, code="LLM_CALL_FAILED", message=last_error_message, retryable=True
                )
            continue

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            last_error_message = f"모델 응답이 JSON이 아닙니다: {exc}"
            current_user_prompt = user_prompt + _RETRY_NOTE
            continue

        try:
            return schema.model_validate(data), None
        except ValidationError as exc:
            last_error_message = f"모델 응답이 스키마를 따르지 않습니다: {exc}"
            current_user_prompt = user_prompt + _RETRY_NOTE
            continue

    return None, AnalysisFailure(
        stage=stage, code="SCHEMA_VALIDATION_FAILED", message=last_error_message, retryable=False
    )


def _build_independent_solver_user_prompt(problem_text: str, problem_ir: ProblemIR) -> str:
    """독립 풀이 프롬프트. 문제 원문과 IR만 포함한다.

    solution_text와 provided_answer는 이 함수의 인자에도, 반환값에도 절대 포함되지
    않는다(section 2.1). 회귀 테스트(tests/test_pipeline_integration.py)로 고정한다.
    """
    ir_json = problem_ir.model_dump_json()
    return f"[문제 원문]\n{problem_text}\n\n[문제 IR]\n{ir_json}"


def _build_solution_review_user_prompt(
    request: AnalysisRequest,
    problem_ir: ProblemIR,
    independent_solution: IndependentSolution,
) -> str:
    return (
        f"[문제 원문]\n{request.problem_text}\n\n"
        f"[문제 IR]\n{problem_ir.model_dump_json()}\n\n"
        f"[제공된 해설]\n{request.solution_text}\n\n"
        f"[제공된 정답]\n{request.provided_answer}\n\n"
        f"[독립 풀이]\n{independent_solution.model_dump_json()}"
    )


def _reconcile_step_evidence(
    solution_review: SolutionReview, verification_results: list[VerificationResult]
) -> None:
    """LLM이 스스로 SYMPY_VERIFIED/SYMPY_REFUTED라고 주장해도, 실제로 우리
    검증기가 확인하지 못했다면 LLM_JUDGMENT로 낮춘다(section 2.4)."""
    result_by_id = {v.id: v for v in verification_results}
    for step in solution_review.steps:
        result = result_by_id.get(f"step-{step.index}")
        if result is not None and result.outcome == "verified":
            step.evidence_type = EvidenceType.SYMPY_VERIFIED
        elif result is not None and result.outcome == "refuted":
            step.evidence_type = EvidenceType.SYMPY_REFUTED
        elif step.evidence_type in (EvidenceType.SYMPY_VERIFIED, EvidenceType.SYMPY_REFUTED):
            step.evidence_type = EvidenceType.LLM_JUDGMENT


def _compare_answers(
    provided_answer: str, independent_solution: IndependentSolution | None
) -> AnswerComparison:
    if independent_solution is None or independent_solution.status == SolutionStatus.UNSOLVED:
        return AnswerComparison(provided=provided_answer, evidence_type=EvidenceType.UNVERIFIED)

    candidate = independent_solution.answer_normalized or independent_solution.final_answer
    if not candidate:
        return AnswerComparison(provided=provided_answer, evidence_type=EvidenceType.UNVERIFIED)

    norm_provided = normalize_answer(provided_answer)
    norm_independent = normalize_answer(candidate)
    if norm_provided is None or norm_independent is None:
        return AnswerComparison(
            provided=provided_answer,
            independent=candidate,
            method="symbolic_normalization",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    # 독립 풀이가 스스로 확신하지 못한(uncertain) 상태라면, 그 답을 SymPy로 비교했다는
    # 사실만으로 강한 근거(SYMPY_VERIFIED)를 주장하지 않는다. "결정되지 않음" 같은
    # 서술이 SymPy 파서에서 우연히 유효한 기호로 취급되어, 마치 확실히 검증된 수치
    # 비교처럼 보이는 것을 막기 위함이다.
    evidence_type = (
        EvidenceType.SYMPY_VERIFIED
        if independent_solution.status == SolutionStatus.SOLVED
        else EvidenceType.UNVERIFIED
    )
    return AnswerComparison(
        provided=provided_answer,
        independent=candidate,
        matched=norm_provided == norm_independent,
        method="symbolic_normalization",
        evidence_type=evidence_type,
    )


def _compute_condition_usage(
    problem_ir: ProblemIR | None,
    independent_solution: IndependentSolution | None,
    solution_review: SolutionReview | None,
) -> list[ConditionUsage]:
    if problem_ir is None:
        return []
    used_in_independent: set[str] = set()
    if independent_solution is not None:
        for step in independent_solution.steps:
            used_in_independent.update(step.depends_on_constraints)
    used_in_review: set[str] = set()
    if solution_review is not None:
        for step in solution_review.steps:
            used_in_review.update(step.depends_on)
    return [
        ConditionUsage(
            constraint_id=c.id,
            used_in_independent_solution=c.id in used_in_independent,
            used_in_solution_review=c.id in used_in_review,
            evidence_type=EvidenceType.HEURISTIC,
        )
        for c in problem_ir.constraints
    ]


async def stream_analysis_pipeline(
    request: AnalysisRequest, analysis_id: str
) -> AsyncIterator[PipelineEvent]:
    settings = get_settings()
    provider = get_llm_provider()
    failures: list[AnalysisFailure] = []

    # B. 문제 IR — 문제 원문만 전달
    yield _event("stage_start", "problem_ir")
    problem_ir_model, ir_failure = await _call_structured(
        provider,
        stage="problem_ir",
        system_prompt=PROBLEM_IR_PROMPT,
        user_prompt=request.problem_text,
        schema=ProblemIR,
    )
    problem_ir = problem_ir_model if isinstance(problem_ir_model, ProblemIR) else None
    if ir_failure:
        failures.append(ir_failure)
        yield _event("stage_failed", "problem_ir", message=ir_failure.message)
    else:
        assert problem_ir is not None
        yield _event(
            "stage_complete",
            "problem_ir",
            detail=f"조건 {len(problem_ir.constraints)}개, 변수 {len(problem_ir.variables)}개 추출",
        )

    # C. 독립 풀이 — 문제 원문 + IR만 전달, 해설/정답은 절대 전달하지 않는다
    independent_solution: IndependentSolution | None = None
    if problem_ir is not None:
        yield _event("stage_start", "independent_solution")
        solution_model, solve_failure = await _call_structured(
            provider,
            stage="independent_solution",
            system_prompt=INDEPENDENT_SOLVER_PROMPT,
            user_prompt=_build_independent_solver_user_prompt(request.problem_text, problem_ir),
            schema=IndependentSolution,
        )
        independent_solution = (
            solution_model if isinstance(solution_model, IndependentSolution) else None
        )
        if solve_failure:
            failures.append(solve_failure)
            yield _event("stage_failed", "independent_solution", message=solve_failure.message)
        else:
            assert independent_solution is not None
            yield _event(
                "stage_complete",
                "independent_solution",
                detail=f"status={independent_solution.status.value}"
                + (
                    f", 답={independent_solution.final_answer}"
                    if independent_solution.final_answer
                    else ""
                ),
            )
    else:
        yield _event("stage_skipped", "independent_solution", reason="문제 구조화 실패로 진행할 수 없음")

    # D. 해설 검토 — 해설은 선택 입력이다. 없으면 건너뛴다(실패 아님).
    solution_review: SolutionReview | None = None
    solution_provided = bool(request.solution_text)
    if not solution_provided:
        yield _event("stage_skipped", "solution_review", reason="해설이 제공되지 않음")
    elif problem_ir is not None and independent_solution is not None:
        yield _event("stage_start", "solution_review")
        review_model, review_failure = await _call_structured(
            provider,
            stage="solution_review",
            system_prompt=SOLUTION_REVIEWER_PROMPT,
            user_prompt=_build_solution_review_user_prompt(request, problem_ir, independent_solution),
            schema=SolutionReview,
        )
        solution_review = review_model if isinstance(review_model, SolutionReview) else None
        if review_failure:
            failures.append(review_failure)
            yield _event("stage_failed", "solution_review", message=review_failure.message)
        else:
            assert solution_review is not None
            yield _event(
                "stage_complete", "solution_review", detail=f"{len(solution_review.steps)}단계 검토"
            )
    else:
        yield _event("stage_skipped", "solution_review", reason="이전 단계 실패로 진행할 수 없음")

    # E. SymPy 검증
    verification_results: list[VerificationResult] = []
    if solution_review is not None:
        yield _event("stage_start", "sympy_verification")
        for step in solution_review.steps:
            if step.sympy_check_candidate is not None:
                verification_results.append(
                    verify_candidate(f"step-{step.index}", step.sympy_check_candidate)
                )
        _reconcile_step_evidence(solution_review, verification_results)
        verified = sum(1 for v in verification_results if v.outcome == "verified")
        refuted = sum(1 for v in verification_results if v.outcome == "refuted")
        yield _event(
            "stage_complete",
            "sympy_verification",
            detail=f"검증 {verified}건, 반증 {refuted}건, 총 후보 {len(verification_results)}건",
        )
    else:
        yield _event("stage_skipped", "sympy_verification", reason="검증할 해설 단계가 없음")

    answer_comparison = _compare_answers(request.provided_answer, independent_solution)
    condition_usage = _compute_condition_usage(problem_ir, independent_solution, solution_review)

    # F. 판정 종합 — 규칙 기반, LLM에 맡기지 않는다
    yield _event("stage_start", "verdict")
    verdict, summary = determine_verdict(
        independent_solution,
        answer_comparison,
        solution_review,
        verification_results,
        failures,
        solution_provided=solution_provided,
    )
    yield _event("stage_complete", "verdict", detail=verdict.value)

    confidence = 0.9 if not failures else 0.4

    result = AnalysisResult(
        analysis_id=analysis_id,
        status=AnalysisStatus.COMPLETED,
        verdict=verdict,
        summary=summary,
        confidence=confidence,
        problem_ir=problem_ir,
        independent_solution=independent_solution,
        answer_comparison=answer_comparison,
        solution_review=solution_review,
        condition_usage=condition_usage,
        verification_results=verification_results,
        failures=failures,
        model_info=ModelInfo(
            provider=provider.name, model_id=settings.model_id, prompt_version=PROMPT_VERSION
        ),
    )
    yield {"type": "result", "result": result}


async def run_analysis_pipeline(request: AnalysisRequest, analysis_id: str) -> AnalysisResult:
    """스트리밍이 필요 없는 호출자를 위한 래퍼. 진행 이벤트는 버리고 최종 결과만 반환한다."""
    result: AnalysisResult | None = None
    async for event in stream_analysis_pipeline(request, analysis_id):
        if event["type"] == "result":
            result = event["result"]
    if result is None:
        raise RuntimeError("파이프라인이 결과 없이 종료되었습니다.")
    return result
