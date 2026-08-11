from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Subject

MAX_PROBLEM_TEXT_LENGTH = 8000
MAX_SOLUTION_TEXT_LENGTH = 8000
MAX_ANSWER_LENGTH = 500


class AnalysisRequest(BaseModel):
    problem_text: str = Field(..., min_length=1, max_length=MAX_PROBLEM_TEXT_LENGTH)
    solution_text: str | None = Field(default=None, max_length=MAX_SOLUTION_TEXT_LENGTH)
    provided_answer: str = Field(..., min_length=1, max_length=MAX_ANSWER_LENGTH)
    subject: Subject = Subject.OTHER
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("problem_text", "provided_answer")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("빈 문자열은 허용되지 않습니다.")
        return value

    @field_validator("solution_text")
    @classmethod
    def normalize_optional_solution(cls, value: str | None) -> str | None:
        """해설은 선택 입력이다. 빈 문자열/공백만 있는 값은 '제공 안 함'과 같은 의미이므로
        None으로 정규화해 이후 단계가 하나의 방식으로만 판단하게 한다."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None
