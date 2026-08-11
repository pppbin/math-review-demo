from pydantic import BaseModel, Field

from app.schemas.common import EvidenceType, StepStatus


class SympyCheckCandidate(BaseModel):
    """해설 검토 모델이 제안하는, SymPy로 검증 가능할 것으로 보이는 후보. 코드가 아니라 구조화된 데이터다."""

    kind: str
    lhs: str | None = None
    rhs: str | None = None
    assumptions: list[str] = Field(default_factory=list)


class ReviewStep(BaseModel):
    index: int
    original_text: str
    normalized_claim: str
    status: StepStatus
    reason: str
    depends_on: list[str] = Field(default_factory=list)
    evidence_type: EvidenceType = EvidenceType.LLM_JUDGMENT
    sympy_check_candidate: SympyCheckCandidate | None = None


class SolutionReview(BaseModel):
    steps: list[ReviewStep] = Field(default_factory=list)
    first_suspected_error_step: int | None = None
    missing_justifications: list[str] = Field(default_factory=list)
    unused_condition_candidates: list[str] = Field(default_factory=list)
    overall_notes: list[str] = Field(default_factory=list)
