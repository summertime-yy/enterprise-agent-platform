"""绩效MVP批次2 Tool层Golden Sample回归测试（3例，对应D6 JSON 3权限场景）

覆盖：admin全量 / manager研发事业群部门 / employee EMP001自己。
必须3/3全绿。
"""
import pytest
import os
import json
from pathlib import Path


def _load_gs():
    data_dir = Path(__file__).parent / "data"
    with open(data_dir / "gs_performance_2025q1.json", encoding="utf-8") as f:
        return json.load(f)


def test_gs_admin_full_2025q1():
    """GS1: admin 2025Q1全量 → row_count=40，EMP001/EMP003 K列≈实际mock数据值。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(year=2025, quarter="Q1", scope_role="admin")
    assert len(rows) == 40
    by_id = {r["user_id"]: r for r in rows}
    assert "EMP001" in by_id
    assert "EMP003" in by_id
    assert by_id["EMP001"]["name"] == "黄芳"
    assert by_id["EMP003"]["name"] == "傅鑫"
    assert by_id["EMP001"]["total_score"] == pytest.approx(67.6375, abs=0.1)
    assert by_id["EMP003"]["total_score"] == pytest.approx(71.1977, abs=0.1)
    grade_dist = {}
    for r in rows:
        g = r["grade"]
        grade_dist[g] = grade_dist.get(g, 0) + 1
    assert sum(grade_dist.values()) == 40
    N = len(rows)
    a_pct = grade_dist.get("A", 0) / N
    b_pct = grade_dist.get("B", 0) / N
    assert 0.15 <= a_pct <= 0.25, f"A档比例偏离20%: {a_pct}"
    assert 0.35 <= b_pct <= 0.45, f"B档比例偏离40%: {b_pct}"


def test_gs_manager_rd_dept():
    """GS2: manager 研发事业群 → rows=部门人数，非本部门user_id不出现在结果。"""
    from app.services.performance.service import build_performance_report
    from app.data.data_loader import data_loader
    rows = build_performance_report(
        year=2025, quarter="Q1",
        scope_role="manager", scope_dept_lv1="研发事业群"
    )
    data_loader.load_all()
    rd_ids = {uid for uid, e in data_loader.employees.items() if e["dept_lv1"] == "研发事业群"}
    other_ids = {uid for uid, e in data_loader.employees.items() if e["dept_lv1"] != "研发事业群"}
    row_ids = {r["user_id"] for r in rows}
    assert len(rows) == len(rd_ids)
    assert not (row_ids & other_ids), "泄露了非研发部门员工"
    grades = {r["user_id"]: r["grade"] for r in rows}
    assert len(grades) == len(rd_ids)
    from collections import Counter
    grade_counts = Counter(grades.values())
    assert sum(grade_counts.values()) == len(rd_ids)


def test_gs_employee_emp001_self():
    """GS3: employee EMP001 黄芳 → 仅1行自己，姓名正确，grade合法。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(
        year=2025, quarter="Q1",
        scope_role="employee", scope_user_id="EMP001"
    )
    assert len(rows) == 1
    r = rows[0]
    assert r["user_id"] == "EMP001"
    assert r["name"] == "黄芳"
    assert r["grade"] in ("A", "B", "C", "D")
    assert r["total_score"] > 0
    assert r["task_base"] > 0
    assert isinstance(r["seq"], int) and r["seq"] == 1

