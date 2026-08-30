import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.config import AppConfig
from routers import chat
from schemas.error import GatewayException

app = FastAPI(title="LLM Gateway", version="0.1.0")


@app.on_event("startup")
async def startup():
    config_path = Path(__file__).parent / "config.yaml"
    config = AppConfig.load(str(config_path))
    app.state.config = config


# 注入 config 到 router 依赖
async def _get_config() -> AppConfig:
    return app.state.config


chat.get_config = _get_config  # type: ignore


@app.exception_handler(GatewayException)
async def gateway_exception_handler(request: Request, exc: GatewayException):
    return exc.to_response()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)