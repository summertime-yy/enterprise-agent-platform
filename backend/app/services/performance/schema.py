"""绩效报表数据结构（v0.2 绩效MVP批次2）。

TypedDict定义：与Excel表头A~M 1:1对应，build_performance_report返回List[PerfReportRow]。
"""
from typing import List, Optional, Dict, Any
try:
    from typing import TypedDict
except ImportError:
    from typing_extensions import TypedDict


class PerfReportRow(TypedDict, total=False):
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
    evaluation: str


class PerformanceReportRequest(TypedDict, total=False):
    year: int
    quarter: str
    dept_lv1: Optional[str]
    dept_lv2: Optional[str]
    user_id: Optional[str]
    name: Optional[str]
    scope_user_id: Optional[str]
    scope_dept_lv1: Optional[str]
    scope_role: str


class PerformanceReportResponse(TypedDict, total=False):
    excel_file_path: str
    row_count: int
    summary: str
    grade_distribution: Dict[str, int]
    rows: List[Dict[str, Any]]
