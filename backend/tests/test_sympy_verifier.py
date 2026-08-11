import pytest

from app.schemas.common import EvidenceType
from app.schemas.solution_review import SympyCheckCandidate
from app.services.sympy_verifier import normalize_answer, verify_candidate


def test_equivalence_verified():
    candidate = SympyCheckCandidate(kind="equivalence", lhs="x**2 - 1", rhs="(x-1)*(x+1)")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "verified"
    assert result.evidence_type == EvidenceType.SYMPY_VERIFIED


def test_equivalence_refuted():
    candidate = SympyCheckCandidate(kind="equivalence", lhs="(x-1)**2", rhs="x**2 + 2*x + 1")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "refuted"
    assert result.evidence_type == EvidenceType.SYMPY_REFUTED


def test_equivalence_missing_operand_is_parse_failed():
    candidate = SympyCheckCandidate(kind="equivalence", lhs="x**2 - 1")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "parse_failed"
    assert result.evidence_type == EvidenceType.UNVERIFIED


def test_equation_solution_verified():
    candidate = SympyCheckCandidate(kind="equation_solution", lhs="x**2 - 4=0", rhs="2")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "verified"


def test_equation_solution_refuted():
    candidate = SympyCheckCandidate(kind="equation_solution", lhs="x**2 - 4=0", rhs="5")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "refuted"


def test_derivative_verified():
    candidate = SympyCheckCandidate(kind="derivative", lhs="x**3 - 3*x", rhs="3*x**2 - 3")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "verified"


def test_derivative_refuted():
    candidate = SympyCheckCandidate(kind="derivative", lhs="x**3", rhs="2*x**2")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "refuted"


def test_integral_verified_via_derivative_check():
    candidate = SympyCheckCandidate(kind="integral", lhs="2*x", rhs="x**2")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "verified"


def test_integral_refuted():
    candidate = SympyCheckCandidate(kind="integral", lhs="2*x", rhs="x**3")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "refuted"


def test_inequality_numeric_verified():
    candidate = SympyCheckCandidate(kind="inequality", lhs="3 > 2")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "verified"


def test_inequality_numeric_refuted():
    candidate = SympyCheckCandidate(kind="inequality", lhs="2 > 3")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "refuted"


def test_inequality_with_free_variable_is_unsupported():
    candidate = SympyCheckCandidate(kind="inequality", lhs="x > 0")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "unsupported"
    assert result.evidence_type == EvidenceType.UNVERIFIED


def test_unknown_kind_is_unsupported():
    candidate = SympyCheckCandidate(kind="geometry_claim", lhs="AB=BC")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "unsupported"


@pytest.mark.parametrize(
    "malicious",
    [
        "__import__('os').system('echo pwned')",
        "open('secrets.txt').read()",
        "().__class__.__bases__",
        "exec('1+1')",
    ],
)
def test_malicious_input_never_executes_arbitrary_code(malicious):
    """LLM이 생성한 어떤 문자열도 eval/exec처럼 임의 코드로 실행되어서는 안 된다.

    화이트리스트 문자 검사나 금지어 검사에 걸려 parse_failed로 정직하게 처리되어야 한다.
    """
    candidate = SympyCheckCandidate(kind="equivalence", lhs=malicious, rhs="0")
    result = verify_candidate("c1", candidate)
    assert result.outcome == "parse_failed"
    assert result.evidence_type == EvidenceType.UNVERIFIED


def test_normalize_answer_treats_fraction_forms_as_equal():
    assert normalize_answer("1/2") == normalize_answer("0.5")
    assert normalize_answer("1/2") == normalize_answer("\\frac{1}{2}")


def test_normalize_answer_distinguishes_different_values():
    assert normalize_answer("1/2") != normalize_answer("1/3")


def test_normalize_answer_returns_none_for_unparseable_input():
    assert normalize_answer("__import__('os')") is None
    assert normalize_answer("") is None
