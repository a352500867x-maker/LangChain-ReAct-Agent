from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.db.models import Conversation, Message
from app.repositories.conversations import ConversationRepository
from app.schemas import ConversationCreate, ConversationView, MessageView

router = APIRouter(prefix="/conversations", tags=["会话"])


@router.get("", response_model=list[ConversationView])
def list_conversations(db: DbSession, user: CurrentUser) -> list[Conversation]:
    return ConversationRepository(db).list_for_user(user.id)


@router.post("", response_model=ConversationView, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate, db: DbSession, user: CurrentUser
) -> Conversation:
    return ConversationRepository(db).create(user.id, payload.title.strip())


@router.get("/{conversation_id}/messages", response_model=list[MessageView])
def list_messages(conversation_id: str, db: DbSession, user: CurrentUser) -> list[Message]:
    conversations = ConversationRepository(db)
    conversation = conversations.get_for_user(conversation_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conversations.messages(conversation_id)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: str, db: DbSession, user: CurrentUser) -> None:
    conversations = ConversationRepository(db)
    conversation = conversations.get_for_user(conversation_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    conversations.delete(conversation)
