from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


class ConversationListItem(BaseModel):
    id: int
    session_id: str
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    thinking: Optional[str] = None
    tool_call_id: Optional[str] = None
    tool_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class UpdateTitleRequest(BaseModel):
    title: str
