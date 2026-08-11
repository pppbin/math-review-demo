from pydantic import BaseModel, Field

from app.schemas.common import SolutionStatus


class SolutionStep(BaseModel):
    index: int
    statement: str
    expressions: list[str] = Field(default_factory=list)
    depends_on_constraints: list[str] = Field(default_factory=list)


class IndependentSolution(BaseModel):
    status: SolutionStatus
    strategy: str | None = None
    steps: list[SolutionStep] = Field(default_factory=list)
    final_answer: str | None = None
    answer_normalized: str | None = None
    self_check: str | None = None
    uncertainties: list[str] = Field(default_factory=list)
