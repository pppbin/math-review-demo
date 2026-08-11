import httpx

from app.config import get_settings
from app.llm.base import LLMProvider, LLMProviderError

DEFAULT_HF_BASE_URL = "https://router.huggingface.co/v1"


class HuggingFaceProvider(LLMProvider):
    """Hugging Face Inference API 또는 OpenAI 호환 chat completions endpoint를 호출하는 provider.

    MODEL_ID, HF_BASE_URL, HF_TOKEN은 모두 환경 변수로 주입되며 코드에 하드코딩하지 않는다.
    """

    name = "huggingface"

    def __init__(self) -> None:
        settings = get_settings()
        self._model_id = settings.model_id
        self._base_url = (settings.hf_base_url or DEFAULT_HF_BASE_URL).rstrip("/")
        self._token = settings.hf_token
        self._timeout = settings.llm_timeout_seconds

    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        payload = {
            "model": self._model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._base_url}/chat/completions", headers=headers, json=payload
                )
        except httpx.TimeoutException as exc:
            raise LLMProviderError("모델 응답 시간이 초과되었습니다.") from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"모델 호출 중 네트워크 오류가 발생했습니다: {exc}") from exc

        if response.status_code == 401 or response.status_code == 403:
            raise LLMProviderError("모델 provider 인증에 실패했습니다. HF_TOKEN을 확인하세요.")
        if response.status_code >= 400:
            raise LLMProviderError(f"모델 provider가 오류를 반환했습니다: {response.status_code}")

        data = response.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError("모델 응답 형식이 예상과 다릅니다.") from exc
