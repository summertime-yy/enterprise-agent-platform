"""绩效计算服务包（v0.2 绩效MVP）。

导出核心纯函数+编排service+导出exporter+schema，供Tool层调用。
"""
from .calculator import (
    calc_task_base,
    calc_base_task_score,
    calc_task_score,
    calc_work_hours_score,
)
from .aggregator import aggregate_quarterly_avg_work_hours
from .grading import distribute_grade
from .schema import PerfReportRow
from .service import build_performance_report
from .exporter import export_to_excel

__all__ = [
    "calc_task_base",
    "calc_base_task_score",
    "calc_task_score",
    "calc_work_hours_score",
    "aggregate_quarterly_avg_work_hours",
    "distribute_grade",
    "PerfReportRow",
    "build_performance_report",
    "export_to_excel",
]
