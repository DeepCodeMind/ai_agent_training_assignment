# LLM 统一模型调用服务 — 需求与设计决策

## 目标

实现一个本地部署的 LLM 统一模型调用服务，对外暴露 OpenAI Chat Completions 兼容 API，对内通过适配器模式路由到不同模型后端。目前仅对接 DeepSeek，架构预留扩展能力。

## 设计决策汇总

### 1. 架构与部署

| 决策 | 选择 | 说明 |
|---|---|---|
| 部署形态 | **独立 API 服务** | 非 SDK/Library，作为独立 HTTP 服务运行 |
| 语言/运行时 | **Python + FastAPI** | LLM 生态工具链最成熟 |
| 对外协议 | **OpenAI Chat Completions** (`/v1/chat/completions`) | 事实标准，DeepSeek 原生兼容，客户端零学习成本 |
| 对内适配 | **适配器模式** | 每个模型一个适配器，当前 DeepSeek 直接透传 |
| 项目结构 | **扁平功能模块** | `routers/` `adapters/` `schemas/` `services/` `storage/` `core/` |

### 2. 核心能力

| 能力 | 方案 | 实现要点 |
|---|---|---|
| 流式输出 | **SSE 逐块返回** | `stream=true` 时，FastAPI `StreamingResponse` |
| 结构化输出 | **模型返回 + 服务端 JSON 校验** | `response_format` 指定 JSON 模式，返回后用 `json.loads()` 校验合法性 |
| 提示词版本管理 | **中等深度** | Jinja2 模板引擎 + SQLite 单表版本化存储，支持 CRUD 和版本引用 |

### 3. 可观测性

| 维度 | 方案 | 说明 |
|---|---|---|
| 请求追踪 | **手动中间件 + contextvars** | 每个请求生成 `request_id`，注入日志上下文 |
| 日志 | **结构化日志（loguru）** | 包含 `request_id`、`model`、`latency`、`tokens` 等字段 |
| 指标 | **Prometheus 细分指标** | 按 `model`、`status`、`stream` 标签拆分的请求数、Token 数、延迟直方图 |

### 4. 韧性设计

| 机制 | 方案 | 细节 |
|---|---|---|
| 错误码 | **HTTP 状态码 + 机器可读 code 字符串** | OpenAI 兼容格式 `{ "error": { "message": "...", "type": "...", "code": "..." } }` |
| 重试 | **指数退避，最多 3 次** | 仅对可重试错误（超时、5xx）触发 |
| 限流 | **内存令牌桶，按模型独立** | 超限返回 429 |

### 5. 配置与安全

| 项目 | 方案 |
|---|---|
| 敏感信息（API Key 等） | **环境变量** |
| 非敏感配置（模型列表、限流阈值） | **YAML 配置文件** |
| 鉴权 | **开发阶段无鉴权，后续加 API Key 校验** |
| 数据库 | **SQLite**（零运维，本地运行） |

### 6. 工程质量

| 项目 | 方案 |
|---|---|
| 依赖管理 | **uv** |
| 测试 | **pytest 单元测试 + httpx mock 集成测试** |
| API 文档 | FastAPI 自动生成 OpenAPI 文档 |

## MVP 实现路线图

### Phase 1 — 基础链路
- 非流式 Chat Completions 端点
- DeepSeek 适配器（透传）
- 配置加载（环境变量 + YAML）
- 统一错误码格式
- 运行验证：`curl` 调通一次完整调用

### Phase 2 — 流式 + 可观测性
- 流式 SSE 响应
- 请求 ID 中间件 + 结构化日志
- Prometheus 指标暴露（`/metrics`）

### Phase 3 — 提示词 + 韧性
- Jinja2 模板引擎 + SQLite 模板存储
- 模板 CRUD API + 版本引用
- 指数退避重试 + 令牌桶限流

### Phase 4 — 结构化输出 + 鉴权
- `response_format` 支持 + 服务端 JSON 校验
- API Key 鉴权中间件
- 补充集成测试

## 提示词模板存储结构（SQLite）

```sql
CREATE TABLE prompt_templates (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    template TEXT NOT NULL,
    variables TEXT,           -- JSON array，如 ["source_lang", "target_lang"]
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, version)
);
```

## 项目目录结构

```
llm_gateway/
├── main.py              # FastAPI 应用入口
├── config.yaml          # 非敏感配置
├── pyproject.toml       # 依赖管理（uv）
├── routers/             # API 路由
│   └── chat.py          # /v1/chat/completions
├── adapters/            # 模型适配器
│   ├── base.py          # 抽象基类
│   └── deepseek.py      # DeepSeek 适配器
├── schemas/             # 请求/响应模型（Pydantic）
│   ├── chat.py          # Chat Completions 请求/响应
│   └── error.py         # 统一错误格式
├── services/            # 业务逻辑
│   ├── chat_service.py  # 调用编排
│   └── prompt_service.py # 模板管理
├── storage/             # 持久化
│   ├── db.py            # SQLite 初始化
│   └── prompt_repo.py   # 模板 CRUD
├── core/                # 横切关注点
│   ├── config.py        # 配置加载
│   ├── limiter.py       # 令牌桶限流
│   ├── retry.py         # 指数退避重试
│   ├── metrics.py       # Prometheus 指标
│   └── middleware.py    # 请求 ID 中间件
└── tests/               # 测试
    ├── test_adapters/
    ├── test_services/
    └── test_api/
```