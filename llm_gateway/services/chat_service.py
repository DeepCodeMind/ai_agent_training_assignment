from adapters.base import BaseAdapter
from adapters.deepseek import DeepSeekAdapter
from core.config import AppConfig
from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse
from schemas.error import GatewayException


class ChatService:
    def __init__(self, config: AppConfig):
        self.config = config
        self._adapters: dict[str, BaseAdapter] = {}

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

    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        adapter = self._get_adapter(request.model)
        return await adapter.chat_completions(request)