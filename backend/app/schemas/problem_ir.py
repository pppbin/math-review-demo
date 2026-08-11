from pydantic import BaseModel, Field


class MathObject(BaseModel):
    id: str
    type: str
    domain: str | None = None
    description: str | None = None


class Variable(BaseModel):
    symbol: str
    type: str
    scope: str
    assumptions: list[str] = Field(default_factory=list)


class Constraint(BaseModel):
    id: str
    natural_language: str
    formal: str
    kind: str
    source_span: str | None = None


class Query(BaseModel):
    natural_language: str
    formal: str
    answer_type: str


class ProblemIR(BaseModel):
    objects: list[MathObject] = Field(default_factory=list)
    variables: list[Variable] = Field(default_factory=list)
    constraints: list[Constraint] = Field(default_factory=list)
    query: Query
    ambiguities: list[str] = Field(default_factory=list)
    parse_warnings: list[str] = Field(default_factory=list)
