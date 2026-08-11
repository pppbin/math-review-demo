from abc import ABC, abstractmethod

from app.config import get_settings


class LLMProviderError(Exception):
    """provider 호출 실패(timeout, 인증 오류, 잘못된 응답 등)를 감싸는 공통 예외."""


class LLMProvider(ABC):
    """모든 모델 provider가 구현해야 하는 최소 인터페이스.

    특정 업체나 모델 ID에 강결합하지 않는다. 모델 설정은 항상 app.config.Settings를 통해
    환경 변수로부터 주입받는다.
    """

    name: str

    @abstractmethod
    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        """system/user 프롬프트를 모델에 전달하고 원문 텍스트 응답을 반환한다.

        JSON 파싱이나 스키마 검증은 호출자(services 계층)의 책임이다.
        """
        raise NotImplementedError


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider == "mock":
        from app.llm.mock import MockLLMProvider

        return MockLLMProvider()
    if settings.llm_provider == "huggingface":
        from app.llm.huggingface import HuggingFaceProvider

        return HuggingFaceProvider()
    if settings.llm_provider == "gemini":
        from app.llm.gemini import GeminiProvider

        return GeminiProvider()
    raise ValueError(f"알 수 없는 LLM_PROVIDER 입니다: {settings.llm_provider}")
