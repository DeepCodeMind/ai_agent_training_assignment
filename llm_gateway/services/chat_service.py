import json as json_module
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

    async def _render_template(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsRequest:
        """如果 request 包含模板引用，渲染模板并替换 system message"""
        if not self.prompt_service or not request.template:
            return request

        rendered = await self.prompt_service.render(
            request.template.name,
            request.template.variables,
            version=request.template.version,
        )

        # 把渲染后的内容作为 system message 插入到 messages 开头
        new_messages = list(request.messages)
        # 如果已有 system message，替换它；否则插入到开头
        for i, msg in enumerate(new_messages):
            if msg.role == "system":
                new_messages[i] = msg.__class__(role="system", content=rendered)
                break
        else:
            from schemas.chat import ChatMessage
            new_messages.insert(0, ChatMessage(role="system", content=rendered))

        request.messages = new_messages
        return request

    def _validate_json_response(self, content: str, model: str) -> None:
        """校验 JSON 模式下的响应是否合法"""
        try:
            json_module.loads(content)
        except json_module.JSONDecodeError:
            raise GatewayException(
                status_code=502,
                message=f"Model '{model}' returned invalid JSON when json_object mode was requested: {content[:200]}",
                code="invalid_json_response",
                type="upstream_error",
            )

    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        # 限流检查
        self._rate_limiter.check_rate_limit(request.model)

        # 模板渲染
        request = await self._render_template(request)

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

        # JSON 模式校验
        if request.response_format and request.response_format.type == "json_object":
            content = response.choices[0].message.content
            self._validate_json_response(content, request.model)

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
        request = await self._render_template(request)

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