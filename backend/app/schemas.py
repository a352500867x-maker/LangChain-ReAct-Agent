from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "intern@example.com",
                "display_name": "演示用户",
                "password": "Password123!",
            }
        }
    )
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"email": "demo@robocare.ai", "password": "Demo123!"}}
    )
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"refresh_token": "eyJ..."}})
    refresh_token: str


class UserView(ORMModel):
    id: str
    email: str
    display_name: str
    role: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserView


class ConversationCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"title": "R10 Pro 故障咨询"}})
    title: str = Field(default="新对话", min_length=1, max_length=160)


class ConversationView(ORMModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageView(ORMModel):
    id: str
    role: str
    content: str
    citations_json: str
    created_at: datetime


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "conversation_id": "9de3804a-37ad-4bc2-a36d-47e4d68d594d",
                "message": "机器人无法回充，应该如何排查？",
                "confirm_action": False,
            }
        }
    )
    conversation_id: str
    message: str = Field(min_length=1, max_length=4000)
    confirm_action: bool = False


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "run_id": "f55bc4ed-af2a-4fc5-9b35-6be5f28ef8ed",
                "rating": 1,
                "comment": "步骤清晰，引用准确",
            }
        }
    )
    run_id: str
    rating: int = Field(ge=-1, le=1)
    comment: str | None = Field(default=None, max_length=1000)


class DocumentView(ORMModel):
    id: str
    filename: str
    source: str
    content_type: str | None
    sha256: str
    version: int
    status: str
    chunk_count: int
    created_at: datetime


class JobView(ORMModel):
    id: str
    document_id: str
    status: str
    progress: int
    error: str | None
    created_at: datetime
    updated_at: datetime
