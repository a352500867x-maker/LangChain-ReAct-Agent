# 交付验收记录

本页记录当前版本的可重复验收口径，避免只凭截图或 README 宣称功能完成。

## 自动化质量门禁

| 项目 | 命令 | 当前结果 |
| --- | --- | --- |
| Python 静态检查 | `ruff check backend evaluation` | 通过 |
| Python 类型检查 | `mypy backend/app` | 通过 |
| 后端测试与覆盖率 | `pytest --cov=app --cov-fail-under=80` | 25 项通过，81%+ |
| 前端类型与构建 | `npm run build` | 通过 |
| 浏览器 E2E | `E2E_FULL_STACK=1 npm run test:e2e` | 3 项通过 |
| Docker 配置 | `docker compose config --quiet` | 通过 |
| 全栈启动 | `docker compose up -d --build` | 6 个服务健康 |

## 功能验收映射

| 能力 | 权威证据 |
| --- | --- |
| Access/Refresh JWT、Argon2、RBAC | 认证 API 测试；用户访问管理接口返回 403 |
| 多轮会话与持久化 | PostgreSQL `messages` / `agent_runs`；LangGraph `checkpoints` 表 |
| 显式 Agent 流程 | `workflow.py` 中意图、规划、工具、引用、回复节点与 PostgreSQL Checkpointer |
| 受控 ReAct | `create_agent` + PII、模型/工具重试、调用上限 Middleware |
| 写操作确认 | E2E/API 验证预览不写库、确认后生成 Ticket |
| 混合 RAG | Qdrant Dense + 中文 BM25 Sparse + RRF，可选 Qwen3-Rerank |
| 文档运营 | PDF/TXT/MD/DOCX、SHA-256、版本、来源、标题层级、分片关系、Celery 状态与重建 |
| SSE 契约 | 固定事件顺序；前端同时驱动回答、引用抽屉和执行轨迹 |
| 可观测性 | JSON 上下文日志；请求/错误/TTFT/Run/工具/检索/Token/缓存 Prometheus 指标 |
| 产品体验 | 登录、会话、引用、轨迹、报告、反馈、工单确认、知识管理与评测对比 |
| 容器交付 | API 自动迁移，Worker 自动导入演示资料，Web/API/Worker/PG/Redis/Qdrant 健康检查 |

## 评测结果

评测集共 48 条，覆盖 FAQ、故障、型号术语、报告、工具选择、拒答、提示注入和写操作确认；其中 20 条具有检索相关性标注。

| 指标 | 结果 | 门槛 |
| --- | ---: | ---: |
| 路由/工具选择 | 1.00 | ≥ 0.90 |
| Dense Recall@5 | 0.90 | 对比项 |
| Hybrid RRF Recall@5 | 1.00 | ≥ 0.85 |
| Hybrid + Fake Rerank Recall@5 | 0.85 | ≥ 0.85 |
| 引用覆盖率 | 1.00 | 1.00 |

真实 Qwen 与 Qwen3-Rerank 评测通过手动 GitHub Actions 工作流执行，避免普通 CI 持续产生模型费用。
