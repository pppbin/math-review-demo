import json

from app.llm.base import LLMProvider


class MockLLMProvider(LLMProvider):
    """API 키 없이 UI와 파이프라인을 개발·테스트하기 위한 provider.

    실제로 문제를 풀거나 해설을 검토하지 않는다. 각 단계 프롬프트를 식별해 해당
    스키마에 맞는 최소한의 JSON을 반환하되, 실제로 알지 못하는 내용을
    아는 척 지어내지 않는다(2.6 실패를 숨기지 않기). 그래서 독립 풀이는 항상
    status="unsolved"이고, 결과 파이프라인은 대체로 INCONCLUSIVE로 이어진다.
    실제 provider(huggingface 등)로 바꾸면 진짜 풀이/검토가 수행된다.
    """

    name = "mock"

    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        # "`ProblemIR`:" 처럼 콜론이 붙은 형태만 각 프롬프트의 "출력 스키마" 제목에 등장한다.
        # independent_solver.md는 입력 설명에 "(`ProblemIR`)"도 함께 언급하므로, 콜론 없는
        # 단순 부분 문자열 검사는 잘못된 단계로 오판할 수 있어 피한다.
        if "`ProblemIR`:" in system_prompt:
            return self._mock_problem_ir()
        if "`IndependentSolution`:" in system_prompt:
            return self._mock_independent_solution()
        if "`SolutionReview`:" in system_prompt:
            return self._mock_solution_review()
        return json.dumps(
            {"_mock": True, "note": "알 수 없는 프롬프트 유형입니다."}, ensure_ascii=False
        )

    def _mock_problem_ir(self) -> str:
        return json.dumps(
            {
                "objects": [],
                "variables": [],
                "constraints": [],
                "query": {
                    "natural_language": "(mock) 문제에서 구하는 대상을 추출하지 않았습니다.",
                    "formal": "unsupported",
                    "answer_type": "unknown",
                },
                "ambiguities": [],
                "parse_warnings": [
                    "MockLLMProvider는 실제 문제를 구조화하지 않습니다. 실제 provider를 사용하세요."
                ],
            },
            ensure_ascii=False,
        )

    def _mock_independent_solution(self) -> str:
        return json.dumps(
            {
                "status": "unsolved",
                "strategy": None,
                "steps": [],
                "final_answer": None,
                "answer_normalized": None,
                "self_check": None,
                "uncertainties": [
                    "MockLLMProvider는 실제 수학 풀이를 수행하지 않습니다. 실제 provider(예: huggingface)를 사용하세요."
                ],
            },
            ensure_ascii=False,
        )

    def _mock_solution_review(self) -> str:
        return json.dumps(
            {
                "steps": [],
                "first_suspected_error_step": None,
                "missing_justifications": [],
                "unused_condition_candidates": [],
                "overall_notes": [
                    "MockLLMProvider는 해설을 실제로 검토하지 않습니다. 실제 provider를 사용하세요."
                ],
            },
            ensure_ascii=False,
        )
