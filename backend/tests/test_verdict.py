from app.schemas.analysis_result import AnalysisFailure, AnswerComparison, VerificationResult
from app.schemas.common import EvidenceType, SolutionStatus, StepStatus, Verdict
from app.schemas.independent_solution import IndependentSolution
from app.schemas.solution_review import ReviewStep, SolutionReview
from app.services.verdict import determine_verdict


def _solved(**overrides):
    defaults = {"status": SolutionStatus.SOLVED, "final_answer": "5", "answer_normalized": "5"}
    defaults.update(overrides)
    return IndependentSolution(**defaults)


def _valid_step(index=1, **overrides):
    defaults = {
        "index": index,
        "original_text": "따라서 답은 5이다.",
        "normalized_claim": "답은 5",
        "status": StepStatus.VALID,
        "reason": "c1에서 직접 따라온다.",
    }
    defaults.update(overrides)
    return ReviewStep(**defaults)


def test_refuted_verification_result_forces_likely_error():
    verification_results = [
        VerificationResult(
            id="step-1",
            description="x^2-1=(x+1)^2",
            kind="equivalence",
            outcome="refuted",
            evidence_type=EvidenceType.SYMPY_REFUTED,
        )
    ]
    verdict, reason = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        SolutionReview(steps=[_valid_step()]),
        verification_results,
    )
    assert verdict == Verdict.LIKELY_ERROR


def test_sympy_verified_answer_mismatch_forces_likely_error():
    verdict, _ = determine_verdict(
        _solved(final_answer="5", answer_normalized="5"),
        AnswerComparison(provided="6", independent="5", matched=False, evidence_type=EvidenceType.SYMPY_VERIFIED),
        SolutionReview(steps=[_valid_step()]),
        [],
    )
    assert verdict == Verdict.LIKELY_ERROR


def test_all_valid_and_matched_is_pass():
    verdict, _ = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        SolutionReview(steps=[_valid_step()]),
        [],
    )
    assert verdict == Verdict.PASS_


def test_first_suspected_error_step_without_direct_refutation_is_review_required():
    review = SolutionReview(
        steps=[
            _valid_step(index=1),
            _valid_step(
                index=2,
                status=StepStatus.INVALID,
                reason="비약이 있다고 판단됨(LLM 판단)",
                evidence_type=EvidenceType.LLM_JUDGMENT,
            ),
        ],
        first_suspected_error_step=2,
    )
    verdict, _ = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        review,
        [],
    )
    assert verdict == Verdict.REVIEW_REQUIRED


def test_unsolved_independent_solution_is_inconclusive():
    verdict, _ = determine_verdict(
        IndependentSolution(status=SolutionStatus.UNSOLVED),
        AnswerComparison(provided="5", evidence_type=EvidenceType.UNVERIFIED),
        SolutionReview(steps=[]),
        [],
    )
    assert verdict == Verdict.INCONCLUSIVE


def test_missing_solution_review_is_inconclusive():
    verdict, _ = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        None,
        [],
    )
    assert verdict == Verdict.INCONCLUSIVE


def test_pipeline_failures_present_and_inconclusive_mentions_stage():
    verdict, reason = determine_verdict(
        None,
        None,
        None,
        [],
        [AnalysisFailure(stage="problem_ir", code="SCHEMA_VALIDATION_FAILED", message="x", retryable=False)],
    )
    assert verdict == Verdict.INCONCLUSIVE
    assert "problem_ir" in reason


def test_uncertain_independent_solution_is_review_required():
    verdict, _ = determine_verdict(
        _solved(status=SolutionStatus.UNCERTAIN),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        SolutionReview(steps=[_valid_step()]),
        [],
    )
    assert verdict == Verdict.REVIEW_REQUIRED


def test_unmatched_answer_without_sympy_confidence_is_review_required_not_likely_error():
    verdict, _ = determine_verdict(
        _solved(final_answer="6", answer_normalized="6"),
        AnswerComparison(provided="5", independent="6", matched=False, evidence_type=EvidenceType.UNVERIFIED),
        SolutionReview(steps=[_valid_step()]),
        [],
    )
    assert verdict == Verdict.REVIEW_REQUIRED


def test_insufficient_justification_step_is_review_required():
    review = SolutionReview(
        steps=[_valid_step(index=1, status=StepStatus.INSUFFICIENT_JUSTIFICATION)],
    )
    verdict, _ = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        review,
        [],
    )
    assert verdict == Verdict.REVIEW_REQUIRED


def test_answer_comparison_none_is_inconclusive():
    verdict, _ = determine_verdict(_solved(), None, SolutionReview(steps=[_valid_step()]), [])
    assert verdict == Verdict.INCONCLUSIVE


def test_disagreeing_solutions_alone_do_not_force_likely_error():
    """모델 간 풀이가 다르다는 사실만으로 LIKELY_ERROR로 판정하지 않는다 (section 2.7)."""
    verdict, _ = determine_verdict(
        _solved(final_answer="6", answer_normalized="6"),
        AnswerComparison(provided="5", independent="6", matched=False, evidence_type=EvidenceType.UNVERIFIED),
        SolutionReview(steps=[_valid_step()]),
        [],
    )
    assert verdict != Verdict.LIKELY_ERROR


def test_no_solution_provided_and_matched_answer_is_pass():
    """해설(solution_text)은 선택 입력이다. 해설이 없어도(solution_review=None) 정답만
    일치하면 판정 불가가 아니라 PASS여야 한다."""
    verdict, reason = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        None,
        [],
        solution_provided=False,
    )
    assert verdict == Verdict.PASS_
    assert "해설" in reason


def test_no_solution_provided_and_mismatched_answer_is_still_likely_error():
    """해설이 없어도 SymPy로 검증된 정답 불일치는 그대로 LIKELY_ERROR로 이어져야 한다."""
    verdict, _ = determine_verdict(
        _solved(final_answer="6", answer_normalized="6"),
        AnswerComparison(provided="5", independent="6", matched=False, evidence_type=EvidenceType.SYMPY_VERIFIED),
        None,
        [],
        solution_provided=False,
    )
    assert verdict == Verdict.LIKELY_ERROR


def test_missing_solution_review_without_solution_provided_is_not_inconclusive():
    """solution_provided=True일 때만 solution_review=None이 판정 불가 사유가 된다."""
    verdict, _ = determine_verdict(
        _solved(),
        AnswerComparison(provided="5", independent="5", matched=True, evidence_type=EvidenceType.SYMPY_VERIFIED),
        None,
        [],
        solution_provided=True,
    )
    assert verdict == Verdict.INCONCLUSIVE
