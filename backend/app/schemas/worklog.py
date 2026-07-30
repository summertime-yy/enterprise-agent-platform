from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class WorklogSummaryRequest(BaseModel):
    period_start: str
    period_end: str
    dept: Optional[str] = None
    view_type: Optional[str] = "summary"


class WorklogSummaryResponse(BaseModel):
    summary: Dict[str, Any]
    meta: Dict[str, Any]
