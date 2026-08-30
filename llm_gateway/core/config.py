import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings


class ModelConfig(BaseModel):
    provider: str
    base_url: str
    api_key: Optional[str] = None
    upstream_model: Optional[str] = None  # 上游 API 实际模型名，不传则用配置的 key


class RateLimiterConfig(BaseModel):
    default_rpm: int = 60


class RetryConfig(BaseModel):
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 30.0


class AppConfig(BaseSettings):
    models: dict[str, ModelConfig] = {}
    rate_limiter: RateLimiterConfig = RateLimiterConfig()
    retry: RetryConfig = RetryConfig()

    @classmethod
    def load(cls, config_path: str = "config.yaml") -> "AppConfig":
        path = Path(config_path)
        raw: dict = {}
        if path.exists():
            raw = yaml.safe_load(path.read_text()) or {}

        config = cls(**raw)

        # 环境变量覆盖敏感信息
        for model_name, model_cfg in config.models.items():
            env_key = f"{model_name.upper().replace('-', '_')}_API_KEY"
            env_val = os.environ.get(env_key)
            if env_val:
                model_cfg.api_key = env_val

        return config