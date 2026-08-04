from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class PerformanceReportRequest(BaseModel):
    year: int
    quarter: str
    dept_lv1: Optional[str] = None
    dept_lv2: Optional[str] = None
    user_id: Optional[str] = None
    name: Optional[str] = None


class PerformanceKpis(BaseModel):
    total_employees: int
    avg_total_score: float
    a_rate: float
    d_rate: float


class PerformanceRow(BaseModel):
    seq: int
    user_id: str
    name: str
    task_base: float
    difficulty_coef: float
    quality_efficiency_coef: float
    base_task_score: float
    extra_task_score: float
    task_score: float
    quarterly_avg_work_hours: float
    work_hours_score: float
    total_score: float
    grade: str
    evaluation: Optional[str] = None
    dept_lv1: Optional[str] = None
    dept_lv2: Optional[str] = None


class PerformanceReportResponse(BaseModel):
    rows: List[PerformanceRow]
    grade_distribution: Dict[str, int]
    kpis: PerformanceKpis
    grade_counts_by_dept: Optional[Dict[str, Dict[str, int]]] = None
    row_count: int = 0
