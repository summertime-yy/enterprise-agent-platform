"""Layer 1: RoutingHeuristicClassifier × 80 条 ROUTING_BENCHMARK_CASES 自动基准。
0 成本、无 token 消耗，每次 pytest 必跑。若 fail，不许合入。
"""
from __future__ import annotations
import csv
import time
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from app.agent.tools.routing_heuristic import (
    RoutingHeuristicClassifier as RHC,
    ROUTING_BENCHMARK_CASES as CASES,
)


ALLOWED_TOOLS = [
    "query_worklogs","query_employees","query_tasks",
    "query_performance_report","export_excel","text_to_sql",
]
CSV_COLS = ["expected_tool"] + ALLOWED_TOOLS + ["NONE"]
OUTPUT_CSV = Path(__file__).resolve().parents[2] / "agent_workspace" / "routing_confusion_matrix_layer1.csv"


def test_benchmark_positive_cases():
    """Positive 意图分类 accuracy=1.0 断言（共 ~50 条）。"""
    pos_cases = [c for c in CASES if c["category"] == "positive"]
    failed = []
    for c in pos_cases:
        actual = RHC.classify(c["input"], c.get("permission_role", "admin"))
        if actual != c["expected_tool"]:
            _, hits = RHC.classify_detail(c["input"], c.get("permission_role", "admin"))
            failed.append((c["id"], c["input"], c["expected_tool"], actual, hits))
    assert not failed, (
        f"positive 失败 {len(failed)} 条（共{len(pos_cases)}）:\n"
        + "\n".join(f"- id={i[0]} inp={i[1]!r} exp={i[2]} act={i[3]} hits={i[4]}" for i in failed)
    )


def test_benchmark_confusion_pairs():
    """易混淆 intent 对 accuracy=1.0 断言 + PERF-CONF 0容忍。"""
    conf_cases = [c for c in CASES if c["category"] == "confusion"]
    failed = []
    for c in conf_cases:
        actual = RHC.classify(c["input"], c.get("permission_role", "admin"))
        perf_conf = c["id"].startswith("PERF-CONF-") or (
            c["expected_tool"] == "query_performance_report"
            and c.get("confusion_with") == "query_worklogs"
        )
        # 0容忍：PERF-CONF 绝不能被分到 query_worklogs
        if perf_conf and actual == "query_worklogs":
            pytest.fail(
                "【0容忍违规】绩效考核意图被规则分类器分到了 query_worklogs，"
                "必须立即修复 RoutingHeuristicClassifier 优先级或关键词。\n"
                f"case id={c['id']} input={c['input']!r}"
            )
        if actual != c["expected_tool"]:
            _, hits = RHC.classify_detail(c["input"], c.get("permission_role", "admin"))
            failed.append((c["id"], c["input"], c["expected_tool"], c.get("confusion_with"), actual, hits))
    assert not failed, (
        f"confusion 失败 {len(failed)} 条（共{len(conf_cases)}）:\n"
        + "\n".join(
            f"- id={i[0]} inp={i[1]!r} exp={i[2]} confusion_with={i[3]} act={i[4]} hits={i[5]}"
            for i in failed
        )
    )


def test_benchmark_confusion_matrix_and_accuracy():
    """全局 confusion matrix CSV 导出 + accuracy >= 0.95 断言。"""
    # 混淆矩阵：rows=expected, cols=actual (+NONE)
    matrix: "dict[str, Counter[str]]" = defaultdict(Counter)
    total = 0
    correct = 0
    top_errors = []
    for c in CASES:
        total += 1
        expected = c["expected_tool"]
        actual = RHC.classify(c["input"], c.get("permission_role", "admin"))
        actual_key = actual if actual is not None else "NONE"
        matrix[expected][actual_key] += 1
        if expected == actual:
            correct += 1
        else:
            top_errors.append((c["id"], c["input"], expected, actual))

    # 写 CSV：注释首行=header说明，header列名在第二行
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        today = time.strftime("%Y-%m-%d")
        writer.writerow([
            f"# 生成于 Layer 1 benchmark | 生成日期 {today} | accuracy={correct/total:.4f} (correct={correct}/{total})",
        ])
        writer.writerow(CSV_COLS)
        for tool in ALLOWED_TOOLS:
            row = [tool]
            for col in CSV_COLS[1:]:
                row.append(str(matrix.get(tool, Counter()).get(col, 0)))
            writer.writerow(row)

    # 打印 Top-5 错分
    if top_errors:
        print("\n=== Layer 1 Top-5 错分 case ===")
        for i in top_errors[:5]:
            print(f"  id={i[0]}  input={i[1]!r}  expected={i[2]}  actual={i[3]}")
        print(f"=== 混淆矩阵 CSV: {OUTPUT_CSV.resolve()} ===\n")

    acc = correct / total
    assert acc >= 0.95, (
        f"Layer 1 全局 accuracy={acc:.4f} < 0.95，不达标。"
        f" correct={correct} total={total}。查看 {OUTPUT_CSV}。"
    )
