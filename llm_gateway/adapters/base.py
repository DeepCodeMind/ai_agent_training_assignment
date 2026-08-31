from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse


class BaseAdapter(ABC):
    """模型适配器抽象基类"""

    @abstractmethod
    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        """非流式调用"""
        ...

    @abstractmethod
    async def stream_chat_completions(
        self, request: ChatCompletionsRequest
    ) -> AsyncIterator[dict]:
        """流式调用，逐条 yield SSE 事件数据"""
        ...