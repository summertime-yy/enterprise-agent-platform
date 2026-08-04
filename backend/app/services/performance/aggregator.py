"""绩效考勤聚合（v0.2 绩效MVP）。

纯函数，仅依赖标准库 datetime；缺失月份自动跳过，不补 0。
"""
from typing import List, Optional


# NOTE: v0.2绩效公式-不要随意修改，改则三同步
def aggregate_quarterly_avg_work_hours(monthly_hours: List[Optional[float]]) -> float:
    """季度日平均工时 = 该季度存在的月度 work_hours_avg_day 求平均（空月/None跳过）。

    - 缺月不补 0，只平均存在的月份；
    - 全部缺失（入职不满季度）兜底返回 8.0。
    """
    valid = [h for h in monthly_hours if h is not None]
    if not valid:
        return 8.0
    return sum(valid) / len(valid)
