"""
分析配置Schema - 工时分析相关配置
所有用户特殊需求通过配置表达，不重写代码
"""
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import date


@dataclass
class PeriodConfig:
    """考核周期配置"""
    start: str = "2025-01-01"
    end: str = "2025-03-31"
    daily_work_hours: int = 8

    @property
    def start_date(self) -> date:
        return date.fromisoformat(self.start)

    @property
    def end_date(self) -> date:
        return date.fromisoformat(self.end)

    @property
    def standard_hours(self) -> int:
        """计算标准工时（工作日 x 每日工时）"""
        workdays = 0
        d = self.start_date
        while d <= self.end_date:
            if d.weekday() < 5:
                workdays += 1
            d = date.fromordinal(d.toordinal() + 1)
        return workdays * self.daily_work_hours


@dataclass
class EmployeeFilters:
    """人员过滤配置 - 覆盖各种筛选场景"""
    # 部门过滤
    depts: Optional[List[str]] = None              # 指定部门列表，None=全部
    exclude_depts: Optional[List[str]] = None      # 排除部门

    # 人员过滤
    exclude_users: Optional[List[str]] = None      # 排除特定人（user_id或user_name）
    include_only: Optional[List[str]] = None       # 只看指定人（user_id或user_name）

    # 人员类型过滤
    user_types: Optional[List[str]] = None         # 如 ["正式员工"]
    exclude_interns: bool = True                   # 是否过滤实习生 (user_type == "2")
    exclude_resigned: bool = True                  # 是否过滤已离职 (status == "1")
    exclude_pending: bool = True                   # 是否过滤待入职 (status == "2")

    # 角色过滤
    leaders_only: bool = False                     # 只看部门负责人


@dataclass
class AnalysisConfig:
    """分析总配置 - 用户的任何特殊需求都表达为此配置的变体"""
    period: PeriodConfig = field(default_factory=PeriodConfig)
    filters: EmployeeFilters = field(default_factory=EmployeeFilters)

    # ---- 便捷工厂方法：常见场景快速创建配置 ----

    @classmethod
    def for_single_person(cls, user_id_or_name: str, period: Optional[PeriodConfig] = None) -> "AnalysisConfig":
        """单人工时分析配置"""
        cfg = cls(
            period=period or PeriodConfig(),
            filters=EmployeeFilters(include_only=[user_id_or_name]),
        )
        return cfg

    @classmethod
    def for_dept_hours(cls, dept: str, period: Optional[PeriodConfig] = None) -> "AnalysisConfig":
        """部门工时分析配置"""
        cfg = cls(
            period=period or PeriodConfig(),
            filters=EmployeeFilters(depts=[dept]),
        )
        return cfg

    @classmethod
    def for_leaders_only(cls, period: Optional[PeriodConfig] = None) -> "AnalysisConfig":
        """仅负责人工时分析配置"""
        cfg = cls(
            period=period or PeriodConfig(),
            filters=EmployeeFilters(leaders_only=True, exclude_interns=True),
        )
        return cfg
