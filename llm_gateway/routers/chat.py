from fastapi import APIRouter, Depends

from core.config import AppConfig
from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse
from schemas.error import GatewayException
from services.chat_service import ChatService

router = APIRouter()


def get_config() -> AppConfig:
    """从 app.state 获取配置，由 main.py 注入"""
    raise NotImplementedError("Overridden by dependency_override in main.py")


def get_chat_service(config: AppConfig = Depends(get_config)) -> ChatService:
    return ChatService(config)


@router.post("/chat/completions", response_model=ChatCompletionsResponse)
async def chat_completions(
    request: ChatCompletionsRequest,
    service: ChatService = Depends(get_chat_service),
):
    if request.stream:
        # Phase 2 实现
        raise GatewayException(
            status_code=400,
            message="Streaming is not yet supported",
            code="streaming_not_implemented",
            type="invalid_request_error",
        )

    return await service.chat_completions(request)