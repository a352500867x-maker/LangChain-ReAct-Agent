from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Conversation, Message


class ConversationRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_for_user(self, user_id: str) -> list[Conversation]:
        return list(
            self.db.scalars(
                select(Conversation)
                .where(Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc())
            )
        )

    def get_for_user(self, conversation_id: str, user_id: str) -> Conversation | None:
        return self.db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )

    def create(self, user_id: str, title: str) -> Conversation:
        conversation = Conversation(user_id=user_id, title=title)
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def messages(self, conversation_id: str, limit: int | None = None) -> list[Message]:
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc() if limit else Message.created_at)
        )
        if limit:
            query = query.limit(limit)
        messages = list(self.db.scalars(query))
        if limit:
            messages.reverse()
        return messages

    def delete(self, conversation: Conversation) -> None:
        self.db.delete(conversation)
        self.db.commit()
