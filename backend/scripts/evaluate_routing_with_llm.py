#!/usr/bin/env python3
"""Layer 2 LLM 离线路由评测脚本。可选，按需运行；默认 --sample 20 防烧 token。

dry-run: 不调 LLM，用 RoutingHeuristicClassifier 代替 actual_tool，验证流水线+产物格式。
示例：
  1) 空跑流水线：
     python backend/scripts/evaluate_routing_with_llm.py --dry-run --sample 80
  2) 真实 LLM 跑指定 2 条：
     python backend/scripts/evaluate_routing_with_llm.py --only-ids PERF-CONF-001,PERF-CONF-002
  3) 真实 LLM 全量：
     python backend/scripts/evaluate_routing_with_llm.py --sample 80 --user admin

反模式记录（Gate Fix #1）：
  - Step 1 空脚本：只解析参数 print EMPTY-SCRIPT + sys.exit(0)，不产生 3 产物（RED 证明用）。
  - Step 2 跑 --dry-run sample=2 无 3 产物：空脚本阶段 summary txt / confusion csv / failed csv 三个文件均缺失，
    用来验证"若不实现 Step3 则流水线验收失败"；真实实现后不应再出现此现象。
"""
from __future__ import annotations
import argparse
import asyncio
import csv
import json
import os
import sys
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.agent.tools.routing_heuristic import (  # noqa: E402
    RoutingHeuristicClassifier as RHC,
    ROUTING_BENCHMARK_CASES as CASES,
)
from backend.app.agent.tool_registry import ToolRegistry  # noqa: E402
from backend.app.agent.react_executor import SafeReActExecutor  # noqa: E402
from backend.app.data.permission_filter import PermissionScope  # noqa: E402
from backend.app.agent.tools.query_worklogs import QueryWorklogsTool  # noqa: E402
from backend.app.agent.tools.query_employees import QueryEmployeesTool  # noqa: E402
from backend.app.agent.tools.query_tasks import QueryTasksTool  # noqa: E402
from backend.app.agent.tools.query_performance import QueryPerformanceTool  # noqa: E402
from backend.app.agent.tools.export_excel import ExportExcelTool  # noqa: E402
from backend.app.agent.tools.text_to_sql import TextToSQLTool  # noqa: E402
from backend.app.agent.llm_provider import get_llm_provider  # noqa: E402


ALLOWED_TOOLS = [
    "query_worklogs", "query_employees", "query_tasks",
    "query_performance_report", "export_excel", "text_to_sql",
]


def _parse_args() -> argparse.Namespace:
    """解析 CLI 参数（sample/only-ids/output-dir/user/dry-run）。"""
    p = argparse.ArgumentParser(description="Layer2 LLM 路由评测")
    p.add_argument("--sample", type=int, default=20)
    p.add_argument("--only-ids", type=str, default="", help="逗号分隔")
    p.add_argument("--output-dir", type=str, default="agent_workspace/")
    p.add_argument("--user", choices=["admin", "leader", "employee"], default="admin")
    p.add_argument("--dry-run", action="store_true", help="用 RHC 代替 LLM，不花 token")
    return p.parse_args()


def _select_cases(args) -> List[Dict[str, Any]]:
    """按 only-ids 或 sample 选 CASES 子集，覆写 permission_role，返回副本不污染全局。"""
    if args.only_ids:
        ids = {s.strip() for s in args.only_ids.split(",") if s.strip()}
        sub = [c for c in CASES if c["id"] in ids]
    else:
        sub = CASES[: args.sample]
    return [dict(c, permission_role=args.user) for c in sub]


def _build_executor(role: str, *, dry_run: bool):
    """构建 PermissionScope + ToolRegistry + SafeReActExecutor；dry_run 用 _DryRunLLM 不调 LLM。"""
    scope = PermissionScope(
        user_id="EMP000",
        role=role,
        dept_lv2=None if role == "admin" else "后端开发部",
        username="评测用户",
    )
    reg = ToolRegistry()
    reg.register(QueryWorklogsTool(scope))
    reg.register(QueryEmployeesTool(scope))
    reg.register(QueryTasksTool(scope))
    reg.register(QueryPerformanceTool(scope))
    reg.register(ExportExcelTool(scope))
    reg.register(TextToSQLTool(scope))
    if dry_run:
        from types import SimpleNamespace

        class _DryRunLLM:
            async def chat(self, messages, tools=None):
                return SimpleNamespace(content="我是dry run空回复", tool_calls=[])
        llm = _DryRunLLM()
    else:
        llm = get_llm_provider()
    return SafeReActExecutor(
        llm_provider=llm,
        tool_registry=reg,
        permission_scope=scope,
        max_iterations=2,
    ), scope


async def _run_one_case(case: Dict[str, Any], *, dry_run: bool, global_role: str) -> Dict[str, Any]:
    """跑单条 case：dry_run 用 RHC 伪路由；真调消费 events 取首条 tool_call；立即中止；返回打分 dict。"""
    if dry_run:
        actual_tool = RHC.classify(case["input"], case.get("permission_role", "admin"))
        actual_params: Dict[str, Any] = {}
        if actual_tool == "query_performance_report":
            actual_params = {"year": 2025, "quarter": "Q1"}
        elif actual_tool in ("query_worklogs", "export_excel"):
            actual_params = {"period_start": "2025-01-01", "period_end": "2025-03-31"}
        elif actual_tool == "query_tasks":
            actual_params = {"assignee": "张三"}
        elif actual_tool == "query_employees":
            actual_params = {"department": "后端开发部"}
        elif actual_tool == "text_to_sql":
            actual_params = {"question": case["input"]}
        thought_snippet = f"[dry-run] RHC.classify => {actual_tool}"
    else:
        executor, scope = _build_executor(global_role, dry_run=dry_run)
        actual_tool = None
        actual_params = {}
        thought_parts: List[str] = []
        n = 0
        async for ev in executor.run(case["input"]):
            n += 1
            t = ev.get("type")
            if t == "tool_call":
                actual_tool = ev.get("tool")
                actual_params = ev.get("params") or {}
                break
            if t in ("thought", "thought_final") and ev.get("content"):
                if len(thought_parts) < 3:
                    thought_parts.append(str(ev.get("content"))[:80])
            if n >= 20:
                break
        thought_snippet = " / ".join(thought_parts).replace("\n", " ")[:200]
    return {
        "id": case["id"],
        "input": case["input"],
        "expected_tool": case["expected_tool"],
        "actual_tool": actual_tool,
        "expected_required_params": case["expected_required_params"],
        "actual_params": actual_params,
        "role": case.get("permission_role", "admin"),
        "dry_run_flag": dry_run,
        "thought_snippet": thought_snippet,
    }


def _score(r: Dict[str, Any]) -> Tuple[bool, bool]:
    match_tool = r["expected_tool"] == r["actual_tool"]
    req = r["expected_required_params"] or []
    if not req:
        match_required_params = True
    else:
        params_keys = set(r["actual_params"].keys()) if isinstance(r["actual_params"], dict) else set()
        match_required_params = all(k in params_keys for k in req)
    return match_tool, match_required_params


def _calc_per_tool_metrics(results: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    tp = Counter()
    fp = Counter()
    fn = Counter()
    for r in results:
        exp = r["expected_tool"]
        act = r["actual_tool"]
        if exp == act:
            tp[exp] += 1
        else:
            fn[exp] += 1
            if act in ALLOWED_TOOLS:
                fp[act] += 1
    out: Dict[str, Dict[str, Any]] = {}
    for t in ALLOWED_TOOLS:
        tpv = tp.get(t, 0)
        fpv = fp.get(t, 0)
        fnv = fn.get(t, 0)
        prec = tpv / (tpv + fpv) if (tpv + fpv) > 0 else 0.0
        rec = tpv / (tpv + fnv) if (tpv + fnv) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        out[t] = {"precision": prec, "recall": rec, "f1": f1, "TP": tpv, "FP": fpv, "FN": fnv}
    return out


def _compute_metrics(results: List[Dict[str, Any]], cases: List[Dict[str, Any]]) -> Dict[str, Any]:
    """算 per-tool P/R/F1 + overall accuracy + PERF-CONF fail 计数。"""
    total = len(results)
    correct_tool = sum(1 for r in results if r["match_tool"])
    correct_params = sum(1 for r in results if r["match_required_params"])
    tool_fail_count = total - correct_tool
    perf_conf_fail_count = sum(
        1 for r in results
        if r["id"].startswith("PERF-CONF-") and not r["match_tool"]
    )
    correct_tool_rate = (correct_tool / total) if total else 0.0
    correct_params_rate = (correct_params / total) if total else 0.0
    per_tool = _calc_per_tool_metrics(results)
    matrix: Dict[str, Counter] = defaultdict(Counter)
    for r in results:
        act = r["actual_tool"] if r["actual_tool"] in ALLOWED_TOOLS else "NONE"
        matrix[r["expected_tool"]][act] += 1
    return {
        "total": total,
        "correct_tool": correct_tool,
        "correct_params": correct_params,
        "tool_fail_count": tool_fail_count,
        "perf_conf_fail_count": perf_conf_fail_count,
        "correct_tool_rate": correct_tool_rate,
        "correct_params_rate": correct_params_rate,
        "per_tool": per_tool,
        "matrix": matrix,
    }


def _write_outputs(args, ts: str, results: List[Dict[str, Any]], metrics: Dict[str, Any]) -> Tuple[Path, Path, Path]:
    """写 summary txt / confusion csv / failed csv 三个产物到 args.output_dir。"""
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / f"routing_summary_layer2_{ts}.txt"
    matrix_path = out_dir / f"routing_confusion_matrix_layer2_{ts}.csv"
    failed_path = out_dir / f"routing_failed_cases_layer2_{ts}.csv"

    only_ids_str = args.only_ids if args.only_ids else "(all-sampled)"
    per_tool = metrics["per_tool"]
    perf_conf_fail_count = metrics["perf_conf_fail_count"]
    tool_fail_count = metrics["tool_fail_count"]
    lines = [
        f"sample={args.sample}  only_ids={only_ids_str}  user={args.user}  dry_run={args.dry_run}",
        f"total={metrics['total']}",
        f"correct_tool_rate={metrics['correct_tool']}/{metrics['total']} = {metrics['correct_tool_rate']:.4f}",
        f"correct_params_rate={metrics['correct_params']}/{metrics['total']} = {metrics['correct_params_rate']:.4f}",
        "",
        "Per-tool metrics:",
    ]
    for t in ALLOWED_TOOLS:
        m = per_tool[t]
        lines.append(
            f"{t}  precision={m['precision']:.2f}  recall={m['recall']:.2f}  "
            f"f1={m['f1']:.2f}  TP={m['TP']} FP={m['FP']} FN={m['FN']}"
        )
    lines.append("")
    lines.append(f"PERF-CONF fail count = {perf_conf_fail_count}")
    lines.append("")
    if perf_conf_fail_count > 0:
        lines.append("exit(2) because PERF-CONF fail count > 0")
        exit_code = 2
    elif tool_fail_count > 0:
        lines.append(f"exit(1) because tool_fail_count = {tool_fail_count} > 0")
        exit_code = 1
    else:
        lines.append("exit(0) all tool matches correct")
        exit_code = 0
    summary_path.write_text("\n".join(lines), encoding="utf-8")

    cols = ["expected_tool"] + ALLOWED_TOOLS + ["NONE"]
    matrix = metrics["matrix"]
    with matrix_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for t in ALLOWED_TOOLS:
            row = [t]
            c = matrix.get(t, Counter())
            for col in cols[1:]:
                row.append(str(c.get(col, 0)))
            w.writerow(row)

    failed = [r for r in results if not r["match_tool"]]
    with failed_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "case_id", "input", "expected_tool", "actual_tool",
            "expected_required_params", "actual_params", "role", "thought_snippet",
        ])
        for r in failed:
            w.writerow([
                r["id"],
                r["input"],
                r["expected_tool"],
                r["actual_tool"],
                json.dumps(r["expected_required_params"] or [], ensure_ascii=False),
                json.dumps(r["actual_params"] or {}, ensure_ascii=False),
                r["role"],
                r["thought_snippet"],
            ])
    return summary_path, matrix_path, failed_path


async def _run_all_cases(cases: List[Dict[str, Any]], *, dry_run: bool, global_role: str) -> List[Any]:
    tasks = [_run_one_case(c, dry_run=dry_run, global_role=global_role) for c in cases]
    return await asyncio.gather(*tasks, return_exceptions=True)


def main() -> int:
    """主流程：parse → _select_cases → 并发 asyncio gather 跑 case → metrics → write → sys.exit。"""
    args = _parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = _select_cases(args)
    print(f"[Layer2] 评测 case 数: {len(cases)}  dry_run={args.dry_run}  user={args.user}")

    raw_results = asyncio.run(_run_all_cases(cases, dry_run=args.dry_run, global_role=args.user))
    results: List[Dict[str, Any]] = []
    for i, (c, r) in enumerate(zip(cases, raw_results), 1):
        if isinstance(r, BaseException):
            exc_tb = traceback.format_exception_only(type(r), r)
            thought_snippet = "".join(exc_tb).replace("\n", " ")[:200]
            case_id = c.get("id", "EXCEPTION") if c is not None else "EXCEPTION"
            r = {
                "id": case_id,
                "input": c.get("input", "") if c is not None else "",
                "expected_tool": c.get("expected_tool") if c is not None else "",
                "actual_tool": "EXCEPTION",
                "expected_required_params": c.get("expected_required_params", []) if c is not None else [],
                "actual_params": {},
                "role": c.get("permission_role", "admin") if c is not None else "admin",
                "dry_run_flag": args.dry_run,
                "thought_snippet": thought_snippet,
            }
        mt, mp = _score(r)
        r["match_tool"] = mt
        r["match_required_params"] = mp
        results.append(r)
        mark = "OK" if mt else ("EXCEPTION" if r["actual_tool"] == "EXCEPTION" else "FAIL-tool")
        print(f"  [{i}/{len(cases)}] id={c['id']} {mark} exp={r['expected_tool']} act={r['actual_tool']}")

    metrics = _compute_metrics(results, cases)
    ts = time.strftime("%Y%m%d_%H%M%S")
    summary_path, matrix_path, failed_path = _write_outputs(args, ts, results, metrics)

    perf_conf_fail_count = metrics["perf_conf_fail_count"]
    tool_fail_count = metrics["tool_fail_count"]
    if perf_conf_fail_count > 0:
        exit_code = 2
    elif tool_fail_count > 0:
        exit_code = 1
    else:
        exit_code = 0

    print("\n==== Layer2 Summary ====")
    print(summary_path.read_text(encoding="utf-8"))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
