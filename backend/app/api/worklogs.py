from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..schemas.worklog import WorklogSummaryRequest, WorklogSummaryResponse
from ..data.permission_filter import PermissionScope, PermissionFilter
from ..data.data_loader import data_loader
from ..core import HoursAnalyzer, AnalysisConfig, PeriodConfig, EmployeeFilters

router = APIRouter(prefix="/api/worklogs", tags=["worklogs"])


@router.get("/summary")
def get_worklog_summary(
    period_start: str = Query(..., description="开始日期 YYYY-MM-DD"),
    period_end: str = Query(..., description="结束日期 YYYY-MM-DD"),
    dept: Optional[str] = Query(None, description="部门名称"),
    view_type: str = Query("summary", description="视图类型 summary/detail/project_breakdown"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """工时汇总查询"""
    scope = PermissionScope(
        user_id=str(current_user.id),
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username
    )
    pf = PermissionFilter(scope)

    data_loader.load_all()
    employees = pf.filter_employees(data_loader.employees)
    allowed_ids = pf.get_allowed_employee_ids(data_loader.employees)

    period = PeriodConfig(start=period_start, end=period_end)

    filter_kwargs = {}
    if dept:
        filter_kwargs["depts"] = [dept]

    emp_filters = EmployeeFilters(**filter_kwargs) if filter_kwargs else EmployeeFilters()
    config = AnalysisConfig(period=period, filters=emp_filters)

    worklogs = pf.filter_worklogs(data_loader.worklogs, allowed_ids)
    analyzer = HoursAnalyzer(employees, worklogs, config)
    result = analyzer.analyze()

    return {"summary": result["summary"], "meta": result["meta"]}


@router.get("/detail")
def get_worklog_detail(
    period_start: str = Query(..., description="开始日期 YYYY-MM-DD"),
    period_end: str = Query(..., description="结束日期 YYYY-MM-DD"),
    dept: Optional[str] = Query(None, description="部门名称"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """工时明细查询"""
    scope = PermissionScope(
        user_id=str(current_user.id),
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username
    )
    pf = PermissionFilter(scope)

    data_loader.load_all()
    employees = pf.filter_employees(data_loader.employees)
    allowed_ids = pf.get_allowed_employee_ids(data_loader.employees)

    period = PeriodConfig(start=period_start, end=period_end)

    filter_kwargs = {}
    if dept:
        filter_kwargs["depts"] = [dept]

    emp_filters = EmployeeFilters(**filter_kwargs) if filter_kwargs else EmployeeFilters()
    config = AnalysisConfig(period=period, filters=emp_filters)

    worklogs = pf.filter_worklogs(data_loader.worklogs, allowed_ids)
    analyzer = HoursAnalyzer(employees, worklogs, config)
    result = analyzer.analyze()

    return {"employee_detail": result["employee_detail"], "meta": result["meta"]}
