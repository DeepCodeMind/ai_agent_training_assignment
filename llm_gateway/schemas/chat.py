from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str  # system, user, assistant
    content: str


class TemplateRef(BaseModel):
    """提示词模板引用"""
    name: str
    version: Optional[int] = None  # 不传则用最新版
    variables: dict[str, str] = Field(default_factory=dict)


class ResponseFormat(BaseModel):
    """结构化输出格式"""
    type: str = "text"  # "text" 或 "json_object"


class ChatCompletionsRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    stream: Optional[bool] = False
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    template: Optional[TemplateRef] = None  # Phase 3: 提示词模板引用
    response_format: Optional[ResponseFormat] = None  # Phase 4: 结构化输出


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class Choice(BaseModel):
    index: int = 0
    message: ChatMessage
    finish_reason: Optional[str] = None


class ChatCompletionsResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[Choice]
    usage: Usage


class StreamChoice(BaseModel):
    index: int = 0
    delta: dict[str, Any] = Field(default_factory=dict)
    finish_reason: Optional[str] = None