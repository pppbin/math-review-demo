import pytest
from pydantic import ValidationError

from app.schemas.analysis_request import MAX_PROBLEM_TEXT_LENGTH, AnalysisRequest
from app.schemas.common import EvidenceType, StepStatus, Subject, Verdict
from app.schemas.independent_solution import IndependentSolution
from app.schemas.problem_ir import ProblemIR, Query
from app.schemas.solution_review import ReviewStep, SolutionReview, SympyCheckCandidate


def test_analysis_request_valid():
    req = AnalysisRequest(
        problem_text="f(3)=0 일 때 f(1)의 값은?",
        solution_text="f(3)=0이므로 ...",
        provided_answer="5",
        subject=Subject.CALCULUS,
    )
    assert req.subject == Subject.CALCULUS
    assert req.metadata == {}


def test_analysis_request_rejects_blank_fields():
    with pytest.raises(ValidationError):
        AnalysisRequest(problem_text="   ", solution_text="해설", provided_answer="1")


def test_analysis_request_rejects_missing_required_fields():
    with pytest.raises(ValidationError):
        AnalysisRequest(solution_text="해설", provided_answer="1")


def test_analysis_request_solution_text_is_optional():
    req = AnalysisRequest(problem_text="문제", provided_answer="1")
    assert req.solution_text is None


def test_analysis_request_blank_solution_text_normalizes_to_none():
    req = AnalysisRequest(problem_text="문제", solution_text="   ", provided_answer="1")
    assert req.solution_text is None

    req2 = AnalysisRequest(problem_text="문제", solution_text=None, provided_answer="1")
    assert req2.solution_text is None


def test_analysis_request_rejects_oversized_text():
    with pytest.raises(ValidationError):
        AnalysisRequest(
            problem_text="a" * (MAX_PROBLEM_TEXT_LENGTH + 1),
            solution_text="해설",
            provided_answer="1",
        )


def test_problem_ir_requires_query():
    with pytest.raises(ValidationError):
        ProblemIR()

    ir = ProblemIR(query=Query(natural_language="f(1)?", formal="evaluate(f, 1)", answer_type="Real"))
    assert ir.objects == []
    assert ir.constraints == []


def test_independent_solution_status_enum_rejects_invalid_value():
    with pytest.raises(ValidationError):
        IndependentSolution(status="maybe")


def test_solution_review_step_evidence_type_default_is_llm_judgment():
    step = ReviewStep(
        index=1,
        original_text="따라서 f(1)=5이다.",
        normalized_claim="f(1)=5",
        status=StepStatus.VALID,
        reason="c1에서 직접 따라온다.",
    )
    assert step.evidence_type == EvidenceType.LLM_JUDGMENT
    assert step.sympy_check_candidate is None


def test_sympy_check_candidate_structure_not_executable_code():
    candidate = SympyCheckCandidate(lhs="x**2 - 1", rhs="(x-1)*(x+1)", kind="equivalence")
    review = SolutionReview(
        steps=[
            ReviewStep(
                index=1,
                original_text="x^2-1=(x-1)(x+1)",
                normalized_claim="x^2-1=(x-1)(x+1)",
                status=StepStatus.VALID,
                reason="인수분해 공식",
                evidence_type=EvidenceType.LLM_JUDGMENT,
                sympy_check_candidate=candidate,
            )
        ]
    )
    assert review.steps[0].sympy_check_candidate.kind == "equivalence"


@pytest.mark.parametrize("verdict", list(Verdict))
def test_verdict_enum_values_are_stable(verdict: Verdict):
    assert verdict.value in {"PASS", "REVIEW_REQUIRED", "LIKELY_ERROR", "INCONCLUSIVE"}
