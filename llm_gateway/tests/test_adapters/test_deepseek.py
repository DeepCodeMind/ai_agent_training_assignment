import httpx
import pytest

from adapters.deepseek import DeepSeekAdapter
from core.config import ModelConfig
from schemas.chat import ChatCompletionsRequest, ChatMessage


@pytest.mark.asyncio
async def test_deepseek_adapter_success(httpx_mock):
    config = ModelConfig(
        provider="deepseek",
        base_url="https://api.deepseek.com",
        api_key="sk-test-key",
    )
    adapter = DeepSeekAdapter(config)

    request = ChatCompletionsRequest(
        model="deepseek-chat",
        messages=[ChatMessage(role="user", content="Hello")],
    )

    upstream_resp = {
        "id": "chatcmpl-xxx",
        "object": "chat.completion",
        "created": 1700000000,
        "model": "deepseek-chat",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hi there!"},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15,
        },
    }

    httpx_mock.add_response(
        url="https://api.deepseek.com/chat/completions",
        method="POST",
        json=upstream_resp,
        status_code=200,
    )

    response = await adapter.chat_completions(request)
    assert response.choices[0].message.content == "Hi there!"
    assert response.usage.total_tokens == 15
    assert response.model == "deepseek-chat"


@pytest.mark.asyncio
async def test_deepseek_adapter_missing_key():
    config = ModelConfig(
        provider="deepseek",
        base_url="https://api.deepseek.com",
        api_key=None,
    )
    adapter = DeepSeekAdapter(config)
    request = ChatCompletionsRequest(
        model="deepseek-chat",
        messages=[ChatMessage(role="user", content="Hello")],
    )

    with pytest.raises(Exception) as exc:
        await adapter.chat_completions(request)
    assert "api_key_not_configured" in str(exc.value.code)


@pytest.mark.asyncio
async def test_deepseek_adapter_timeout(httpx_mock):
    config = ModelConfig(
        provider="deepseek",
        base_url="https://api.deepseek.com",
        api_key="sk-test-key",
    )
    adapter = DeepSeekAdapter(config)

    request = ChatCompletionsRequest(
        model="deepseek-chat",
        messages=[ChatMessage(role="user", content="Hello")],
    )

    httpx_mock.add_exception(
        httpx.TimeoutException("Timeout"),
        url="https://api.deepseek.com/chat/completions",
    )

    with pytest.raises(Exception) as exc:
        await adapter.chat_completions(request)
    assert "upstream_timeout" in str(exc.value.code)