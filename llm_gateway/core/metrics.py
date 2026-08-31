from prometheus_client import Counter, Histogram

# 请求总数（按 model, status, stream 纬度）
llm_requests_total = Counter(
    "llm_requests_total",
    "Total number of LLM requests",
    labelnames=["model", "status", "stream"],
)

# Token 消耗总量
llm_tokens_total = Counter(
    "llm_tokens_total",
    "Total tokens consumed",
    labelnames=["model", "type"],  # type: prompt, completion, total
)

# 延迟分布
llm_latency_seconds = Histogram(
    "llm_latency_seconds",
    "Latency of LLM requests in seconds",
    labelnames=["model", "stream"],
    buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, float("inf")),
)