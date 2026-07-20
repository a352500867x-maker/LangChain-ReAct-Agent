<div align="center">

# 智扫通 · RoboCare AI

**可追踪、可评测、可运营的扫地机器人智能服务台**

LangGraph · Hybrid RAG · FastAPI · Vue 3 · PostgreSQL · Qdrant · Celery

</div>

---

![智扫通登录、对话、Agent 轨迹与引用抽屉演示](assets/robocare-demo.gif)

## 项目定位

智扫通不是只有一个聊天框的 RAG Demo。它围绕扫地机器人售后场景，完成了用户咨询、知识检索、故障诊断、月度报告、人工确认工单和知识库运营闭环，并为每次 Agent 执行保留可追踪事件与资料引用。

项目面向 AI 应用开发实习岗位，重点体现三类能力：

- **Agent 工程**：LangGraph 显式状态图承载路由、工具执行、引用整理与回复准备；知识/故障分支使用受控 ReAct，报告采用确定性流程，写操作要求用户确认。
- **RAG 质量**：Qdrant Dense + BM25 双路召回、RRF 融合、可选 Qwen3-Rerank、页码级引用与回归评测。
- **完整交付**：FastAPI、JWT/RBAC、PostgreSQL、Redis/Celery、Vue 3、SSE、Prometheus、测试、CI 与 Docker Compose。

## 产品能力

| 模块 | 能力 |
| --- | --- |
| 智能客服 | 知识问答、故障诊断、逐字流式回答、多轮会话 |
| Agent 轨迹 | 展示意图、工具名称、执行状态、结果数量与耗时，不暴露隐藏思维链 |
| 资料引用 | 文件、页码、片段、相关分数，可在侧边抽屉核验 |
| 使用报告 | 基于设备真实记录的确定性数据查询与结构化报告生成 |
| 售后工单 | 写操作二次确认，创建后返回可追踪工单编号 |
| 知识运营 | 管理员上传、SHA-256 去重、异步索引、任务状态、失败重试与删除 |
| 可观测性 | JSON 日志、Request/Trace/Run ID、Prometheus 指标、可选 LangSmith |
| 评测 | 48 条中文样本，覆盖路由、三档 Recall@5 对比、型号术语、拒答、提示注入与写操作确认 |

## 架构

```mermaid
flowchart LR
    Vue[Vue 3 用户端 / 管理端] -->|JWT + SSE| API[FastAPI]
    API --> Graph[LangGraph 显式状态图]
    Graph --> QA[受控 ReAct 知识问答 / 故障诊断]
    Graph --> Report[确定性使用报告]
    Graph --> Ticket[确认后创建工单]
    QA --> RAG[Dense + BM25 + RRF + Rerank]
    RAG --> Qdrant[(Qdrant)]
    API --> PG[(PostgreSQL)]
    API --> Redis[(Redis)]
    Redis --> Worker[Celery Worker]
    Worker --> Qdrant
    Graph --> Model[Qwen / OpenAI-compatible]
```

核心执行流程：

```mermaid
flowchart TD
    Start[收到用户问题] --> Intent[意图识别]
    Intent -->|知识 / 故障| ReAct[受控 ReAct]
    ReAct --> Search[Dense + BM25 检索]
    Search --> Cite[引用整理]
    Intent -->|使用报告| Report[确定性数据查询]
    Intent -->|售后工单| Confirm{用户已确认?}
    Confirm -->|否| Preview[仅预览，不写库]
    Confirm -->|是| Ticket[创建工单]
    Cite --> Answer[流式回复]
    Report --> Answer
    Preview --> Answer
    Ticket --> Answer
```

更完整的取舍说明见 [架构文档](docs/architecture.md)，可重复证据见 [交付验收记录](docs/acceptance.md)，面试讲解方式见 [面试提纲](docs/interview-guide.md)。

## 快速启动

### Docker Compose（推荐）

需要 Docker 与 Docker Compose。

```bash
cp .env.example .env
```

如需完全离线体验，将 `.env` 中的模型配置改为：

```env
AI_PROVIDER=fake
```

使用通义千问时保留 `AI_PROVIDER=dashscope` 并设置：

```env
AI_API_KEY=你的百炼APIKey
```

启动所有服务：

```bash
docker compose up --build
```

访问：

- Web 产品端：http://localhost:8080
- OpenAPI 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/health
- Prometheus 指标：http://localhost:8000/metrics

演示账号：

| 角色 | 邮箱 | 密码 |
| --- | --- | --- |
| 用户 | `demo@robocare.ai` | `Demo123!` |
| 管理员 | `admin@robocare.ai` | `Admin123!` |

> 演示密码只用于本地种子数据，公开部署前必须修改。

### 本地开发

后端要求 Python 3.12：

```bash
python -m venv .venv
.venv/Scripts/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --app-dir backend --reload
```

前端要求 Node.js LTS：

```bash
cd frontend
npm install
npm run dev
```

本地运行 Qdrant 与 Redis 时可以只启动基础服务：

```bash
docker compose up postgres redis qdrant
```

## API 与 SSE 协议

主要接口：

- `POST /api/v1/auth/register|login|refresh`
- `GET|POST /api/v1/conversations`
- `GET /api/v1/conversations/{id}/messages`
- `POST /api/v1/chat/stream`
- `POST /api/v1/feedback`
- `GET|POST|DELETE /api/v1/admin/documents`
- `GET /api/v1/admin/jobs/{id}`

聊天接口使用固定 SSE 事件：

```text
run_started → tool_started → tool_finished → citations → token* → run_finished
```

异常统一发送 `error` 事件。前端以同一协议同时驱动回答文本、引用抽屉和 Agent 路径面板。

请求示例：

```bash
curl -N http://localhost:8000/api/v1/chat/stream \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id":"<id>","message":"机器人无法回充，如何排查？","confirm_action":false}'
```

## 测试与评测

```bash
pytest --cov=app --cov-report=term-missing
cd frontend && npm run build
```

运行无外部服务依赖的意图路由评测：

```bash
set PYTHONPATH=backend
python evaluation/run_eval.py
```

知识库完成索引后运行 Recall@5：

```bash
python evaluation/run_eval.py --retrieval
```

当前 Docker 离线演示模式实测（48 条总样本，其中 20 条检索标注）：

| 配置 | Recall@5 |
| --- | ---: |
| Dense | 0.90 |
| Dense + BM25 + RRF | **1.00** |
| Dense + BM25 + RRF + Fake Rerank | 0.85 |

路由成功率 100%，知识回答引用覆盖率 100%。离线 Fake Rerank 仅用于可重复回归；接入 Qwen3-Rerank 后应重新运行真实模型评测，而不是沿用此分数。

验收目标：

- 意图/工具路由成功率 ≥ 90%
- Recall@5 ≥ 0.85
- 知识库回答引用覆盖率 100%
- 核心后端测试覆盖率 ≥ 80%

## 工程结构

```text
backend/app/
├── api/          # 认证、会话、聊天、反馈、知识库接口
├── ai/           # Provider、受控 ReAct、LangGraph 工作流、混合检索
├── core/         # 配置、安全与结构化日志
├── db/           # SQLAlchemy 模型、Session、种子数据
├── services/     # 对话与文档应用服务
└── workers/      # Celery 索引任务

frontend/src/
├── views/        # 登录、客服工作台、知识库运营
├── services/     # HTTP 与 SSE 客户端
└── stores/       # Pinia 登录状态

evaluation/       # 中文评测数据与可重复执行脚本
docs/             # 架构取舍与面试讲解材料
```

## 关键设计取舍

- **不让 Agent 控制一切**：报告查询顺序固定，确定性流程比自由工具调用更可靠。
- **不展示思维链**：展示可核验的工具事件、耗时和引用即可满足调试与解释需求。
- **不直接相加检索分数**：Dense 与 BM25 分数尺度不同，通过 RRF 使用排名融合。
- **外部平台可选**：没有 LangSmith 账号也能使用日志和 Prometheus；配置 Key 后可启用更完整追踪。
- **模型可替换**：默认百炼，同时通过 OpenAI 兼容协议切换其他模型，测试使用确定性 Fake Provider。

## License

[MIT](LICENSE)
