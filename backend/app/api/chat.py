from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession
from app.core.logging import request_id_ctx
from app.repositories.conversations import ConversationRepository
from app.schemas import ChatRequest
from app.services.chat import ChatService

router = APIRouter(prefix="/chat", tags=["智能客服"])


@router.post(
    "/stream",
    summary="流式运行智能客服工作流",
    description=(
        "使用 Bearer Access Token。工单写操作仅在 confirm_action=true 时执行；"
        "响应只暴露可验证的执行事件，不暴露模型隐藏思维链。"
    ),
    responses={
        200: {
            "description": "固定顺序的 Server-Sent Events",
            "content": {
                "text/event-stream": {
                    "example": (
                        'event: run_started\\ndata: {"run_id":"...","trace_id":"...",'
                        '"intent":"troubleshoot"}\\n\\n'
                        'event: tool_started\\ndata: {"tool":"knowledge_search",'
                        '"label":"检索故障排除资料"}\\n\\n'
                        'event: tool_finished\\ndata: {"tool":"knowledge_search",'
                        '"status":"success","result_count":5}\\n\\n'
                        'event: citations\\ndata: {"items":[]}\\n\\n'
                        'event: token\\ndata: {"content":"请先检查滚刷"}\\n\\n'
                        'event: run_finished\\ndata: {"run_id":"...","latency_ms":428}\\n\\n'
                    )
                }
            },
        },
        401: {"description": "Access Token 缺失或失效"},
        404: {"description": "会话不存在或不属于当前用户"},
    },
)
def stream_chat(
    payload: ChatRequest, request: Request, db: DbSession, user: CurrentUser
) -> StreamingResponse:
    conversation = ConversationRepository(db).get_for_user(payload.conversation_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    generator = ChatService().stream(
        db,
        user,
        conversation,
        payload.message.strip(),
        payload.confirm_action,
        request.headers.get("X-Request-ID", request_id_ctx.get()),
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
