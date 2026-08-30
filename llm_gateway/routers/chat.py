from fastapi import APIRouter, Depends, Request

from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse
from schemas.error import GatewayException
from services.chat_service import ChatService

router = APIRouter()


async def get_chat_service(request: Request) -> ChatService:
    return ChatService(request.app.state.config)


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