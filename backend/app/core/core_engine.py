"""
工时分析核心引擎 - 配置驱动

设计原则：
- 核心计算逻辑与配置完全分离
- 所有用户特殊需求通过 AnalysisConfig 表达
- 不重写代码，只调整配置参数
- 数据从外部传入（便于权限过滤层先过滤再传入）
"""
from collections import defaultdict
from datetime import date
from typing import Dict, List, Any

from .analysis_config import AnalysisConfig


# ==================== 过滤引擎 ====================

class FilterEngine:
    """根据配置过滤数据，所有筛选逻辑集中在此处"""

    def __init__(self, config: AnalysisConfig):
        self.cfg = config.filters
        self.period = config.period

    def filter_employees(self, employees: Dict[str, Dict]) -> Dict[str, Dict]:
        result = {}
        for eid, emp in employees.items():
            # 状态过滤
            if self.cfg.exclude_resigned and emp.get("status") == "1":
                continue
            if self.cfg.exclude_pending and emp.get("status") == "2":
                continue

            # 实习生过滤
            if self.cfg.exclude_interns and emp.get("user_type") == "2":
                continue

            # 部门过滤
            dept = emp.get("dept_lv2", "")
            if self.cfg.depts and dept not in self.cfg.depts:
                continue
            if self.cfg.exclude_depts and dept in self.cfg.exclude_depts:
                continue

            # 人员指定/排除
            name = emp.get("user_name", "")
            if self.cfg.include_only:
                if eid not in self.cfg.include_only and name not in self.cfg.include_only:
                    continue
            if self.cfg.exclude_users:
                if eid in self.cfg.exclude_users or name in self.cfg.exclude_users:
                    continue

            # 人员类型过滤
            if self.cfg.user_types and emp.get("user_type_name") not in self.cfg.user_types:
                continue

            # 负责人过滤
            if self.cfg.leaders_only and emp.get("is_leader") != "1":
                continue

            result[eid] = emp
        return result

    def filter_worklogs(self, worklogs: List[Dict], employee_ids: set) -> List[Dict]:
        """过滤工时记录：只保留指定人员的 + start_date在考核周期内的"""
        result = []
        for wl in worklogs:
            if wl.get("author_id") not in employee_ids:
                continue
            start = wl.get("start_date", "")
            if not start:
                continue
            try:
                d = date.fromisoformat(start)
                if self.period.start_date <= d <= self.period.end_date:
                    result.append(wl)
            except Exception:
                continue
        return result


# ==================== 工时分析器 ====================

class HoursAnalyzer:
    """工时分析核心引擎 - 配置驱动

    Args:
        employees: 员工数据字典（已做权限过滤）
        worklogs: 工时记录列表（已做权限过滤）
        config: 分析配置
    """

    def __init__(self, employees: Dict[str, Dict], worklogs: List[Dict], config: AnalysisConfig):
        self.employees = employees
        self.worklogs = worklogs
        self.config = config
        self.filter = FilterEngine(config)
        self.standard_hours = config.period.standard_hours

    def analyze(self) -> Dict[str, Any]:
        # 1. 过滤数据（在权限过滤基础上再做业务过滤）
        filtered_employees = self.filter.filter_employees(self.employees)
        emp_ids = set(filtered_employees.keys())
        filtered_worklogs = self.filter.filter_worklogs(self.worklogs, emp_ids)

        # 2. 按员工聚合工时
        emp_hours = defaultdict(lambda: {
            "hours": 0.0, "records": 0, "days": set(),
            "by_project": defaultdict(float),
            "by_month": defaultdict(float),
        })
        for wl in filtered_worklogs:
            eid = wl["author_id"]
            h = float(wl["timeworked_hours"])
            emp_hours[eid]["hours"] += h
            emp_hours[eid]["records"] += 1
            emp_hours[eid]["days"].add(wl["start_date"])
            emp_hours[eid]["by_project"][wl["project_name"]] += h
            m = int(wl["start_date"].split("-")[1])
            emp_hours[eid]["by_month"][m] += h

        # 3. 按部门聚合
        dept_data = defaultdict(lambda: {"total": 0.0, "count": 0, "employees": []})
        for eid, data in emp_hours.items():
            if eid not in filtered_employees:
                continue
            emp = filtered_employees[eid]
            dept = emp["dept_lv2"]
            dept_data[dept]["total"] += data["hours"]
            dept_data[dept]["count"] += 1
            dept_data[dept]["employees"].append({
                "user_id": eid,
                "user_name": emp["user_name"],
                "user_type_name": emp["user_type_name"],
                "is_leader": emp["is_leader"],
                "big_level": emp["big_level"],
                "total_hours": data["hours"],
                "records": data["records"],
                "work_days": len(data["days"]),
                "avg_daily_hours": round(data["hours"] / max(len(data["days"]), 1), 2),
                "utilization_rate": round(data["hours"] / self.standard_hours * 100, 1),
                "by_project": dict(data["by_project"]),
                "by_month": dict(data["by_month"]),
            })

        # 4. 项目聚合
        proj_total = defaultdict(float)
        proj_dept = defaultdict(lambda: defaultdict(float))
        for wl in filtered_worklogs:
            eid = wl["author_id"]
            if eid not in filtered_employees:
                continue
            h = float(wl["timeworked_hours"])
            pname = wl["project_name"]
            proj_total[pname] += h
            proj_dept[pname][filtered_employees[eid]["dept_lv2"]] += h

        result = {
            "summary": self._build_dept_summary(dept_data),
            "employee_detail": self._build_employee_detail(dept_data),
            "project_summary": self._build_project_summary(proj_total, proj_dept, dept_data),
            "meta": {
                "period": f"{self.config.period.start} ~ {self.config.period.end}",
                "standard_hours": self.standard_hours,
                "total_employees": len(filtered_employees),
                "total_worklogs": len(filtered_worklogs),
            }
        }
        return result

    def _build_dept_summary(self, dept_data):
        rows = []
        grand_total = 0
        grand_count = 0
        for dept in sorted(dept_data.keys()):
            dd = dept_data[dept]
            cnt = dd["count"]
            total = dd["total"]
            grand_total += total
            grand_count += cnt
            rows.append({
                "dept": dept,
                "count": cnt,
                "total_hours": round(total, 1),
                "avg_hours": round(total / cnt, 1),
                "avg_daily_hours": round(total / (cnt * max(self.standard_hours / 8, 1)), 2),
                "utilization_rate": round(total / (cnt * self.standard_hours) * 100, 1),
            })
        return {
            "departments": rows,
            "grand_total": round(grand_total, 1),
            "grand_count": grand_count,
            "grand_avg_utilization": round(grand_total / (grand_count * self.standard_hours) * 100, 1) if grand_count else 0,
        }

    def _build_employee_detail(self, dept_data):
        result = {}
        for dept, dd in dept_data.items():
            result[dept] = sorted(dd["employees"], key=lambda x: -x["total_hours"])
        return result

    def _build_project_summary(self, proj_total, proj_dept, dept_data):
        grand = sum(proj_total.values())
        rows = []
        for pname in sorted(proj_total.keys(), key=lambda p: -proj_total[p]):
            ptot = proj_total[pname]
            row = {
                "project": pname,
                "total_hours": round(ptot, 1),
                "percentage": round(ptot / grand * 100, 1) if grand > 0 else 0,
                "by_dept": {d: round(proj_dept[pname].get(d, 0), 1) for d in dept_data.keys()},
            }
            rows.append(row)
        return {
            "projects": rows,
            "grand_total": round(grand, 1),
        }
