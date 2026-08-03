from __future__ import annotations
from typing import get_type_hints
from backend.app.agent.tools.routing_heuristic import (
    RoutingHeuristicClassifier as RHC,
    ROUTING_BENCHMARK_CASES as CASES,
)


def test_zero_tolerance_perf_conf_001_not_worklogs():
    case001 = next(c for c in CASES if c["id"] == "PERF-CONF-001")
    actual = RHC.classify(case001["input"], case001.get("permission_role", "admin"))
    assert actual != "query_worklogs", "【0容忍违规】PERF-CONF-001 被分到 query_worklogs"
    assert actual == case001["expected_tool"], f"PERF-CONF-001 预期={case001['expected_tool']} 实际={actual}"


def test_zero_tolerance_perf_conf_002_not_worklogs():
    case002 = next(c for c in CASES if c["id"] == "PERF-CONF-002")
    actual = RHC.classify(case002["input"], case002.get("permission_role", "admin"))
    assert actual != "query_worklogs", "【0容忍违规】PERF-CONF-002 被分到 query_worklogs"
    assert actual == case002["expected_tool"], f"PERF-CONF-002 预期={case002['expected_tool']} 实际={actual}"


def test_priority_order_export_beats_perf():
    inp = "把后端开发部 2025Q1 绩效考核表导出 Excel 给我"
    actual = RHC.classify(inp, "admin")
    assert actual == "export_excel", f"export 优先级应高于绩效；实际={actual}"


def test_priority_order_perf_beats_worklogs():
    actual = RHC.classify("2025Q1 考核的工时分分布", "admin")
    assert actual == "query_performance_report", f"工时分（考核列）应命中绩效；实际={actual}"


def test_classify_detail_returns_hit_keywords():
    _, hits = RHC.classify_detail("查一下每人的工时分和任务分", "admin")
    assert "query_performance_report" in hits
    assert any("工时分" in kw for kw in hits["query_performance_report"])


def test_text_to_sql_blocked_for_non_admin():
    inp = "我是员工，写个 SQL 查各部门人数"
    actual = RHC.classify(inp, "employee")
    assert actual != "text_to_sql", "非 admin 不应命中 text_to_sql"


def test_benchmark_80_cases_shape_and_required_fields():
    required_fields = {"id","input","expected_tool","category","permission_role","expected_required_params"}
    allowed_tools = {"query_worklogs","query_employees","query_tasks","query_performance_report","export_excel","text_to_sql"}
    assert len(CASES) == 80, f"评测集应该 80 条，实际 {len(CASES)}"
    seen_ids = set()
    for c in CASES:
        miss = required_fields - c.keys()
        assert not miss, f"case id={c.get('id')} 缺字段: {miss}"
        assert c["expected_tool"] in allowed_tools, f"case id={c['id']} 非法 tool: {c['expected_tool']}"
        assert c["category"] in {"positive","confusion"}, f"case id={c['id']} category 非法: {c['category']}"
        assert c["id"] not in seen_ids, f"重复 id: {c['id']}"
        seen_ids.add(c["id"])
        if c["category"] == "confusion":
            assert "confusion_with" in c and c["confusion_with"] in allowed_tools, f"confusion case 缺 confusion_with: id={c['id']}"


def test_benchmark_balance_15_per_tool_plus_5_sql():
    from collections import Counter
    tools = [c["expected_tool"] for c in CASES]
    c = Counter(tools)
    assert c["query_worklogs"] == 15
    assert c["query_employees"] == 15
    assert c["query_tasks"] == 15
    assert c["query_performance_report"] == 15
    assert c["export_excel"] == 15
    assert c["text_to_sql"] == 5
