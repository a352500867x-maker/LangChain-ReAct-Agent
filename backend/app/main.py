import logging
from contextlib import asynccontextmanager
from time import perf_counter
from typing import cast
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from redis import Redis
from sqlalchemy import text

from app.ai.workflow import get_workflow_runtime
from app.api import admin, auth, chat, conversations, feedback
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_ctx
from app.db.init_db import init_database
from app.db.session import engine
from app.metrics import http_errors, http_latency, http_requests

settings = get_settings()
configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    init_database()
    get_workflow_runtime().initialize()
    try:
        yield
    finally:
        get_workflow_runtime().close()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="面向扫地机器人售后场景的 LangGraph Agent 与混合 RAG 服务",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", uuid4().hex)
    token = request_id_ctx.set(request_id)
    started = perf_counter()
    try:
        if settings.rate_limit_enabled and request.url.path.startswith(settings.api_prefix):
            client_host = request.client.host if request.client else "unknown"
            redis_client = Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.1,
                socket_timeout=0.1,
            )
            try:
                minute_bucket = int(perf_counter() // 60)
                key = f"rate:{client_host}:{minute_bucket}"
                count = cast(int, redis_client.incr(key))
                if count == 1:
                    redis_client.expire(key, 70)
                if count > settings.rate_limit_per_minute:
                    response = JSONResponse(status_code=429, content={"detail": "请求过于频繁"})
                    response.headers["Retry-After"] = "60"
                else:
                    response = await call_next(request)
            except Exception:
                response = await call_next(request)
        else:
            response = await call_next(request)
    except Exception:
        logger.exception("unhandled_request_error", extra={"request_id": request_id})
        response = JSONResponse(
            status_code=500, content={"detail": "服务器内部错误", "request_id": request_id}
        )
    finally:
        request_id_ctx.reset(token)
    response.headers["X-Request-ID"] = request_id
    elapsed = perf_counter() - started
    response.headers["X-Response-Time"] = f"{elapsed * 1000:.2f}ms"
    http_requests.labels(request.method, request.url.path, response.status_code).inc()
    http_latency.labels(request.method, request.url.path).observe(elapsed)
    if response.status_code >= 400:
        http_errors.labels(request.method, request.url.path, response.status_code).inc()
    return response


for router in (auth.router, conversations.router, chat.router, feedback.router, admin.router):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/health", tags=["系统"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "robocare-api"}


@app.get("/ready", tags=["系统"])
def ready(response: Response) -> dict[str, str | bool | list[str]]:
    hints: list[str] = []
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database = "ready"
    except Exception:
        database = "unavailable"
        hints.append("检查 DATABASE_URL 与数据库服务状态")
    try:
        Redis.from_url(settings.redis_url, socket_connect_timeout=0.2).ping()
        redis_status = "ready"
    except Exception:
        redis_status = "unavailable"
        hints.append("检查 REDIS_URL 与 Redis 服务状态")
    try:
        from qdrant_client import QdrantClient

        QdrantClient(
            url=settings.qdrant_url, timeout=1, check_compatibility=False
        ).get_collections()
        qdrant_status = "ready"
    except Exception:
        qdrant_status = "unavailable"
        hints.append("检查 QDRANT_URL 与 Qdrant 服务状态")
    if not settings.ai_configured:
        hints.append("设置 AI_API_KEY，或使用 AI_PROVIDER=fake 进入离线演示模式")
    all_ready = (
        database == redis_status == qdrant_status == "ready" and settings.ai_configured
    )
    if not all_ready:
        response.status_code = 503
    return {
        "status": "ready" if all_ready else "degraded",
        "database": database,
        "redis": redis_status,
        "qdrant": qdrant_status,
        "ai_configured": settings.ai_configured,
        "hints": hints,
    }


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
