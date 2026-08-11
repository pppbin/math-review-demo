# 아키텍처 개요

## 원칙

- 생성(문제 IR, 독립 풀이, 해설 검토)과 검수를 별도 모델 호출로 분리한다.
- 독립 풀이 요청에는 문제 원문만 전달하고 제공된 해설/정답은 절대 함께 보내지 않는다.
- 모든 모델 응답은 Pydantic 스키마로 검증한다. 실패 시 동일 스키마로 1회 재시도하고,
  두 번째도 실패하면 `INCONCLUSIVE`/failure로 정직하게 기록한다.
- SymPy로 직접 확인한 사실(`SYMPY_VERIFIED`/`SYMPY_REFUTED`)과 LLM의 판단
  (`LLM_JUDGMENT`)을 절대 혼동하지 않는다.
- 최종 판정(verdict)은 LLM이 아니라 `services/verdict.py`의 규칙 기반 함수가 결정한다.

## 구성 요소

- `backend/app/schemas/`: 요청/응답 Pydantic 모델 (frontend/src/types와 대응)
- `backend/app/llm/`: provider 인터페이스와 mock/huggingface 구현
- `backend/app/prompts/`: 단계별 프롬프트 Markdown
- `backend/app/services/pipeline.py`: 단계 A~F 조립 지점. `_call_structured()`가
  provider 호출 → JSON 파싱 → Pydantic 검증 → (실패 시 동일 스키마로 1회 재시도)를
  공통 처리한다.
- `backend/app/services/sympy_verifier.py`: 화이트리스트 기반 SymPy 검증
  (`verify_candidate`, `normalize_answer`)
- `backend/app/services/verdict.py`: 판정 종합 규칙(`determine_verdict`, 순수 함수)
- `frontend/src/pages/`: 입력 화면(`HomePage`), 결과 화면(`ResultPage`)

## 파이프라인 상세 (B~F)

1. **문제 IR** — `request.problem_text`만 전달.
2. **독립 풀이** — `request.problem_text` + 방금 만든 `ProblemIR`만 전달. `solution_text`,
   `provided_answer`는 이 단계의 프롬프트 빌더(`_build_independent_solver_user_prompt`)
   함수 시그니처에 아예 들어 있지 않다. `test_pipeline_integration.py`의
   `test_independent_solver_never_receives_solution_text_or_provided_answer`가 이를
   회귀 테스트로 고정한다.
3. **해설 검토** — 문제/IR/해설/정답/독립 풀이를 모두 전달.
4. **SymPy 검증** — `solution_review`의 각 단계가 제안한 `sympy_check_candidate`를
   `verify_candidate()`로 실제 검증한다. 검증 결과에 따라 그 단계의 `evidence_type`을
   재조정한다(`_reconcile_step_evidence`) — LLM이 스스로 `SYMPY_VERIFIED`라고 주장해도
   실제로 확인되지 않으면 `LLM_JUDGMENT`로 낮춘다.
5. **정답 비교** — `answer_comparison`은 LLM이 만드는 것이 아니라, 파이프라인이
   `normalize_answer()`로 제공된 정답과 독립 정답을 직접 비교해서 만든다.
6. **판정 종합** — `determine_verdict()`가 반증된 SymPy 결과 → SymPy로 확인된 정답
   불일치 → 핵심 단계 누락(INCONCLUSIVE) → 최초 오류 의심 단계 → 정답 불일치 →
   문제 있는 단계 → PASS 순서로 검사한다.

자세한 배경과 설계 근거는 최초 작업 지시서를 참고한다.
