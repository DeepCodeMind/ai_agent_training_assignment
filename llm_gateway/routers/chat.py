import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from schemas.chat import ChatCompletionsRequest, ChatCompletionsResponse
from services.chat_service import ChatService

router = APIRouter()


async def get_chat_service(request: Request) -> ChatService:
    prompt_service = getattr(request.app.state, "prompt_service", None)
    return ChatService(request.app.state.config, prompt_service=prompt_service)


@router.post("/chat/completions")
async def chat_completions(
    request: ChatCompletionsRequest,
    service: ChatService = Depends(get_chat_service),
):
    if not request.stream:
        return await service.chat_completions(request)

    # 流式输出，返回 SSE
    async def stream():
        async for chunk in service.stream_chat_completions(request):
            yield f"data: {json.dumps(chunk)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )