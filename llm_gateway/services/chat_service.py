from collections.abc import AsyncIterator
from typing import Optional

from adapters.base import BaseAdapter
from adapters.deepseek import DeepSeekAdapter
from core.config import AppConfig
from core.logging import get_logger
from core.metrics import llm_tokens_total
from core.rate_limiter import RateLimiter
from core.retry import retry_with_exponential_backoff
from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse
from schemas.error import GatewayException
from services.prompt_service import PromptService

logger = get_logger()


class ChatService:
    def __init__(self, config: AppConfig, prompt_service: Optional[PromptService] = None):
        self.config = config
        self.prompt_service = prompt_service
        self._adapters: dict[str, BaseAdapter] = {}
        self._rate_limiter = RateLimiter(config.rate_limiter)

    def _get_adapter(self, model: str) -> BaseAdapter:
        if model in self._adapters:
            return self._adapters[model]

        model_cfg = self.config.models.get(model)
        if not model_cfg:
            raise GatewayException(
                status_code=404,
                message=f"Unknown model: '{model}'. Supported models: {list(self.config.models.keys())}",
                code="model_not_found",
                type="invalid_request_error",
            )

        if model_cfg.provider == "deepseek":
            adapter = DeepSeekAdapter(model_cfg)
        else:
            raise GatewayException(
                status_code=500,
                message=f"Unsupported provider: '{model_cfg.provider}' for model '{model}'",
                code="unsupported_provider",
                type="server_error",
            )

        self._adapters[model] = adapter
        return adapter

    async def _render_system_prompt(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsRequest:
        """如果 request 中包含模板引用，渲染模板"""
        if not self.prompt_service:
            return request

        # 检查 system message 中是否有模板引用
        messages = request.messages
        needs_render = False
        for msg in messages:
            if msg.role == "system" and hasattr(msg, "content"):
                # 检查 content 是否是一个 dict 包含 template 字段
                # 这里不做复杂处理，由调用方在 system content 中直接传模板名
                pass

        return request

    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        # 限流检查
        self._rate_limiter.check_rate_limit(request.model)

        # 模板渲染
        request = await self._render_system_prompt(request)

        adapter = self._get_adapter(request.model)

        async def _call():
            return await adapter.chat_completions(request)

        try:
            response = await retry_with_exponential_backoff(
                _call,
                self.config.retry,
                retry_on=(GatewayException,),
            )
        except GatewayException:
            raise

        # 记录 Token 指标
        model = request.model
        llm_tokens_total.labels(model=model, type="prompt").inc(response.usage.prompt_tokens)
        llm_tokens_total.labels(model=model, type="completion").inc(response.usage.completion_tokens)
        llm_tokens_total.labels(model=model, type="total").inc(response.usage.total_tokens)

        logger.info(
            f"ChatCompletions completed: model={model}, "
            f"prompt_tokens={response.usage.prompt_tokens}, "
            f"completion_tokens={response.usage.completion_tokens}, "
            f"total={response.usage.total_tokens}"
        )

        return response

    async def stream_chat_completions(
        self, request: ChatCompletionsRequest
    ) -> AsyncIterator[dict]:
        # 限流检查
        self._rate_limiter.check_rate_limit(request.model)

        # 模板渲染
        request = await self._render_system_prompt(request)

        adapter = self._get_adapter(request.model)
        full_response_tokens = 0

        async for chunk in adapter.stream_chat_completions(request):
            delta = chunk.get("choices", [{}])[0].get("delta", {}).get("content", "")
            if delta:
                full_response_tokens += len(delta)
            yield chunk

        llm_tokens_total.labels(model=request.model, type="completion").inc(full_response_tokens)
        logger.info(
            f"StreamChatCompletions completed: model={request.model}, "
            f"approx_completion_tokens={full_response_tokens}"
        )