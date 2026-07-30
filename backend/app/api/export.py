from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import Optional
from io import BytesIO

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..data.permission_filter import PermissionScope
from ..agent.tools.export_excel import ExportExcelTool
import base64

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("/hours")
def export_hours_report(
    period_start: str = Query(..., description="开始日期 YYYY-MM-DD"),
    period_end: str = Query(..., description="结束日期 YYYY-MM-DD"),
    dept: Optional[str] = Query(None, description="部门名称"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """导出工时报表"""
    scope = PermissionScope(
        user_id=str(current_user.id),
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username
    )

    tool = ExportExcelTool(scope)
    result = tool.execute({
        "period_start": period_start,
        "period_end": period_end,
        "dept": dept,
        "report_type": "hours_report"
    })

    if not result.success:
        return {"error": result.error}

    excel_bytes = base64.b64decode(result.data["file_content_base64"])
    filename = result.data["filename"]

    return StreamingResponse(
        BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{filename}"
        }
    )
