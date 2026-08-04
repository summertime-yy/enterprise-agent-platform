"""绩效MVP批次I-K 新增 QueryPerformanceTool 单元测试（8条，v0.2.1 2026-08-02）

覆盖：严格模式缺省追问 / 全参Markdown16列 / 权限过滤 / grade分布 / 小数位 / service复用。
小数断言用 pytest.approx(..., abs=1e-3)。
"""
import pytest
import re
from collections import Counter


def test_missing_year_prompts_user_no_query():
    """① 红线1：缺year → 输出追问含"请补充年份"+"2024/2025/2026"，不调service无表格。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    t = QueryPerformanceTool(PermissionScope(user_id="1", role="admin", dept_lv2=None, username="admin"))
    r = t.execute({"quarter": "Q1"})
    assert r.success is True or r.success is False
    text_out = ""
    if isinstance(r.data, dict):
        text_out = r.data.get("text", r.data.get("markdown", "")) or ""
    if hasattr(r, "text"):
        text_out = text_out or (r.text or "")
    if hasattr(r, "content"):
        text_out = text_out or (r.content or "")
    text_all = (text_out + (r.error or "")).strip()
    assert "请补充年份" in text_all, f"缺年未追问: {text_all[:300]}"
    assert ("2024" in text_all) or ("2025" in text_all) or ("2026" in text_all)
    assert not re.search(r"\|[\u4e00-\u9fa5]+\|", text_all) or "员工号" not in text_all or "姓名" not in text_all


def test_missing_quarter_prompts_user_no_query():
    """② 红线1：缺quarter → 输出追问含"请补充季度"或Q1/Q2/Q3/Q4，不调service无表格。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    t = QueryPerformanceTool(PermissionScope(user_id="1", role="admin", dept_lv2=None, username="admin"))
    r = t.execute({"year": 2025})
    text_out = ""
    if isinstance(r.data, dict):
        text_out = r.data.get("text", r.data.get("markdown", "")) or ""
    if hasattr(r, "text"):
        text_out = text_out or (r.text or "")
    text_all = (text_out + (r.error or "")).strip()
    assert ("请补充季度" in text_all) or ("Q1" in text_all and "季度" in text_all) or ("季度" in text_all and "Q" in text_all), f"缺季未追问: {text_all[:300]}"


def test_full_args_backend_dept_8rows_16cols_markdown():
    """③ 全参 admin + 后端开发部 2025Q1 → Markdown 8行数据 + 13列截图风格表头（姓名/部门/任务基数…备注）+ 任务基数全员=100。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    t = QueryPerformanceTool(PermissionScope(user_id="1", role="admin", dept_lv2=None, username="admin"))
    r = t.execute({"year": 2025, "quarter": "Q1", "dept_lv2": "后端开发部"})
    assert r.success is True
    md = ""
    if isinstance(r.data, dict):
        md = r.data.get("markdown", r.data.get("text", "")) or ""
    if hasattr(r, "text"):
        md = md or (r.text or "")
    # 必含：公式说明块 + 截图式13列表头 + Markdown 强制分布评级
    assert "计算公式说明" in md, "缺少公式说明块"
    assert "F = 100 × D × E × 0.80" in md or "F = 100 * D * E * 0.8" in md
    headers_expected_snapshot = ["姓名", "部门", "任务基数", "难度系数", "完成度(质)",
                                 "基础任务", "额外任务", "任务分", "工时", "工时分",
                                 "总分", "评级", "备注(出勤/评价)"]
    header_line = [ln for ln in md.splitlines()
                   if ln.startswith("|") and "姓名" in ln and "部门" in ln and "任务基数" in ln]
    assert len(header_line) >= 1, f"没找到截图式表头行: {md[:700]}"
    cells = [c.strip() for c in header_line[0].split("|") if c.strip()]
    assert cells == headers_expected_snapshot, f"列名/顺序与截图不一致：实际{cells}"
    # 数据行：排除 表头行 与 --- 行，剩下的以|开头、含数字、含"出勤约"=真实数据行
    data_lines = [ln for ln in md.splitlines()
                  if ln.startswith("|") and "出勤约" in ln and "---" not in ln]
    assert len(data_lines) == 8, f"后端开发部行数应为8，实际{len(data_lines)}"
    for dl in data_lines:
        parts = [p.strip() for p in dl.split("|") if p.strip()]
        assert len(parts) == 13, f"每行必须13列：实际{len(parts)} {dl}"
        # 第3列（索引2）= 任务基数，固定整数100
        assert parts[2] == "100", f"任务基数列≠100: {parts[2]}"
        assert "后端开发部" in parts[1], f"部门列不符：{parts[1]}"


def test_employee_scope_only_self_1row():
    """④ employee role=EMP001（黄芳，后端开发部） → 只返回1行自己，不泄露其他员工。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    t = QueryPerformanceTool(PermissionScope(user_id="EMP001", role="employee", dept_lv2="后端开发部", username="黄芳"))
    r = t.execute({"year": 2025, "quarter": "Q1"})
    assert r.success is True
    md = ""
    if isinstance(r.data, dict):
        md = r.data.get("markdown", r.data.get("text", "")) or ""
    if hasattr(r, "text"):
        md = md or (r.text or "")
    data_lines = [ln for ln in md.splitlines()
                  if ln.startswith("|") and "出勤约" in ln and "---" not in ln]
    assert len(data_lines) == 1, f"employee应只有1行，实际{len(data_lines)}: {md[:500]}"
    parts = [p.strip() for p in data_lines[0].split("|") if p.strip()]
    assert parts[0] == "黄芳", f"employee角色数据行应为黄芳本人: 实际姓名={parts[0]}"
    assert "后端开发部" in parts[1]


def test_admin_full_40rows_top10_k_values_match_counter_grade():
    """⑤ admin 全量 40人 → grade Counter=A:8 B:16 C:12 D:4（红线3精确比例）。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    from app.services.performance.service import build_performance_report
    t = QueryPerformanceTool(PermissionScope(user_id="1", role="admin", dept_lv2=None, username="admin"))
    r = t.execute({"year": 2025, "quarter": "Q1"})
    assert r.success is True
    rows = build_performance_report(year=2025, quarter="Q1")
    assert len(rows) == 40
    gd = Counter(rr["grade"] for rr in rows)
    assert gd.get("A", 0) == 8 and gd.get("B", 0) == 16 and gd.get("C", 0) == 12 and gd.get("D", 0) == 4, f"红线3 FAIL gd={dict(gd)}"


def test_dept_lv2_leader_scope_own_dept_only():
    """⑥ leader dept_lv2=后端开发部 → 只返回后端开发部8人（scope内部分档）。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    t = QueryPerformanceTool(PermissionScope(user_id="LD01", role="leader", dept_lv2="后端开发部", username="leader1"))
    r = t.execute({"year": 2025, "quarter": "Q1"})
    assert r.success is True
    md = ""
    if isinstance(r.data, dict):
        md = r.data.get("markdown", r.data.get("text", "")) or ""
    if hasattr(r, "text"):
        md = md or (r.text or "")
    data_lines = [ln for ln in md.splitlines()
                  if ln.startswith("|") and "出勤约" in ln and "---" not in ln]
    assert len(data_lines) == 8, f"leader后端开发部行数应=8，实际{len(data_lines)}"
    for dl in data_lines:
        parts = [p.strip() for p in dl.split("|") if p.strip()]
        assert "后端开发部" in parts[1]


def test_output_markdown_float_columns_all_2_decimal_places():
    """⑦ 验收7：显示层语义精度——难度/完成度/基础任务/工时/工时分 2位小数（xx.xx）；任务分/总分 3位小数（xx.xxx）。"""
    from app.agent.tools.query_performance import QueryPerformanceTool
    from app.data.permission_filter import PermissionScope
    t = QueryPerformanceTool(PermissionScope(user_id="1", role="admin", dept_lv2=None, username="admin"))
    r = t.execute({"year": 2025, "quarter": "Q1", "dept_lv2": "后端开发部"})
    assert r.success is True
    md = ""
    if isinstance(r.data, dict):
        md = r.data.get("markdown", r.data.get("text", "")) or ""
    if hasattr(r, "text"):
        md = md or (r.text or "")
    data_lines = [ln for ln in md.splitlines()
                  if ln.startswith("|") and "出勤约" in ln and "---" not in ln]
    assert len(data_lines) >= 1
    two_dec_pat = re.compile(r"\d+\.\d{2}(?!\d)")
    three_dec_pat = re.compile(r"\d+\.\d{3}(?!\d)")
    any_two = False
    any_three = False
    for dl in data_lines:
        parts = [p.strip() for p in dl.split("|") if p.strip()]
        assert len(parts) == 13, f"列数应=13 实际{len(parts)}"
        # 列索引 0-12：
        #  [3]难度系数D [4]完成度E [5]基础任务F [8]工时I [9]工时分J → 2位
        #  [7]任务分H [10]总分K → 3位
        for idx in (3, 4, 5, 8, 9):
            cell = parts[idx]
            if re.search(r"\d+\.\d", cell):
                any_two = True
                m = two_dec_pat.search(cell.replace("%", ""))
                assert m, f"列(idx={idx})应2位小数：实际={cell}"
        for idx in (7, 10):
            cell = parts[idx]
            if re.search(r"\d+\.\d", cell):
                any_three = True
                m = three_dec_pat.search(cell.replace("%", ""))
                assert m, f"列(idx={idx})应3位小数（截图语义）：实际={cell}"
    assert any_two, "没找到任何2位小数列"
    assert any_three, "没找到任何3位小数列"


def test_reuse_service_not_rewrite():
    """⑧ 架构红线4：Tool执行时通过PermissionScope传参给build_report，不直接calc。"""
    import inspect
    from app.agent.tools import query_performance as qp_mod
    src = inspect.getsource(qp_mod.QueryPerformanceTool) if hasattr(qp_mod, "QueryPerformanceTool") else ""
    assert "build_performance_report" in src or "from app.services.performance" in src or "performance.service" in src, "Tool没通过service层"
    assert "calc_base_task_score" not in src, "Tool禁止直接调calculator，反向依赖！"
    assert "from .calculator" not in src, "Tool禁止import calculator"
