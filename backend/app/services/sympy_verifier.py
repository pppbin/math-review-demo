"""제한된 화이트리스트 기반 SymPy 검증기 (section 7 단계 E, section 2.5).

LLM이 생성한 Python 문자열을 eval/exec/subprocess로 실행하지 않는다. 대신:

    1. 허용된 문자 집합과 금지어 목록으로 입력 문자열을 먼저 걸러내고,
    2. sympy.parsing.sympy_parser.parse_expr를 안전한 transformation 조합과
       제한된 이름 공간(local_dict)으로만 호출한다.

parse_expr는 내부적으로 이름을 찾지 못한 토큰을 자동으로 Symbol(...)로 감싸므로
(`auto_symbol` transformation), `open`이나 `__import__` 같은 이름을 식에 넣어도
실제 내장 함수가 호출되지 않고 심볼로 취급되어 호출 시 오류가 난다. 이중 안전장치로
"__" 등 금지 부분 문자열도 먼저 차단한다.

지원 범위:
    - 두 식의 전개·인수분해 동치 (kind="equivalence" / "substitution")
    - 단순 방정식의 해 확인 (kind="equation_solution")
    - 다항식 미분 결과 확인 (kind="derivative")
    - 부정적분 결과 확인 — 도함수 역산으로 검증 (kind="integral")
    - 자유 변수가 없는 단순 부등식 확인 (kind="inequality")
    - 수치/식 답의 정규화와 비교 (예: 1/2, 0.5, \\frac{1}{2})

지원하지 않는 범위(자연어만으로 표현된 기하 관계, 엄밀한 극한 존재성, 매개변수가 있는
부등식의 완전한 양화사 제거 등)는 오류로 처리하지 않고 outcome="unsupported"로
정직하게 기록한다.
"""

import re

import sympy
from sympy import Eq, S, solveset
from sympy.core.sympify import SympifyError
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.schemas.analysis_result import VerificationResult
from app.schemas.common import EvidenceType
from app.schemas.solution_review import SympyCheckCandidate

_ALLOWED_PATTERN = re.compile(r"^[0-9A-Za-z_\s\+\-\*/\^\.,()=<>!]*$")
_FORBIDDEN_SUBSTRINGS = (
    "__",
    "import",
    "lambda",
    "exec",
    "eval",
    "open",
    "os.",
    "sys.",
    "subprocess",
    "getattr",
    "setattr",
)

_SAFE_NAMES = {
    "sin": sympy.sin,
    "cos": sympy.cos,
    "tan": sympy.tan,
    "sqrt": sympy.sqrt,
    "log": sympy.log,
    "ln": sympy.log,
    "exp": sympy.exp,
    "Abs": sympy.Abs,
    "abs": sympy.Abs,
    "factorial": sympy.factorial,
    "pi": sympy.pi,
    "E": sympy.E,
    "I": sympy.I,
    "oo": sympy.oo,
    "Rational": sympy.Rational,
}

_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

_LATEX_FRAC_RE = re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}")


class UnsupportedExpressionError(Exception):
    """화이트리스트 밖의 입력이거나 SymPy가 파싱하지 못하는 식."""


def _strip_latex(value: str) -> str:
    value = _LATEX_FRAC_RE.sub(r"((\1)/(\2))", value)
    value = value.replace("\\cdot", "*").replace("\\times", "*")
    value = value.replace("\\left", "").replace("\\right", "")
    value = value.replace("{", "(").replace("}", ")")
    value = value.replace("$", "")
    return value.strip()


def _safe_parse(expr_str: str):
    if not expr_str or not expr_str.strip():
        raise UnsupportedExpressionError("빈 식입니다.")
    cleaned = _strip_latex(expr_str)
    if not _ALLOWED_PATTERN.match(cleaned):
        raise UnsupportedExpressionError(f"허용되지 않는 문자가 포함되어 있습니다: {expr_str!r}")
    lowered = cleaned.lower()
    if any(bad in lowered for bad in _FORBIDDEN_SUBSTRINGS):
        raise UnsupportedExpressionError(f"허용되지 않는 표현입니다: {expr_str!r}")
    try:
        return parse_expr(
            cleaned,
            local_dict=dict(_SAFE_NAMES),
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except (SympifyError, TypeError, SyntaxError, AttributeError, ValueError) as exc:
        raise UnsupportedExpressionError(f"SymPy가 식을 해석하지 못했습니다: {exc}") from exc


def _single_free_symbol(expr) -> sympy.Symbol:
    free = expr.free_symbols
    if len(free) != 1:
        raise UnsupportedExpressionError(
            f"자유 변수가 정확히 하나여야 검증할 수 있습니다 (현재 {len(free)}개)."
        )
    return next(iter(free))


def _describe(candidate: SympyCheckCandidate) -> str:
    parts = [candidate.kind]
    if candidate.lhs:
        parts.append(candidate.lhs)
    if candidate.rhs:
        parts.append(f"= {candidate.rhs}" if candidate.rhs else "")
    return " ".join(p for p in parts if p)


def _equivalence_result(candidate_id: str, candidate: SympyCheckCandidate) -> VerificationResult:
    if not candidate.lhs or not candidate.rhs:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="parse_failed",
            detail="lhs와 rhs가 모두 필요합니다.",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    lhs = _safe_parse(candidate.lhs)
    rhs = _safe_parse(candidate.rhs)
    diff = sympy.simplify(sympy.expand(lhs - rhs))
    verified = diff == 0
    return VerificationResult(
        id=candidate_id,
        description=_describe(candidate),
        kind=candidate.kind,
        outcome="verified" if verified else "refuted",
        detail=None if verified else f"lhs - rhs를 정리하면 {diff} 로, 0이 아닙니다.",
        evidence_type=EvidenceType.SYMPY_VERIFIED if verified else EvidenceType.SYMPY_REFUTED,
    )


def _equation_solution_result(candidate_id: str, candidate: SympyCheckCandidate) -> VerificationResult:
    if not candidate.lhs or "=" not in candidate.lhs or not candidate.rhs:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="unsupported",
            detail="lhs는 'expr=expr' 형태의 방정식, rhs는 제시된 해여야 합니다.",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    left_str, _, right_str = candidate.lhs.partition("=")
    left = _safe_parse(left_str)
    right = _safe_parse(right_str)
    symbol = _single_free_symbol(left - right)
    proposed = _safe_parse(candidate.rhs)
    solutions = solveset(Eq(left, right), symbol, domain=S.Reals)
    try:
        verified = bool(solutions.contains(proposed))
    except TypeError as exc:
        raise UnsupportedExpressionError(f"해 포함 여부를 판정할 수 없습니다: {exc}") from exc
    return VerificationResult(
        id=candidate_id,
        description=_describe(candidate),
        kind=candidate.kind,
        outcome="verified" if verified else "refuted",
        detail=f"실제 해집합: {solutions}" if not verified else None,
        evidence_type=EvidenceType.SYMPY_VERIFIED if verified else EvidenceType.SYMPY_REFUTED,
    )


def _derivative_result(candidate_id: str, candidate: SympyCheckCandidate) -> VerificationResult:
    if not candidate.lhs or not candidate.rhs:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="parse_failed",
            detail="lhs(원함수)와 rhs(주장하는 도함수)가 모두 필요합니다.",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    lhs = _safe_parse(candidate.lhs)
    rhs = _safe_parse(candidate.rhs)
    symbol = _single_free_symbol(lhs)
    actual = sympy.diff(lhs, symbol)
    diff = sympy.simplify(sympy.expand(actual - rhs))
    verified = diff == 0
    return VerificationResult(
        id=candidate_id,
        description=_describe(candidate),
        kind=candidate.kind,
        outcome="verified" if verified else "refuted",
        detail=None if verified else f"실제 도함수는 {actual} 입니다.",
        evidence_type=EvidenceType.SYMPY_VERIFIED if verified else EvidenceType.SYMPY_REFUTED,
    )


def _integral_result(candidate_id: str, candidate: SympyCheckCandidate) -> VerificationResult:
    """부정적분 주장을, 그 도함수가 원래 피적분함수와 같은지 역산해서 검증한다.

    적분 상수(+C) 문제를 피하기 위해 직접 integrate()로 비교하지 않는다.
    """
    if not candidate.lhs or not candidate.rhs:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="parse_failed",
            detail="lhs(피적분함수)와 rhs(주장하는 부정적분)가 모두 필요합니다.",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    lhs = _safe_parse(candidate.lhs)
    rhs = _safe_parse(candidate.rhs)
    symbol = _single_free_symbol(lhs)
    derivative_of_rhs = sympy.diff(rhs, symbol)
    diff = sympy.simplify(sympy.expand(derivative_of_rhs - lhs))
    verified = diff == 0
    return VerificationResult(
        id=candidate_id,
        description=_describe(candidate),
        kind=candidate.kind,
        outcome="verified" if verified else "refuted",
        detail=None if verified else f"rhs를 미분하면 {derivative_of_rhs} 로, lhs와 다릅니다.",
        evidence_type=EvidenceType.SYMPY_VERIFIED if verified else EvidenceType.SYMPY_REFUTED,
    )


def _inequality_result(candidate_id: str, candidate: SympyCheckCandidate) -> VerificationResult:
    if not candidate.lhs:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="parse_failed",
            detail="lhs에 부등식 전체(예: '3 > 2')를 넣어야 합니다.",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    cleaned = _strip_latex(candidate.lhs)
    if not _ALLOWED_PATTERN.match(cleaned):
        raise UnsupportedExpressionError(f"허용되지 않는 문자가 포함되어 있습니다: {candidate.lhs!r}")
    try:
        relation = parse_expr(
            cleaned,
            local_dict=dict(_SAFE_NAMES),
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except (SympifyError, TypeError, SyntaxError, AttributeError, ValueError) as exc:
        raise UnsupportedExpressionError(f"SymPy가 부등식을 해석하지 못했습니다: {exc}") from exc

    if relation.free_symbols:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="unsupported",
            detail="자유 변수가 있는 부등식의 완전한 양화사 제거는 지원하지 않습니다.",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    verified = bool(relation)
    return VerificationResult(
        id=candidate_id,
        description=_describe(candidate),
        kind=candidate.kind,
        outcome="verified" if verified else "refuted",
        detail=None if verified else "수치적으로 거짓입니다.",
        evidence_type=EvidenceType.SYMPY_VERIFIED if verified else EvidenceType.SYMPY_REFUTED,
    )


_HANDLERS = {
    "equivalence": _equivalence_result,
    "identity": _equivalence_result,
    "substitution": _equivalence_result,
    "equation_solution": _equation_solution_result,
    "derivative": _derivative_result,
    "integral": _integral_result,
    "inequality": _inequality_result,
}


def verify_candidate(candidate_id: str, candidate: SympyCheckCandidate) -> VerificationResult:
    handler = _HANDLERS.get(candidate.kind)
    if handler is None:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="unsupported",
            detail=f"지원하지 않는 kind입니다: {candidate.kind!r}",
            evidence_type=EvidenceType.UNVERIFIED,
        )
    try:
        return handler(candidate_id, candidate)
    except UnsupportedExpressionError as exc:
        return VerificationResult(
            id=candidate_id,
            description=_describe(candidate),
            kind=candidate.kind,
            outcome="parse_failed",
            detail=str(exc),
            evidence_type=EvidenceType.UNVERIFIED,
        )


def normalize_answer(value: str) -> str | None:
    """수치/식 답을 비교 가능한 정규화된 형태로 변환한다. 실패 시 None.

    "1/2", "0.5", "\\frac{1}{2}" 가 모두 동일한 정규화 결과를 갖도록 유리수화한다.
    """
    if value is None:
        return None
    try:
        expr = _safe_parse(value)
    except UnsupportedExpressionError:
        return None
    try:
        rational = sympy.nsimplify(expr, rational=True)
        normalized = sympy.simplify(rational)
    except (SympifyError, TypeError, ValueError):
        normalized = sympy.simplify(expr)
    return str(normalized)
