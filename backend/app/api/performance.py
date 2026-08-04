from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import Optional
from io import BytesIO
from collections import Counter
from urllib.parse import quote

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..data.permission_filter import PermissionScope
from ..services.performance.service import (
    build_performance_report,
    _scope_kwargs,
    enrich_with_depts,
)
from ..services.performance.exporter import export_to_excel

router = APIRouter(prefix="/api/performance", tags=["performance"])


def _make_meta(rows):
    n = len(rows)
    grades = [r["grade"] for r in rows]
    gd = {"A": 0, "B": 0, "C": 0, "D": 0}
    gd.update(dict(Counter(grades)))
    total_k = sum(r["total_score"] for r in rows)
    kpis = {
        "total_employees": n,
        "avg_total_score": round(total_k / n, 3) if n else 0.0,
        "a_rate": round(gd["A"] * 100 / n, 2) if n else 0.0,
        "d_rate": round(gd["D"] * 100 / n, 2) if n else 0.0,
    }
    return gd, kpis


@router.get("/report")
def get_performance_report(
    year: int = Query(..., description="年份"),
    quarter: str = Query(..., description="季度 Q1/Q2/Q3/Q4"),
    dept_lv1: Optional[str] = Query(None, description="一级部门"),
    dept_lv2: Optional[str] = Query(None, description="二级部门"),
    user_id: Optional[str] = Query(None, description="员工ID"),
    name: Optional[str] = Query(None, description="姓名"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scope = PermissionScope(
        user_id=f"EMP{current_user.id:03d}",
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username,
    )
    skw = _scope_kwargs(scope, dept_lv2)
    if dept_lv1:
        skw["dept_lv1"] = dept_lv1
    if dept_lv2 and "dept_lv2" not in skw:
        skw["dept_lv2"] = dept_lv2
    if user_id:
        skw["user_id"] = user_id
    if name:
        skw["name"] = name
    rows = build_performance_report(year=year, quarter=quarter, **skw)
    rows = enrich_with_depts(rows)
    gd, kpis = _make_meta(rows)
    grade_counts_by_dept: dict = {}
    for r in rows:
        d1 = r.get("dept_lv1") or "未知"
        g = r["grade"]
        grade_counts_by_dept.setdefault(d1, {"A": 0, "B": 0, "C": 0, "D": 0})
        grade_counts_by_dept[d1][g] = grade_counts_by_dept[d1].get(g, 0) + 1
    return {
        "rows": rows,
        "grade_distribution": gd,
        "kpi": kpis,
        "kpis": kpis,
        "row_count": len(rows),
        "grade_counts_by_dept": grade_counts_by_dept,
    }


@router.get("/export")
def export_performance(
    year: int = Query(..., description="年份"),
    quarter: str = Query(..., description="季度 Q1/Q2/Q3/Q4"),
    dept_lv1: Optional[str] = Query(None, description="一级部门"),
    dept_lv2: Optional[str] = Query(None, description="二级部门"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scope = PermissionScope(
        user_id=f"EMP{current_user.id:03d}",
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username,
    )
    skw = _scope_kwargs(scope, dept_lv2)
    if dept_lv1:
        skw["dept_lv1"] = dept_lv1
    if dept_lv2 and "dept_lv2" not in skw:
        skw["dept_lv2"] = dept_lv2
    rows = build_performance_report(year=year, quarter=quarter, **skw)
    rows = enrich_with_depts(rows)
    path = export_to_excel(rows, year=year, quarter=quarter, dept_lv1=dept_lv1, dept_lv2=dept_lv2)
    with open(path, "rb") as f:
        data = f.read()
    import os
    filename = os.path.basename(path)
    return StreamingResponse(
        BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"
        },
    )
