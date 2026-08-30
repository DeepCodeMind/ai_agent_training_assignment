import pytest
from httpx import ASGITransport, AsyncClient

from core.config import AppConfig, ModelConfig
from main import app


@pytest.fixture(autouse=True)
def override_config():
    """Use a minimal config for tests."""
    config = AppConfig(
        models={
            "deepseek-chat": ModelConfig(
                provider="deepseek",
                base_url="https://api.deepseek.com",
                api_key="sk-test-key",
            ),
        }
    )
    app.state.config = config
    yield


@pytest.mark.asyncio
async def test_chat_completions_unknown_model():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/chat/completions",
            json={
                "model": "unknown-model",
                "messages": [{"role": "user", "content": "Hello"}],
            },
        )
    assert resp.status_code == 404
    data = resp.json()
    assert data["error"]["code"] == "model_not_found"


@pytest.mark.asyncio
async def test_chat_completions_streaming_not_implemented():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/chat/completions",
            json={
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": "Hello"}],
                "stream": True,
            },
        )
    assert resp.status_code == 400
    data = resp.json()
    assert data["error"]["code"] == "streaming_not_implemented"