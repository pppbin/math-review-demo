"""최종 판정(Verdict) 종합 규칙 (section 7 단계 F, section 2.7).

LLM에게 최종 판정 하나를 전적으로 맡기지 않고, 아래 우선순위를 코드로 명시한다.

    1. 직접 반증된 등식·부등식 또는 검증된 정답 불일치가 있으면 LIKELY_ERROR
    2. 최초 오류 의심 단계가 있으나 직접 검증되지 않았으면 REVIEW_REQUIRED
    3. 정답 일치, 직접 검증 실패 없음, 모든 단계가 타당하면 PASS
    4. 독립 풀이 실패, 모델 응답 실패, 핵심 조건 해석 불가이면 INCONCLUSIVE

모델 간 풀이가 다르다는 이유만으로 바로 LIKELY_ERROR로 판정하지 않는다. 직접적인
근거(SymPy 반증, SymPy로 확인된 정답 불일치)가 있을 때만 강한 판정을 내린다.
"""

from app.schemas.analysis_result import AnalysisFailure, AnswerComparison, VerificationResult
from app.schemas.common import EvidenceType, SolutionStatus, StepStatus, Verdict
from app.schemas.independent_solution import IndependentSolution
from app.schemas.solution_review import SolutionReview


def determine_verdict(
    independent_solution: IndependentSolution | None,
    answer_comparison: AnswerComparison | None,
    solution_review: SolutionReview | None,
    verification_results: list[VerificationResult],
    failures: list[AnalysisFailure] | None = None,
    solution_provided: bool = True,
) -> tuple[Verdict, str]:
    """해설(solution_text)은 선택 입력이다. solution_provided=False면 해설 검토 단계 자체를
    건너뛴 것이므로, solution_review가 None이어도 '실패'가 아니라 정상 상태로 취급한다."""
    failures = failures or []

    # 1. 직접 반증된 등식/부등식
    refuted = [v for v in verification_results if v.outcome == "refuted"]
    if refuted:
        first = refuted[0]
        return (
            Verdict.LIKELY_ERROR,
            f"SymPy 검증 결과 '{first.description}'이(가) 거짓으로 확인되었습니다.",
        )

    # 1. SymPy로 검증된 정답 불일치
    if (
        answer_comparison is not None
        and answer_comparison.matched is False
        and answer_comparison.evidence_type == EvidenceType.SYMPY_VERIFIED
    ):
        return (
            Verdict.LIKELY_ERROR,
            "제공된 정답과 독립적으로 계산한 정답이 SymPy 검증 결과 일치하지 않습니다.",
        )

    # 4. 핵심 단계가 아예 없으면(독립 풀이 실패, 해설 검토 실패 등) 더 진행할 수 없다.
    # 해설이 애초에 제공되지 않았다면(solution_provided=False) solution_review가 None인 것은
    # 실패가 아니라 의도된 건너뜀이므로 판정 불가 사유에서 제외한다.
    core_stage_missing = (
        independent_solution is None
        or answer_comparison is None
        or independent_solution.status == SolutionStatus.UNSOLVED
        or (solution_provided and solution_review is None)
    )
    if core_stage_missing:
        reason = "독립 풀이 또는 해설 검토를 완료하지 못해 판정할 수 없습니다."
        if failures:
            reason += f" (실패 단계: {', '.join(f.stage for f in failures)})"
        return Verdict.INCONCLUSIVE, reason

    # 2. 최초 오류 의심 단계 (직접 검증되지는 않음, 위 1번에서 이미 걸러짐)
    if solution_review is not None and solution_review.first_suspected_error_step is not None:
        return Verdict.REVIEW_REQUIRED, "해설에서 최초로 의심되는 오류 단계가 발견되었습니다."

    if independent_solution.status == SolutionStatus.UNCERTAIN:
        return Verdict.REVIEW_REQUIRED, "독립 풀이 결과가 불확실합니다."

    if answer_comparison.matched is None:
        return Verdict.INCONCLUSIVE, "제공된 정답과 독립 정답을 비교할 수 없었습니다."

    if answer_comparison.matched is False:
        return (
            Verdict.REVIEW_REQUIRED,
            "제공된 정답과 독립 정답이 일치하지 않지만, 직접적인 검증 근거는 부족합니다.",
        )

    problematic_steps = (
        [
            s
            for s in solution_review.steps
            if s.status
            in (StepStatus.INVALID, StepStatus.INSUFFICIENT_JUSTIFICATION, StepStatus.UNCERTAIN)
        ]
        if solution_review is not None
        else []
    )
    if problematic_steps:
        return (
            Verdict.REVIEW_REQUIRED,
            "해설의 일부 단계가 타당성 부족 또는 불확실로 표시되었습니다.",
        )

    # 3. 정답 일치, 직접 검증 실패 없음, 모든 단계가 타당함(또는 애초에 검토할 해설이 없음)
    if solution_review is None:
        return (
            Verdict.PASS_,
            "해설이 제공되지 않아 정답만 비교했습니다. 제공된 정답과 독립 정답이 일치합니다.",
        )
    return (
        Verdict.PASS_,
        "제공된 정답과 독립 정답이 일치하고, 해설의 모든 단계가 타당한 것으로 확인되었습니다.",
    )
