import time
import uuid
from collections.abc import AsyncIterator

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

    def _build_headers(self, api_key: str) -> dict:
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def _build_payload(
        self, request: ChatCompletionsRequest, stream: bool
    ) -> dict:
        upstream_model = self.config.upstream_model or request.model
        payload: dict = {
            "model": upstream_model,
            "messages": [m.model_dump() for m in request.messages],
            "stream": stream,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.response_format is not None and request.response_format.type != "text":
            payload["response_format"] = request.response_format.model_dump()
        return payload

    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        api_key = self._require_api_key(request.model)
        payload = self._build_payload(request, stream=False)

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                resp = await client.post(
                    f"{self.config.base_url}/chat/completions",
                    headers=self._build_headers(api_key),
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

    async def stream_chat_completions(
        self, request: ChatCompletionsRequest
    ) -> AsyncIterator[dict]:
        api_key = self._require_api_key(request.model)
        payload = self._build_payload(request, stream=True)

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                async with client.stream(
                    "POST",
                    f"{self.config.base_url}/chat/completions",
                    headers=self._build_headers(api_key),
                    json=payload,
                ) as resp:
                    if resp.status_code != 200:
                        body = await resp.aread()
                        raise self._map_upstream_error(
                            httpx.Response(status_code=resp.status_code, text=body.decode())
                        )

                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data_str = line.removeprefix("data: ").strip()
                        if data_str == "[DONE]":
                            break
                        import json

                        yield json.loads(data_str)

            except httpx.TimeoutException:
                raise GatewayException(
                    status_code=504,
                    message="Upstream DeepSeek API timeout during streaming",
                    code="upstream_timeout",
                    type="upstream_error",
                )
            except httpx.RequestError as e:
                raise GatewayException(
                    status_code=502,
                    message=f"Failed to reach DeepSeek API during streaming: {e}",
                    code="upstream_unreachable",
                    type="upstream_error",
                )

    def _require_api_key(self, model: str) -> str:
        api_key = self.config.api_key
        if not api_key:
            raise GatewayException(
                status_code=500,
                message=f"DeepSeek API key not configured for model '{model}'",
                code="api_key_not_configured",
                type="server_error",
            )
        return api_key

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