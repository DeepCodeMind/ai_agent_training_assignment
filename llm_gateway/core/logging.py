import sys
from contextvars import ContextVar

from loguru import logger

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


def setup_logging() -> None:
    logger.remove()  # 移除默认 handler
    logger.add(
        sys.stderr,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<7} | {extra[request_id]:<12} | {message}",
        level="INFO",
        colorize=True,
    )
    logger.configure(extra={"request_id": ""})


def set_request_id(request_id: str) -> None:
    request_id_var.set(request_id)
    logger.configure(extra={"request_id": request_id})


def get_logger() -> logger:
    return logger