from pydantic import BaseModel
from typing import Optional


class FeedbackRequest(BaseModel):
    message_id: int
    rating: str  # thumbs_up / thumbs_down
    comment: Optional[str] = None
