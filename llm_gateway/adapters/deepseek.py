import time
import uuid

import httpx

from adapters.base import BaseAdapter
from core.config import ModelConfig
from schemas.chat import (
    ChatCompletionsRequest,
    ChatCompletionsResponse,
    ChatMessage,
    Choice,
    Usage,
)
from schemas.error import GatewayException


class DeepSeekAdapter(BaseAdapter):
    def __init__(self, config: ModelConfig):
        self.config = config

    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        api_key = self.config.api_key
        if not api_key:
            raise GatewayException(
                status_code=500,
                message=f"DeepSeek API key not configured for model '{request.model}'",
                code="api_key_not_configured",
                type="server_error",
            )

        upstream_model = self.config.upstream_model or request.model
        payload = {
            "model": upstream_model,
            "messages": [m.model_dump() for m in request.messages],
            "stream": False,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            payload["temperature"] = request.temperature

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                resp = await client.post(
                    f"{self.config.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            except httpx.TimeoutException:
                raise GatewayException(
                    status_code=504,
                    message="Upstream DeepSeek API timeout",
                    code="upstream_timeout",
                    type="upstream_error",
                )
            except httpx.RequestError as e:
                raise GatewayException(
                    status_code=502,
                    message=f"Failed to reach DeepSeek API: {e}",
                    code="upstream_unreachable",
                    type="upstream_error",
                )

        if resp.status_code != 200:
            raise self._map_upstream_error(resp)

        data = resp.json()
        usage = Usage(
            prompt_tokens=data.get("usage", {}).get("prompt_tokens", 0),
            completion_tokens=data.get("usage", {}).get("completion_tokens", 0),
            total_tokens=data.get("usage", {}).get("total_tokens", 0),
        )

        choice = data["choices"][0]
        return ChatCompletionsResponse(
            id=f"chatcmpl-{uuid.uuid4().hex[:12]}",
            created=int(time.time()),
            model=request.model,
            choices=[
                Choice(
                    index=choice.get("index", 0),
                    message=ChatMessage(
                        role=choice["message"]["role"],
                        content=choice["message"]["content"],
                    ),
                    finish_reason=choice.get("finish_reason"),
                )
            ],
            usage=usage,
        )

    def _map_upstream_error(self, resp: httpx.Response) -> GatewayException:
        try:
            body = resp.json()
            msg = body.get("error", {}).get("message", str(resp.text))
        except Exception:
            msg = resp.text

        if resp.status_code == 401:
            return GatewayException(
                status_code=502,
                message=f"DeepSeek auth failed: {msg}",
                code="upstream_auth_failed",
                type="upstream_error",
            )
        if resp.status_code == 429:
            return GatewayException(
                status_code=502,
                message=f"DeepSeek rate limited: {msg}",
                code="upstream_rate_limited",
                type="upstream_error",
            )
        return GatewayException(
            status_code=502,
            message=f"DeepSeek API error ({resp.status_code}): {msg}",
            code="upstream_error",
            type="upstream_error",
        )