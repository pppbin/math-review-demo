import httpx
import pytest

from app.config import Settings
from app.llm import gemini as gemini_module
from app.llm.base import LLMProviderError
from app.llm.gemini import GeminiProvider


def _settings(**overrides) -> Settings:
    defaults = {
        "gemini_api_key": "test-key",
        "model_id": "gemini-2.5-flash",
        "gemini_base_url": None,
        "llm_timeout_seconds": 5,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _install_settings(monkeypatch, **overrides) -> None:
    monkeypatch.setattr(gemini_module, "get_settings", lambda: _settings(**overrides))


class _FakeResponse:
    def __init__(self, status_code: int, json_data: dict | None = None, text: str = ""):
        self.status_code = status_code
        self._json_data = json_data or {}
        self.text = text

    def json(self):
        return self._json_data


def _install_fake_transport(monkeypatch, response: _FakeResponse):
    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def post(self, *args, **kwargs):
            return response

    monkeypatch.setattr(gemini_module.httpx, "AsyncClient", _FakeAsyncClient)


@pytest.mark.asyncio
async def test_missing_api_key_raises_without_network_call(monkeypatch):
    _install_settings(monkeypatch, gemini_api_key=None)
    provider = GeminiProvider()
    with pytest.raises(LLMProviderError, match="GEMINI_API_KEY"):
        await provider.complete(system_prompt="s", user_prompt="u")


@pytest.mark.asyncio
async def test_successful_response_returns_text(monkeypatch):
    _install_settings(monkeypatch)
    response = _FakeResponse(
        200,
        {
            "candidates": [
                {
                    "content": {"parts": [{"text": '{"ok": true}'}]},
                    "finishReason": "STOP",
                }
            ]
        },
    )
    _install_fake_transport(monkeypatch, response)

    provider = GeminiProvider()
    result = await provider.complete(system_prompt="s", user_prompt="u")
    assert result == '{"ok": true}'


@pytest.mark.asyncio
async def test_auth_error_raises_llm_provider_error(monkeypatch):
    _install_settings(monkeypatch)
    _install_fake_transport(monkeypatch, _FakeResponse(401, text="unauthorized"))

    provider = GeminiProvider()
    with pytest.raises(LLMProviderError, match="인증"):
        await provider.complete(system_prompt="s", user_prompt="u")


@pytest.mark.asyncio
async def test_rate_limit_raises_llm_provider_error(monkeypatch):
    _install_settings(monkeypatch)
    _install_fake_transport(monkeypatch, _FakeResponse(429, text="rate limited"))

    provider = GeminiProvider()
    with pytest.raises(LLMProviderError, match="한도"):
        await provider.complete(system_prompt="s", user_prompt="u")


@pytest.mark.asyncio
async def test_blocked_prompt_raises_clear_error(monkeypatch):
    _install_settings(monkeypatch)
    response = _FakeResponse(200, {"candidates": [], "promptFeedback": {"blockReason": "SAFETY"}})
    _install_fake_transport(monkeypatch, response)

    provider = GeminiProvider()
    with pytest.raises(LLMProviderError, match="차단"):
        await provider.complete(system_prompt="s", user_prompt="u")


@pytest.mark.asyncio
async def test_timeout_raises_llm_provider_error(monkeypatch):
    _install_settings(monkeypatch)

    class _TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def post(self, *args, **kwargs):
            raise httpx.TimeoutException("timed out")

    monkeypatch.setattr(gemini_module.httpx, "AsyncClient", _TimeoutClient)

    provider = GeminiProvider()
    with pytest.raises(LLMProviderError, match="시간이 초과"):
        await provider.complete(system_prompt="s", user_prompt="u")
