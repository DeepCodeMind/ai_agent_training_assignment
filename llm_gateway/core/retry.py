import asyncio
import math
from typing import TypeVar, Callable, Awaitable

from core.config import RetryConfig
from core.logging import get_logger

logger = get_logger()

T = TypeVar("T")


async def retry_with_exponential_backoff(
    func: Callable[[], Awaitable[T]],
    config: RetryConfig,
    retry_on: tuple[type[Exception], ...] = (Exception,)
) -> T:
    """
    指数退避重试。
    延迟 = base_delay * 2^(attempt-1)，不超过 max_delay
    """
    last_exception: Exception | None = None

    for attempt in range(1, config.max_attempts + 1):
        try:
            return await func()
        except retry_on as e:
            last_exception = e
            if attempt == config.max_attempts:
                logger.warning(f"Retry exhausted after {attempt} attempts")
                raise

            delay = min(
                config.base_delay * math.pow(2, attempt - 1),
                config.max_delay
            )
            logger.info(f"Attempt {attempt} failed, retrying in {delay:.2f}s...")
            await asyncio.sleep(delay)

    # 理论上不会走到这里
    assert last_exception is not None
    raise last_exception