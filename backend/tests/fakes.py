from app.llm.base import LLMProvider


class FakeLLMProvider(LLMProvider):
    """테스트 전용 provider. 프롬프트 종류를 감지해 미리 준비된 JSON 문자열을 반환하고,
    모든 호출을 기록해 정보 차단(section 2.1) 같은 것을 회귀 테스트할 수 있게 한다."""

    name = "fake"

    def __init__(self, responses: dict[str, str]):
        self.responses = responses
        self.calls: list[dict[str, str]] = []

    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})
        # 콜론이 붙은 "`Schema`:" 형태만 검사한다. independent_solver.md는 입력 설명에
        # "(`ProblemIR`)"도 언급하므로 콜론 없는 단순 부분 문자열 검사는 단계를 오판한다.
        if "`ProblemIR`:" in system_prompt:
            return self.responses["problem_ir"]
        if "`IndependentSolution`:" in system_prompt:
            return self.responses["independent_solution"]
        if "`SolutionReview`:" in system_prompt:
            return self.responses["solution_review"]
        raise AssertionError(f"알 수 없는 프롬프트 유형입니다: {system_prompt[:50]!r}")
