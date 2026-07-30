from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..data.permission_filter import PermissionScope
from ..agent.tools.query_tasks import QueryTasksTool

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("")
def get_tasks(
    project_name: Optional[str] = Query(None, description="项目名称"),
    status: Optional[str] = Query(None, description="任务状态"),
    view_type: str = Query("count", description="视图类型 list/detail/count"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """任务数据查询"""
    scope = PermissionScope(
        user_id=str(current_user.id),
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username
    )

    tool = QueryTasksTool(scope)
    result = tool.execute({
        "project_name": project_name,
        "status": status,
        "view_type": view_type
    })

    if not result.success:
        return {"error": result.error}
    return result.data
