from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from prometheus_client import generate_latest

from core.config import AppConfig
from core.logging import setup_logging
from core.middleware import RequestIDMiddleware, MetricsMiddleware, AuthMiddleware
from routers import chat, prompts
from schemas.error import GatewayException
from services.prompt_service import PromptService
from storage.prompt_db import PromptStorage

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    config_path = Path(__file__).parent / "config.yaml"
    config = AppConfig.load(str(config_path))
    app.state.config = config

    # 初始化提示词模板存储
    storage = PromptStorage()
    prompt_service = PromptService(storage)
    await prompt_service.init()
    app.state.prompt_service = prompt_service

    yield


app = FastAPI(title="LLM Gateway", version="0.1.0", lifespan=lifespan)

# 中间件顺序：先加的先执行（Auth 在最外层）
app.add_middleware(AuthMiddleware)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(MetricsMiddleware)

# 路由
app.include_router(chat.router, prefix="/v1")
app.include_router(prompts.router, prefix="/v1")

# Prometheus 指标端点
@app.get("/metrics")
async def metrics():
    return PlainTextResponse(generate_latest(), media_type="text/plain")


@app.exception_handler(GatewayException)
async def gateway_exception_handler(request: Request, exc: GatewayException):
    return exc.to_response()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)