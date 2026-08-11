# math-review-demo

수능 수학 문항·해설 검수 데모. 한국어 수학 문제와 해설을 입력하면 LLM의 독립 풀이,
구조화된 문항 표현(IR), SymPy 계산 검증을 결합하여 오류 후보를 근거와 함께 제시하는
검수 보조 도구다.

이 프로젝트는 완전 자동 채점기나 수학적 정리 증명기가 아니다. 최종 수학 검수를
대체하지 않는다.

## 현재 상태 (이 문서가 정직하게 반영하는 범위)

지금까지 구현된 것은 다음까지다.

- 저장소 골격 (frontend/backend)
- 핵심 데이터 스키마 (`AnalysisRequest`, `ProblemIR`, `IndependentSolution`,
  `SolutionReview`, `AnalysisResult` 등, Pydantic ↔ TypeScript 대응)
- `/api/v1/health`, `/api/v1/analyses` (CRUD) endpoint
- LLM provider 인터페이스(`MockLLMProvider`, `HuggingFaceProvider`, `GeminiProvider`)와
  프롬프트 파일
- **분석 파이프라인** (`backend/app/services/pipeline.py`): 문제 IR 생성 → 독립 풀이
  (해설/정답 미전달) → 해설 단계별 검토 → SymPy 검증 → 규칙 기반 판정 종합까지
  실제로 동작한다. 모델 응답은 Pydantic 스키마로 검증하고, 실패 시 동일 스키마로
  1회만 재시도한다.
- **SymPy 화이트리스트 검증기** (`sympy_verifier.py`): 식 동치, 방정식의 해, 미분,
  부정적분(도함수 역산), 자유 변수 없는 부등식, 답 정규화(`1/2`/`0.5`/`\frac{1}{2}`
  비교)를 지원한다. `eval`/`exec` 없이 문자 화이트리스트 + 금지어 검사 +
  `sympy.parsing.sympy_parser`의 제한된 이름 공간으로만 파싱한다.
- **판정 규칙** (`verdict.py`): LLM이 아니라 코드가 PASS/REVIEW_REQUIRED/
  LIKELY_ERROR/INCONCLUSIVE를 결정한다.
- 입력 화면(문제/해설/정답/과목, 예시 문항 불러오기)과 결과 화면 골격(판정 배지,
  정답 비교, 실패 목록)

**아직 구현되지 않은 것**:

- 결과 화면의 접을 수 있는 상세 섹션(IR, 독립 풀이 단계, 조건 사용 현황, SymPy 로그)
  — 지금은 API 응답에는 다 들어있지만 화면에는 요약만 보인다.
- `eval/run_eval.py` 평가 스크립트 (fixture는 `eval/fixtures/`에 준비되어 있다)

`MockLLMProvider`는 API 키 없이도 파이프라인 전체를 실행해 보여주지만, 실제로
문제를 풀거나 해설을 검토하지 않는다(독립 풀이가 항상 `unsolved`). 그래서 mock으로
`검수 시작`을 누르면 정직하게 `INCONCLUSIVE`가 나온다. 실제 채점 판정을 보려면
`LLM_PROVIDER=huggingface`로 실제 모델을 붙여야 한다.

## 기술 구조

- 프론트엔드: React + Vite + TypeScript + Tailwind CSS v4 + React Router +
  TanStack Query + Vitest/React Testing Library
- 백엔드: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + SQLite + SymPy + httpx + pytest
- 모델: provider 인터페이스(`backend/app/llm/base.py`)로 감싸서 특정 업체에
  강결합하지 않는다.

## 로컬 실행 방법

### 백엔드

```bash
cd backend
python -m venv .venv
./.venv/Scripts/pip install -e ".[dev]"
./.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

macOS/Linux에서는 `.venv/bin/...` 경로를 사용한다.

### 프론트엔드

```bash
cd frontend
npm install
npm run dev
```

기본적으로 프론트엔드는 `http://localhost:8000`을 API base URL로 사용한다.
바꾸려면 `frontend/.env`에 다음을 설정한다.

```
VITE_API_BASE_URL=http://localhost:8000
```

## `.env` 설정

루트의 `.env.example`을 `backend/.env`로 복사해 사용한다.

```
LLM_PROVIDER=mock
MODEL_ID=mock-model
HF_TOKEN=
HF_BASE_URL=
LLM_TIMEOUT_SECONDS=120
DATABASE_URL=sqlite:///./math_review.db
```

### mock provider로 실행 (API 키 불필요)

`LLM_PROVIDER=mock`으로 두면 `MockLLMProvider`가 사용된다. 파이프라인 전체(IR 생성
→ 독립 풀이 → 해설 검토 → SymPy 검증 → 판정)가 실제로 실행되지만, Mock은 실제로
풀거나 검토하지 않고 정직하게 "풀지 않았다"는 응답만 돌려주므로 결과는 항상
`INCONCLUSIVE`가 된다. UI와 파이프라인 배관을 확인하는 용도다.

### Gemini 무료 등급으로 실행

1. https://aistudio.google.com/apikey 에서 API 키를 발급받는다. Google Cloud 프로젝트에
   결제를 별도로 연결하지 않은 상태에서 만든 AI Studio 키는 기본적으로 **무료 등급**이며
   신용카드 등록이 필요 없다. 무료 등급은 분당/일일 요청 수 제한이 있다 — 정확한 모델별
   한도는 https://ai.google.dev/pricing 에서 확인한다(수시로 바뀐다).
2. `backend/.env`에 다음을 설정한다.

   ```
   LLM_PROVIDER=gemini
   MODEL_ID=gemini-flash-latest
   GEMINI_API_KEY=<발급받은 키>
   ```

   `MODEL_ID`에 `gemini-2.5-flash`처럼 구체적인 버전을 고정하면, Google이 신규 사용자에게
   그 버전 제공을 중단했을 때 404 오류가 난다(실제로 이 프로젝트에서 발생했다). 대신
   Google이 계속 최신 flash 모델을 가리키도록 유지하는 별칭인 `gemini-flash-latest`를
   기본값으로 쓴다.

3. 그대로 백엔드를 실행하면 각 분석 단계(문제 IR/독립 풀이/해설 검토)가 실제 Gemini
   호출로 이어진다. `GeminiProvider`는 Gemini의 `responseMimeType=application/json`
   구조화 출력 옵션을 사용해 스키마 검증 성공률을 높인다.

**주의**: 이 앱은 사용 중인 API 키가 실제로 무료 등급인지 원격으로 확인할 방법이 없다
(그건 Google 계정/프로젝트의 결제 설정에 달려 있다). 대신 요청 한도 초과(HTTP 429)를
정직한 오류 메시지로 표시하고 크래시하지 않는다 — 파이프라인은 그 단계를 실패로 기록하고
`INCONCLUSIVE` 쪽으로 판정한다. 결제를 연결하지 않은 채로 키를 발급/사용하는 한 무료
등급 한도 안에서만 과금 없이 동작한다.

### 실제 provider(Hugging Face 등)로 실행

```
LLM_PROVIDER=huggingface
MODEL_ID=<사용할 모델 ID>
HF_TOKEN=<토큰>
HF_BASE_URL=<OpenAI 호환 chat/completions endpoint, 비워두면 기본 HF 라우터 사용>
```

`MODEL_ID`와 endpoint는 코드에 하드코딩되어 있지 않으므로, 다른 Hugging Face 호환
provider를 쓰려면 이 값들만 바꾸면 된다.

## API 예시

```bash
curl http://localhost:8000/api/v1/health

curl -X POST http://localhost:8000/api/v1/analyses \
  -H "Content-Type: application/json" \
  -d '{
    "problem_text": "f(3)=0 일 때 f(1)의 값은?",
    "solution_text": "f(3)=0이므로 ...",
    "provided_answer": "5",
    "subject": "미적분"
  }'
```

## 테스트 실행

```bash
# 백엔드
cd backend
./.venv/Scripts/python -m pytest

# 프론트엔드
cd frontend
npm run test
npm run build   # tsc 타입 체크 포함
```

## 평가 스크립트

`eval/fixtures/sample_fixtures.jsonl`에 자체 제작한 한국어 예시 4개(정상 해설,
부호 오류, 논리적 비약, 조건 부족으로 판정 불가)가 준비되어 있다. 이 fixture를
읽어 실행하고 `verdict_accuracy` 등을 집계하는 `eval/run_eval.py` 스크립트는 아직
구현되지 않았다. 같은 4가지 시나리오는 `backend/tests/test_pipeline_integration.py`가
`FakeLLMProvider`로 직접 검증한다.

## 보안 및 개인정보 주의사항

- `.env`와 API 키는 Git에 커밋하지 않는다 (`.gitignore`에 포함).
- LLM이 생성한 문자열을 `eval`/`exec`/`subprocess`로 실행하지 않는다. SymPy 검증은
  문자 화이트리스트 + 금지어 검사 + 제한된 이름 공간으로만 파싱한다
  (`backend/app/services/sympy_verifier.py`, `test_sympy_verifier.py`의 악의적 입력
  테스트 참고).
- 독립 풀이 요청에는 문제 원문과 문제 IR만 전달하고, 제공된 해설과 정답은 절대
  함께 보내지 않는다. `test_independent_solver_never_receives_solution_text_or_provided_answer`
  회귀 테스트로 고정되어 있다.
- 모델 응답 원문을 저장하더라도 API 키나 인증 헤더는 포함하지 않는다.
- LLM이 스스로 "SymPy로 검증됨"이라고 주장해도 그대로 믿지 않는다. 파이프라인이
  실제로 SymPy 검증을 돌려 확인되지 않으면 해당 단계의 근거를 `LLM_JUDGMENT`로
  낮춘다.

## 알려진 한계

- 결과 화면에 IR/독립 풀이/조건 사용 현황/SymPy 로그 상세 섹션이 아직 없다
  (API 응답에는 포함되어 있다).
- `eval/run_eval.py` 평가 스크립트가 아직 없다.
- 이미지 입력, HWP/HWPX 파싱, PDF 자동 분할, 손글씨 OCR, Lean 기반 형식 증명은
  MVP 범위 밖이다.
- 사용자 계정/권한, 결제 기능이 없다.
- SymPy 검증기는 자유 변수가 있는 부등식의 완전한 양화사 제거나 자연어만으로
  표현된 기하 관계는 지원하지 않는다(`unsupported`로 정직하게 표시).
