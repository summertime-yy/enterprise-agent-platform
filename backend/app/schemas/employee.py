from pydantic import BaseModel
from typing import Optional


class EmployeeQueryRequest(BaseModel):
    dept: Optional[str] = None
    user_type: Optional[str] = None
    view_type: Optional[str] = "list"
