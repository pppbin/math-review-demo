from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Subject

MAX_PROBLEM_TEXT_LENGTH = 8000
MAX_SOLUTION_TEXT_LENGTH = 8000
MAX_ANSWER_LENGTH = 500


class AnalysisRequest(BaseModel):
    problem_text: str = Field(..., min_length=1, max_length=MAX_PROBLEM_TEXT_LENGTH)
    solution_text: str = Field(..., min_length=1, max_length=MAX_SOLUTION_TEXT_LENGTH)
    provided_answer: str = Field(..., min_length=1, max_length=MAX_ANSWER_LENGTH)
    subject: Subject = Subject.OTHER
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("problem_text", "solution_text", "provided_answer")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("빈 문자열은 허용되지 않습니다.")
        return value
