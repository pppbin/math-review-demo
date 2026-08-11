from enum import Enum


class Subject(str, Enum):
    MATH_1 = "수학Ⅰ"
    MATH_2 = "수학Ⅱ"
    PROBABILITY_STATISTICS = "확률과 통계"
    CALCULUS = "미적분"
    GEOMETRY = "기하"
    OTHER = "기타"


class EvidenceType(str, Enum):
    """모든 개별 주장에 붙는 근거 종류. LLM 판단과 계산 검증을 UI에서 구분하기 위해 사용한다."""

    SYMPY_VERIFIED = "SYMPY_VERIFIED"
    SYMPY_REFUTED = "SYMPY_REFUTED"
    LLM_JUDGMENT = "LLM_JUDGMENT"
    HEURISTIC = "HEURISTIC"
    UNVERIFIED = "UNVERIFIED"


class Verdict(str, Enum):
    PASS_ = "PASS"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    LIKELY_ERROR = "LIKELY_ERROR"
    INCONCLUSIVE = "INCONCLUSIVE"


class SolutionStatus(str, Enum):
    SOLVED = "solved"
    UNCERTAIN = "uncertain"
    UNSOLVED = "unsolved"


class StepStatus(str, Enum):
    VALID = "valid"
    INVALID = "invalid"
    INSUFFICIENT_JUSTIFICATION = "insufficient_justification"
    UNCERTAIN = "uncertain"


class AnalysisStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
