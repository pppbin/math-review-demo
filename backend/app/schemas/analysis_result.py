from pydantic import BaseModel, Field

from app.schemas.common import AnalysisStatus, EvidenceType, Verdict
from app.schemas.independent_solution import IndependentSolution
from app.schemas.problem_ir import ProblemIR
from app.schemas.solution_review import SolutionReview


class AnswerComparison(BaseModel):
    provided: str
    independent: str | None = None
    matched: bool | None = None
    method: str | None = None
    evidence_type: EvidenceType = EvidenceType.UNVERIFIED


class ConditionUsage(BaseModel):
    constraint_id: str
    used_in_independent_solution: bool | None = None
    used_in_solution_review: bool | None = None
    evidence_type: EvidenceType = EvidenceType.HEURISTIC


class VerificationResult(BaseModel):
    """SymPy 검증기가 처리한 개별 항목. 처리 못 한 경우도 실패로 숨기지 않고 그대로 기록한다."""

    id: str
    description: str
    kind: str
    outcome: str  # "verified" | "refuted" | "unsupported" | "parse_failed"
    detail: str | None = None
    evidence_type: EvidenceType = EvidenceType.UNVERIFIED


class AnalysisFailure(BaseModel):
    stage: str
    code: str
    message: str
    retryable: bool = False


class ModelInfo(BaseModel):
    provider: str
    model_id: str
    prompt_version: str | None = None


class AnalysisResult(BaseModel):
    analysis_id: str
    status: AnalysisStatus
    verdict: Verdict | None = None
    summary: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    problem_ir: ProblemIR | None = None
    independent_solution: IndependentSolution | None = None
    answer_comparison: AnswerComparison | None = None
    solution_review: SolutionReview | None = None
    condition_usage: list[ConditionUsage] = Field(default_factory=list)
    verification_results: list[VerificationResult] = Field(default_factory=list)
    failures: list[AnalysisFailure] = Field(default_factory=list)
    model_info: ModelInfo | None = None
