from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class FeedbackCreate(BaseModel):
    rating: str
    message_id: Optional[int] = None
    conversation_id: Optional[int] = None
    category: Optional[str] = None
    comment: Optional[str] = None


class FeedbackUpdateStatus(BaseModel):
    status: str


class FeedbackResponse(BaseModel):
    id: int
    user_id: int
    message_id: Optional[int] = None
    conversation_id: Optional[int] = None
    rating: str
    category: Optional[str] = None
    comment: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class FeedbackStatsResponse(BaseModel):
    total: int
    thumbs_up: int
    thumbs_down: int
    pending: int
    resolved: int
