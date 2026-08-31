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

        # 只在 /v1/chat/completions 路径上记录指标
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