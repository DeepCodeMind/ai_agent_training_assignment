from abc import ABC, abstractmethod

from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse


class BaseAdapter(ABC):
    """模型适配器抽象基类"""

    @abstractmethod
    async def chat_completions(
        self, request: ChatCompletionsRequest
    ) -> ChatCompletionsResponse:
        """非流式调用"""
        ...