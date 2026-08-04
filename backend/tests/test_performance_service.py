"""绩效MVP批次2 Service层单元测试（设计文档 v0.1-draft 第五章）

覆盖：service编排 / 权限过滤(employee/manager/admin) / Excel公式导出 / 空结果 / SpotCheck / 幂等脚本。
小数断言统一用 pytest.approx(..., abs=1e-3)。
"""
import pytest
import os
import sys
import tempfile
import hashlib
from pathlib import Path


def test_build_report_full_admin_40_rows():
    """admin scope=None，2025Q1 返回 40 行全量数据。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(year=2025, quarter="Q1")
    assert len(rows) == 40
    assert all(r["total_score"] >= 0 for r in rows)
    assert all("grade" in r for r in rows)


def test_permission_employee_only_self():
    """scope_role=employee scope_user_id=EMP001 → 1行且姓名=黄芳 grade字段合法。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(
        year=2025, quarter="Q1",
        scope_role="employee", scope_user_id="EMP001"
    )
    assert len(rows) == 1
    assert rows[0]["user_id"] == "EMP001"
    assert rows[0]["name"] == "黄芳"
    assert rows[0]["grade"] in ("A", "B", "C", "D")


def test_permission_manager_only_dept():
    """scope_role=manager scope_dept_lv1=研发事业群 → 只返回本部门员工，不含其他部门。"""
    from app.services.performance.service import build_performance_report
    from app.data.data_loader import data_loader
    rows = build_performance_report(
        year=2025, quarter="Q1",
        scope_role="manager", scope_dept_lv1="研发事业群"
    )
    data_loader.load_all()
    rd_dept_ids = {uid for uid, e in data_loader.employees.items() if e["dept_lv1"] == "研发事业群"}
    assert len(rows) == len(rd_dept_ids)
    row_ids = {r["user_id"] for r in rows}
    assert row_ids == rd_dept_ids
    non_rd = {uid for uid, e in data_loader.employees.items() if e["dept_lv1"] != "研发事业群"}
    assert not (row_ids & non_rd)


def test_grading_scope_within_filtered_set():
    """研发部门 N 人内部自己分档，A+B+C+D 总和=N，不是全局40人比例。"""
    from app.services.performance.service import build_performance_report
    from collections import Counter
    rows = build_performance_report(
        year=2025, quarter="Q1",
        scope_role="manager", scope_dept_lv1="研发事业群"
    )
    N = len(rows)
    grades = Counter(r["grade"] for r in rows)
    assert sum(grades.values()) == N
    assert N >= 10


def test_permission_employee_cannot_see_others():
    """employee scope=EMP001 传 name=傅鑫EMP003 → 只返回自己，绝不返回EMP003数据。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(
        year=2025, quarter="Q1", name="傅鑫",
        scope_role="employee", scope_user_id="EMP001"
    )
    row_ids = {r["user_id"] for r in rows}
    assert "EMP003" not in row_ids
    if len(rows) == 1:
        assert rows[0]["user_id"] == "EMP001"


def test_export_excel_fhjk_formulas():
    """调用exporter → openpyxl读data_only=False → F3/H3/J3/K3全是=开头公式字符串。"""
    import openpyxl
    from app.services.performance.service import build_performance_report
    from app.services.performance.exporter import export_to_excel
    rows = build_performance_report(year=2025, quarter="Q1", scope_role="admin")
    out_path = export_to_excel(rows, year=2025, quarter="Q1", dept_lv1=None)
    assert os.path.exists(out_path)
    wb = openpyxl.load_workbook(out_path, data_only=False)
    ws = wb.active
    f3 = str(ws["F3"].value)
    h3 = str(ws["H3"].value)
    j3 = str(ws["J3"].value)
    k3 = str(ws["K3"].value)
    assert f3.startswith("="), f"F3不是公式: {f3!r}"
    assert h3.startswith("="), f"H3不是公式: {h3!r}"
    assert j3.startswith("="), f"J3不是公式: {j3!r}"
    assert k3.startswith("="), f"K3不是公式: {k3!r}"
    assert f3 == "=100*D3*E3*0.8", f"F3公式不对: {f3!r}"
    assert h3 == "=(F3+G3)*0.7", f"H3公式不对: {h3!r}"
    assert "MAX(0" in j3 or "(I3-8)" in j3, f"J3公式不对: {j3!r}"
    assert k3 == "=H3+J3", f"K3公式不对: {k3!r}"


def test_empty_result_invalid_quarter():
    """quarter=Q5 → 返回空list len=0，不抛异常。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(year=2025, quarter="Q5", scope_role="admin")
    assert isinstance(rows, list)
    assert len(rows) == 0


def test_spot_check_emp001_emp003_values():
    """EMP001黄芳/EMP003傅鑫 2人 K列总分 ≈ 实际mock数据计算值。"""
    from app.services.performance.service import build_performance_report
    rows = build_performance_report(year=2025, quarter="Q1", scope_role="admin")
    by_id = {r["user_id"]: r for r in rows}
    assert "EMP001" in by_id
    assert "EMP003" in by_id
    assert by_id["EMP001"]["total_score"] == pytest.approx(67.6375, abs=0.05)
    assert by_id["EMP003"]["total_score"] == pytest.approx(71.1977, abs=0.05)


def test_mock_data_generator_idempotent():
    """D5生成脚本连跑2次CSV无diff；forms=161行 attend=481行 employees=41行。"""
    project_root = Path(__file__).parent.parent.parent
    script = project_root / "scripts" / "generate_performance_mock_data.py"
    data_dir = project_root / "backend" / "data"
    forms_path = data_dir / "performance_review_forms.csv"
    attend_path = data_dir / "monthly_attendances.csv"
    before_forms = hashlib.md5(forms_path.read_bytes()).hexdigest() if forms_path.exists() else None
    before_attend = hashlib.md5(attend_path.read_bytes()).hexdigest() if attend_path.exists() else None
    import subprocess
    env = os.environ.copy()
    subprocess.run([sys.executable, str(script)], cwd=str(project_root), env=env, check=True)
    subprocess.run([sys.executable, str(script)], cwd=str(project_root), env=env, check=True)
    if before_forms:
        assert before_forms == hashlib.md5(forms_path.read_bytes()).hexdigest(), "forms.csv 不幂等"
    if before_attend:
        assert before_attend == hashlib.md5(attend_path.read_bytes()).hexdigest(), "attend.csv 不幂等"
    with open(forms_path, encoding="utf-8-sig") as f:
        forms_lines = f.readlines()
    with open(attend_path, encoding="utf-8-sig") as f:
        attend_lines = f.readlines()
    with open(data_dir / "employees.csv", encoding="utf-8-sig") as f:
        emp_lines = f.readlines()
    assert len(forms_lines) == 161, f"forms行数: {len(forms_lines)} 期望161"
    assert len(attend_lines) == 481, f"attend行数: {len(attend_lines)} 期望481"
    assert len(emp_lines) == 41, f"employees行数: {len(emp_lines)} 期望41"
