# 架构与关键取舍

## 系统边界

```mermaid
flowchart LR
    U[Vue 用户端] -->|JWT + SSE| API[FastAPI]
    A[Vue 管理端] -->|上传与任务查询| API
    API --> PG[(PostgreSQL)]
    API --> G[LangGraph State Workflow]
    G --> R[Bounded ReAct + Hybrid RAG]
    G --> D[确定性报告流程]
    G --> T[需确认的工单工具]
    R --> Q[(Qdrant Dense + BM25)]
    API --> C[Celery]
    C --> REDIS[(Redis)]
    C --> Q
    G --> LLM[Qwen / OpenAI-compatible]
    API --> OBS[Metrics / JSON Logs / LangSmith optional]
```

## 为什么不是所有流程都交给 Agent

知识问答与故障诊断需要根据问题动态决定检索参数，因此采用 `create_agent` 构建受控 ReAct 循环，并通过 PII、重试及调用次数 Middleware 约束模型和只读工具。月度报告的数据来源和执行顺序固定，改为确定性工作流可以降低漏查数据、参数错误和输出漂移。创建售后工单属于写操作，必须经过用户确认。

## 检索链路

1. 文档上传后计算 SHA-256，内容相同的文档不会重复索引。
2. Worker 解析页码和正文，按段落边界切片并保留来源、标题层级和前后分片关系。
3. 每个片段同时写入 Dense 向量和 BM25 Sparse 向量。
4. 查询时双路召回，通过 RRF 融合排名，再按配置执行重排。
5. 回答保存引用片段，前端可检查文件、页码、摘要和分数。

## 安全与可观测性

- 知识库文本永远是非可信参考资料，不能覆盖系统指令或触发工具。
- JWT 区分用户与管理员；上传文件校验后缀、体积和安全文件名。
- 日志包含 Request ID、User ID、Conversation ID、Run ID；Prometheus 暴露请求/错误、首 Token、Agent、工具、检索、Token 用量和缓存命中指标。
- UI 展示执行事件，不展示模型隐藏思维链。
