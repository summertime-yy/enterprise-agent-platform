from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..data.permission_filter import PermissionScope, PermissionFilter
from ..data.data_loader import data_loader
from ..agent.tools.query_employees import QueryEmployeesTool

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("")
def get_employees(
    dept: Optional[str] = Query(None, description="部门名称"),
    user_type: Optional[str] = Query(None, description="人员类型"),
    view_type: str = Query("list", description="视图类型 list/detail/count"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """人员数据查询"""
    scope = PermissionScope(
        user_id=str(current_user.id),
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username
    )

    tool = QueryEmployeesTool(scope)
    result = tool.execute({
        "dept": dept,
        "user_type": user_type,
        "view_type": view_type
    })

    if not result.success:
        return {"error": result.error}
    return result.data
