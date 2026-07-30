from pydantic import BaseModel
from typing import Optional


class TaskQueryRequest(BaseModel):
    project_name: Optional[str] = None
    status: Optional[str] = None
    view_type: Optional[str] = "count"
