import time
import threading
from typing import Optional

from core.config import RateLimiterConfig
from schemas.error import GatewayException


class TokenBucket:
    """内存令牌桶限流实现，支持每个模型独立限流"""

    def __init__(self, capacity: int, rate: float):
        """
        capacity: 桶最大容量（允许突发的最大请求数）
        rate: 每秒补充多少个令牌
        """
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity
        self.last_refill_time = time.time()
        self._lock = threading.Lock()

    def _refill(self):
        now = time.time()
        elapsed = now - self.last_refill_time
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_refill_time = now

    def consume(self, tokens: int = 1) -> bool:
        """尝试消耗 tokens，返回 True 表示允许，False 表示被限流"""
        with self._lock:
            self._refill()
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False


class RateLimiter:
    """按模型独立的限流器管理器"""

    def __init__(self, config: RateLimiterConfig):
        self.default_rpm = config.default_rpm
        self._buckets: dict[str, TokenBucket] = {}
        self._lock = threading.Lock()

    def _get_bucket(self, model: str) -> TokenBucket:
        with self._lock:
            if model in self._buckets:
                return self._buckets[model]
            # RPM -> 每秒速率
            rate = self.default_rpm / 60.0
            capacity = self.default_rpm // 60 + (1 if self.default_rpm % 60 > 0 else 0)
            # 桶容量等于每秒速率，允许一个周期的突发
            capacity = max(capacity, 1)
            bucket = TokenBucket(capacity=capacity, rate=rate)
            self._buckets[model] = bucket
            return bucket

    def check_rate_limit(self, model: str) -> None:
        """检查是否被限流，被限流则抛出 GatewayException"""
        bucket = self._get_bucket(model)
        if not bucket.consume(1):
            raise GatewayException(
                status_code=429,
                message=f"Rate limit exceeded for model '{model}'. Limit: {self.default_rpm} requests per minute.",
                code="rate_limit_exceeded",
                type="requests",
            )
