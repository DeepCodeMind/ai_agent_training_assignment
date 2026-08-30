from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request

from core.config import AppConfig
from routers import chat
from schemas.error import GatewayException


@asynccontextmanager
async def lifespan(app: FastAPI):
    config_path = Path(__file__).parent / "config.yaml"
    config = AppConfig.load(str(config_path))
    app.state.config = config
    yield


app = FastAPI(title="LLM Gateway", version="0.1.0", lifespan=lifespan)

app.include_router(chat.router, prefix="/v1")


@app.exception_handler(GatewayException)
async def gateway_exception_handler(request: Request, exc: GatewayException):
    return exc.to_response()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)