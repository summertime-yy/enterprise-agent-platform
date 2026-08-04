"""绩效计算核心纯函数（v0.2 绩效MVP）。

所有函数无副作用、零外部依赖，可 100% 单测。
公式与设计文档 2026-07-31-performance-report-design.md §2.3 严格 1:1 对齐。
"""
from typing import List, Optional


def _clamp(value: float, low: float, high: float) -> float:
    if value < low:
        return low
    if value > high:
        return high
    return value


# NOTE: v0.2绩效公式-不要随意修改，改则三同步
def calc_task_base(task_completion_rate: float) -> float:
    """C 任务基数 = task_completion_rate * 100，范围0~100（clamp(0,100)）"""
    return _clamp(task_completion_rate * 100, 0.0, 100.0)


# NOTE: v0.2绩效公式-不要随意修改，改则三同步
def calc_base_task_score(task_base: float, difficulty: float, quality_efficiency: float) -> float:
    """F 基础任务 = C * D * E * 0.8"""
    return task_base * _clamp(difficulty, 0.8, 1.1) * _clamp(quality_efficiency, 0.8, 1.1) * 0.8


# NOTE: v0.2绩效公式-不要随意修改，改则三同步
def calc_task_score(base_task_score: float, extra_task_score: float) -> float:
    """H 任务分 = (F + G) * 0.7"""
    return (base_task_score + _clamp(extra_task_score, 0.0, 20.0)) * 0.7


# NOTE: v0.2绩效公式-不要随意修改，改则三同步
def calc_work_hours_score(quarterly_avg_work_hours: float) -> float:
    """J 工时分 = (I - 8) * 3 + 15，结果 min=0（下限保护防负数）"""
    return max(0.0, (quarterly_avg_work_hours - 8) * 3 + 15)
