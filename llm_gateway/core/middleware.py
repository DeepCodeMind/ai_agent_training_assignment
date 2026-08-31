import os
import time
import uuid

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from core.logging import set_request_id, get_logger
from core.metrics import llm_requests_total, llm_latency_seconds


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
        set_request_id(request_id)
        request.state.request_id = request_id

        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)

        start = time.time()
        response: Response = await call_next(request)
        latency = time.time() - start

        if request.url.path == "/v1/chat/completions":
            model = "unknown"
            stream = "false"
            try:
                body = await request.json()
                model = body.get("model", "unknown")
                stream = str(body.get("stream", False)).lower()
            except Exception:
                pass

            status_group = "2xx" if response.status_code < 300 else "4xx" if response.status_code < 500 else "5xx"
            llm_requests_total.labels(model=model, status=status_group, stream=stream).inc()
            llm_latency_seconds.labels(model=model, stream=stream).observe(latency)

        return response


class AuthMiddleware(BaseHTTPMiddleware):
    """API Key 鉴权中间件"""

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        # 从环境变量读取 API Keys，逗号分隔
        keys_str = os.environ.get("API_KEYS", "")
        self._valid_keys: set[str] = set()
        if keys_str:
            self._valid_keys = {k.strip() for k in keys_str.split(",") if k.strip()}

    async def dispatch(self, request: Request, call_next):
        # 白名单路径，不需要鉴权
        whitelist = ["/metrics", "/docs", "/openapi.json", "/redoc"]
        if request.url.path in whitelist:
            return await call_next(request)

        if not self._valid_keys:
            # 未配置 API_KEYS 时，跳过鉴权（开发模式）
            return await call_next(request)

        try:
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                from schemas.error import GatewayException
                raise GatewayException(
                    status_code=401,
                    message="Missing or invalid Authorization header. Expected: Bearer <api-key>",
                    code="unauthorized",
                    type="auth_error",
                )

            token = auth_header.removeprefix("Bearer ").strip()
            if token not in self._valid_keys:
                from schemas.error import GatewayException
                raise GatewayException(
                    status_code=401,
                    message="Invalid API key",
                    code="unauthorized",
                    type="auth_error",
                )
        except GatewayException as e:
            return e.to_response()

        return await call_next(request)