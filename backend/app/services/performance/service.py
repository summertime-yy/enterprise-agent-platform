"""绩效报表Service层编排（v0.2 绩效MVP批次2）。

Pure函数，无HTTP/SSE依赖，显式scope参数做权限过滤，100%可单测。
编排：DataLoader读三表 → 批次1 calculator/aggregator算分 → grading按筛选集内部分档 → 组装List[PerfReportRow]。
"""
from typing import List, Optional, Dict, Any
from pathlib import Path
from collections import Counter

from .schema import PerfReportRow
from .calculator import (
    calc_task_base,
    calc_base_task_score,
    calc_task_score,
    calc_work_hours_score,
)
from .aggregator import aggregate_quarterly_avg_work_hours
from .grading import distribute_grade
from ...data.data_loader import data_loader
from ...data.permission_filter import PermissionScope, PermissionFilter


QUARTER_MONTHS = {
    "Q1": ["01", "02", "03"],
    "Q2": ["04", "05", "06"],
    "Q3": ["07", "08", "09"],
    "Q4": ["10", "11", "12"],
}


def _emp_type_to_int(emp_type_name: str) -> int:
    mapping = {"正式员工": 1, "外包": 2, "实习生": 2, "中心学生": 3, "实习": 2}
    return mapping.get(emp_type_name, 1)


def build_performance_report(
    year: int,
    quarter: str,
    dept_lv1: Optional[str] = None,
    dept_lv2: Optional[str] = None,
    user_id: Optional[str] = None,
    name: Optional[str] = None,
    scope_user_id: Optional[str] = None,
    scope_dept_lv1: Optional[str] = None,
    scope_role: str = "admin",
) -> List[PerfReportRow]:
    """编排：拉数据→算分→评级→返回行列表，100%无副作用。

    scope_* 三参数用于权限过滤：
      - scope_role="employee": scope_user_id必填，仅返回匹配user_id行
      - scope_role="manager": scope_dept_lv1必填，仅返回该dept_lv1员工
      - scope_role="admin" 或 None: scope_*全None=不过滤（全量）
    """
    if quarter not in QUARTER_MONTHS:
        return []

    data_loader.load_all()
    employees = data_loader.employees
    forms = data_loader.performance_forms
    attends = data_loader.monthly_attendances

    year_q_prefix = f"{year}-"
    target_months = [year_q_prefix + m for m in QUARTER_MONTHS[quarter]]

    candidate_ids = list(employees.keys())

    if user_id:
        candidate_ids = [uid for uid in candidate_ids if uid == user_id]
    if dept_lv2:
        candidate_ids = [uid for uid in candidate_ids if employees[uid].get("dept_lv2") == dept_lv2]
    if dept_lv1:
        candidate_ids = [uid for uid in candidate_ids if employees[uid].get("dept_lv1") == dept_lv1]
    if name:
        candidate_ids = [uid for uid in candidate_ids if employees[uid].get("user_name") == name]

    if scope_role == "employee" and scope_user_id:
        candidate_ids = [uid for uid in candidate_ids if uid == scope_user_id]
    elif scope_role == "manager" and scope_dept_lv1:
        candidate_ids = [uid for uid in candidate_ids if employees[uid].get("dept_lv1") == scope_dept_lv1]

    scored: List[Dict[str, Any]] = []
    for uid in candidate_ids:
        form_key = f"{uid}|{year}|{quarter}"
        form = forms.get(form_key)
        if not form:
            continue
        emp = employees[uid]
        user_attends = attends.get(uid, [])
        month_hours: List[Optional[float]] = []
        for ym in target_months:
            found = [a for a in user_attends if a["ym"] == ym]
            if found:
                try:
                    month_hours.append(float(found[0]["work_hours_avg_day"]))
                except (ValueError, KeyError, TypeError):
                    month_hours.append(None)
            else:
                month_hours.append(None)
        i_val = aggregate_quarterly_avg_work_hours(month_hours)
        try:
            tcr = float(form["task_completion_rate"])
            diff = float(form["difficulty_coef"])
            qeff = float(form["quality_efficiency_coef"])
            extra = float(form["extra_task_score"])
        except (ValueError, KeyError, TypeError):
            continue
        c_val = calc_task_base(tcr)
        # v0.2.1 任务基数固定100，由用户确认生效 2026-08-02，对应 current_task M3-09I~K
        f_val = calc_base_task_score(100, diff, qeff)
        h_val = calc_task_score(f_val, extra)
        j_val = calc_work_hours_score(i_val)
        k_val = h_val + j_val
        eval_parts = [
            form.get("evaluation_exceed") or "",
            form.get("evaluation_cross_project") or "",
            form.get("evaluation_fill_in") or "",
            form.get("evaluation_tough_battle") or "",
        ]
        eval_text = " ".join([p for p in eval_parts if p]).strip()
        scored.append({
            "user_id": uid,
            "name": emp.get("user_name", ""),
            "task_base": c_val,
            "difficulty_coef": diff,
            "quality_efficiency_coef": qeff,
            "base_task_score": f_val,
            "extra_task_score": extra,
            "task_score": h_val,
            "quarterly_avg_work_hours": i_val,
            "work_hours_score": j_val,
            "total_score": k_val,
            "evaluation": eval_text,
            "emp_type": _emp_type_to_int(emp.get("user_type_name", "正式员工")),
            "hire_date": emp.get("hire_date", "2020-01-01"),
        })

    grade_map = distribute_grade(scored)
    rows: List[PerfReportRow] = []
    for idx, s in enumerate(scored, start=1):
        uid = s["user_id"]
        rows.append({
            "seq": idx,
            "user_id": uid,
            "name": s["name"],
            "task_base": s["task_base"],
            "difficulty_coef": s["difficulty_coef"],
            "quality_efficiency_coef": s["quality_efficiency_coef"],
            "base_task_score": s["base_task_score"],
            "extra_task_score": s["extra_task_score"],
            "task_score": s["task_score"],
            "quarterly_avg_work_hours": s["quarterly_avg_work_hours"],
            "work_hours_score": s["work_hours_score"],
            "total_score": s["total_score"],
            "grade": grade_map.get(uid, "B"),
            "evaluation": s["evaluation"],
        })
    return rows


def _scope_kwargs(scope: PermissionScope, dept_lv2: Optional[str] = None):
    if scope.role == "employee":
        return {"scope_role": "employee", "scope_user_id": scope.user_id}
    if scope.role == "leader" and scope.dept_lv2 and not dept_lv2:
        return {"dept_lv2": scope.dept_lv2}
    return {}


def enrich_with_depts(rows):
    data_loader.load_all()
    for r in rows:
        emp = data_loader.employees.get(r["user_id"], {})
        r["dept_lv1"] = emp.get("dept_lv1")
        r["dept_lv2"] = emp.get("dept_lv2")
    return rows
