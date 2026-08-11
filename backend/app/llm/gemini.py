import httpx

from app.config import get_settings
from app.llm.base import LLMProvider, LLMProviderError

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com"

# https://aistudio.google.com 에서 발급받는 API 키는 기본적으로 무료 등급(free tier)이다.
# 유료로 전환되는 것은 사용자가 Google Cloud 콘솔에서 해당 프로젝트에 결제를 직접 연결했을
# 때뿐이며, 이 앱에서 그 여부를 원격으로 확인할 방법은 없다. 따라서 "무료만 쓰도록 강제"하는
# 것은 코드로는 할 수 없고, 대신 무료 등급에 흔한 실패 모드(요청 한도 초과)를 정직하게
# 알려주는 선에서 돕는다.
#
# MODEL_ID로 구체적인 버전(예: gemini-2.5-flash)을 고정하면 Google이 그 버전을 신규
# 사용자에게 종료했을 때 404로 막힐 수 있다. "gemini-flash-latest"처럼 Google이 계속
# 최신 모델을 가리키도록 유지하는 별칭(alias)을 기본값으로 권장한다. 정확한 무료 등급
# 모델/한도는 https://ai.google.dev/pricing 참고.


class GeminiProvider(LLMProvider):
    """Google Gemini API(generateContent) provider.

    MODEL_ID, GEMINI_BASE_URL, GEMINI_API_KEY는 모두 환경 변수로 주입되며 코드에
    하드코딩하지 않는다. responseMimeType=application/json으로 구조화 출력을 요청해
    스키마 검증 성공률을 높인다(그래도 호출자가 다시 Pydantic으로 검증해야 한다).
    """

    name = "gemini"

    def __init__(self) -> None:
        settings = get_settings()
        self._model_id = settings.model_id
        self._base_url = (settings.gemini_base_url or DEFAULT_GEMINI_BASE_URL).rstrip("/")
        self._api_key = settings.gemini_api_key
        self._timeout = settings.llm_timeout_seconds

    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        if not self._api_key:
            raise LLMProviderError(
                "GEMINI_API_KEY가 설정되지 않았습니다. https://aistudio.google.com 에서 "
                "무료 API 키를 발급받아 .env에 설정하세요."
            )

        url = f"{self._base_url}/v1beta/models/{self._model_id}:generateContent"
        headers = {"Content-Type": "application/json", "x-goog-api-key": self._api_key}
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
            },
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMProviderError("모델 응답 시간이 초과되었습니다.") from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"모델 호출 중 네트워크 오류가 발생했습니다: {exc}") from exc

        if response.status_code in (401, 403):
            raise LLMProviderError("Gemini API 인증에 실패했습니다. GEMINI_API_KEY를 확인하세요.")
        if response.status_code == 429:
            raise LLMProviderError(
                "Gemini 무료 등급 요청 한도(rate limit)를 초과했습니다. 잠시 후 다시 시도하세요."
            )
        if response.status_code >= 400:
            raise LLMProviderError(
                f"Gemini API가 오류를 반환했습니다: {response.status_code} {response.text[:300]}"
            )

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            feedback = data.get("promptFeedback", {})
            block_reason = feedback.get("blockReason")
            if block_reason:
                raise LLMProviderError(f"Gemini가 요청을 차단했습니다 (blockReason={block_reason}).")
            raise LLMProviderError("Gemini가 응답 후보를 반환하지 않았습니다.")

        first = candidates[0]
        finish_reason = first.get("finishReason")
        content = first.get("content")
        if not content or not content.get("parts"):
            raise LLMProviderError(
                f"Gemini 응답에 내용이 없습니다 (finishReason={finish_reason})."
            )

        return "".join(part.get("text", "") for part in content["parts"])
