from typing import Dict, Any, List, Optional
from .base import BaseTool, ToolResult
from ...data.permission_filter import PermissionScope, PermissionFilter
from ...services.performance.service import build_performance_report, enrich_with_depts
from ...data.data_loader import data_loader
from collections import Counter

GRADE_LABELS = {
    "A": "卓越（Top20%）",
    "B": "优秀（20~60%）",
    "C": "合格（60~90%）",
    "D": "需改进（Bottom10%）",
}

GRADE_COLOR_MD = {
    "A": "**A**",
    "B": "B",
    "C": "C",
    "D": "_D_",
}


def _fmt2(x: Any) -> str:
    if x is None:
        return "-"
    if isinstance(x, (int, float)):
        return f"{float(x):.2f}"
    return str(x)


def _fmt3(x: Any) -> str:
    if x is None:
        return "-"
    if isinstance(x, (int, float)):
        v = float(x)
        if abs(v - round(v)) < 1e-9:
            return f"{v:.2f}"
        return f"{v:.3f}"
    return str(x)


def _fmt_int(x: Any) -> str:
    if x is None:
        return "-"
    if isinstance(x, (int, float)):
        v = float(x)
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return f"{v:.1f}"
    return str(x)


def _pct(p: float) -> str:
    if p is None:
        return "-"
    return f"{float(p):.2f}%"


def _build_percentiles(rows: List[Dict]) -> Dict[str, float]:
    n = len(rows)
    sorted_rows = sorted(rows, key=lambda r: r["total_score"])
    pct_map: Dict[str, float] = {}
    for rank, r in enumerate(sorted_rows, start=1):
        pct_map[r["user_id"]] = (rank / n) * 100.0
    return pct_map


class QueryPerformanceTool(BaseTool):
    """绩效考核查询工具

    当用户询问某季度绩效考核、绩效汇总、绩效评级、部门绩效对比、绩效排名时使用。
    不用于工时查询或任务分配查询。
    """

    def __init__(self, permission_scope: PermissionScope):
        self.permission_scope = permission_scope
        self.pf = PermissionFilter(permission_scope)

    @property
    def name(self) -> str:
        return "query_performance_report"

    @property
    def description(self) -> str:
        return (
            "用于查询绩效考核汇总报告。当用户询问某季度的绩效考核情况、"
            "绩效汇总表、绩效评级分布、部门绩效对比、个人绩效成绩时使用。"
            "输入参数必须包含 year（年份，int，2024/2025/2026）和"
            " quarter（季度，str，Q1/Q2/Q3/Q4）两个必填项。"
            "可选按 dept_lv2（二级部门名，如'后端开发部'）、dept_lv1（一级部门）、"
            "user_id（员工号）、name（姓名）筛选。"
            "缺少年份或季度时不要猜值，直接追问用户补全。"
            "不用于工时投入查询（用 query_worklogs）。"
            "不跨季度跨年汇总。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "year": {
                    "type": "integer",
                    "enum": [2024, 2025, 2026],
                    "description": "考核年份（必填，2024/2025/2026 三选一）"
                },
                "quarter": {
                    "type": "string",
                    "enum": ["Q1", "Q2", "Q3", "Q4"],
                    "description": "考核季度（必填，Q1/Q2/Q3/Q4 四选一）"
                },
                "dept_lv2": {
                    "type": "string",
                    "description": "二级部门筛选，如'后端开发部'、'前端开发部'（可选）"
                },
                "dept_lv1": {
                    "type": "string",
                    "description": "一级部门筛选，如'研发事业群'（可选）"
                },
                "user_id": {
                    "type": "string",
                    "description": "员工号精确筛选，如'EMP001'（可选）"
                },
                "name": {
                    "type": "string",
                    "description": "姓名精确筛选，如'曾玲'（可选）"
                },
            },
            "required": ["year", "quarter"]
        }

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return [
            {"year": 2025, "quarter": "Q1", "dept_lv2": "后端开发部"},
            {"year": 2025, "quarter": "Q2"},
            {"year": 2026, "quarter": "Q1", "name": "曾玲"},
        ]

    @property
    def boundaries(self) -> List[str]:
        return [
            "缺少年份或季度时不猜值，直接追问用户补全",
            "数据按季度独立计算，不支持跨年/跨季度汇总",
            "普通员工(employee)仅能看到自己1行，负责人(leader)仅能看到本部门",
            "显示层所有float列固定2位小数，底层保留全精度",
        ]

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        scope = self.permission_scope
        if not isinstance(params, dict):
            params = {}

        missing_parts: List[str] = []
        if "year" not in params or params.get("year") is None:
            missing_parts.append("年份（2024/2025/2026）")
        q_ok = ("quarter" in params and params.get("quarter")
                and params["quarter"] in ("Q1", "Q2", "Q3", "Q4"))
        if not q_ok:
            missing_parts.append("季度（Q1/Q2/Q3/Q4）")

        if missing_parts:
            hint_lines: List[str] = []
            need_year = "年份（2024/2025/2026）" in missing_parts
            need_q = "季度（Q1/Q2/Q3/Q4）" in missing_parts
            if need_year:
                hint_lines.append("请补充年份（支持2024/2025/2026三年）")
            if need_q:
                hint_lines.append("请补充季度（支持Q1/Q2/Q3/Q4四个季度）")
            detail = "；".join(hint_lines) if hint_lines else ""
            md = (
                f"### 参数缺失提醒\n\n**{detail}**。\n\n"
                f"为了准确查询绩效考核报告，请您补充**{'、'.join(missing_parts)}**。\n\n"
                "- 年份支持：2024、2025、2026\n"
                "- 季度支持：Q1（1-3月）、Q2（4-6月）、Q3（7-9月）、Q4（10-12月）\n\n"
                "示例：`2025年Q1 后端开发部 绩效考核情况`"
            )
            return ToolResult(success=True, data={"text": md, "markdown": md})

        year: int = int(params["year"])
        quarter: str = str(params["quarter"])
        dept_lv1: Optional[str] = params.get("dept_lv1") or None
        dept_lv2: Optional[str] = params.get("dept_lv2") or None
        user_id: Optional[str] = params.get("user_id") or None
        name: Optional[str] = params.get("name") or None

        scope_kwargs: Dict[str, Any] = {}
        if scope.role == "employee":
            scope_kwargs = {"scope_role": "employee", "scope_user_id": scope.user_id}
        elif scope.role == "leader" and scope.dept_lv2 and not dept_lv2:
            dept_lv2 = scope.dept_lv2

        rows = build_performance_report(
            year=year,
            quarter=quarter,
            dept_lv1=dept_lv1,
            dept_lv2=dept_lv2,
            user_id=user_id,
            name=name,
            **scope_kwargs,
        )
        rows = enrich_with_depts(rows)

        n = len(rows)
        if n == 0:
            md = (
                f"### {year}年{quarter} 绩效考核结果\n\n"
                "未匹配到任何绩效数据，请检查筛选条件（年份/季度/部门/姓名）是否正确。"
            )
            return ToolResult(success=True, data={"text": md, "markdown": md, "row_count": 0})

        pct_map = _build_percentiles(rows)
        sorted_rows = sorted(rows, key=lambda r: -r["total_score"])

        total_k = sum(r["total_score"] for r in rows)
        avg_k = total_k / n if n else 0.0
        gd = Counter(r["grade"] for r in rows)
        a_cnt = gd.get("A", 0)
        d_cnt = gd.get("D", 0)

        scope_name = dept_lv2 or dept_lv1 or "全公司"
        kpi_md = (
            f"### {year}年{quarter} {scope_name} 绩效考核表（按公式计算）\n\n"
            f"**统计范围**：{scope_name}（共 **{n}** 人），综合总分 K 平均分 **{avg_k:.2f}**，A 档率 **{a_cnt/n*100:.1f}%**，D 档率 **{d_cnt/n*100:.1f}%**。\n\n"
            "---\n\n"
            "#### 📐 计算公式说明（本表严格按以下公式得出）\n\n"
            "| 列名 | 公式 |\n|---|---|\n"
            "| 任务基数 | **固定 100**（全局统一） |\n"
            "| 难度系数 D | 来自考核表单（0.80 ~ 1.20） |\n"
            "| 完成度(质) E | 来自考核表单（0.90 ~ 1.10） |\n"
            "| 基础任务 F | **F = 100 × D × E × 0.80** |\n"
            "| 额外任务 G | 来自考核表单（额外任务加分，单位：分） |\n"
            "| 任务分 H | **H = (F + G) × 0.70** |\n"
            "| 工时 I | 季度日均工时（小时 / 天，来自出勤） |\n"
            "| 工时分 J | **J = MAX(0, (I − 8) × 3 + 15)** |\n"
            "| 总分 K | **K = H + J** |\n"
            "| 评级 | 按部门/范围内总分强制分布：A Top20% / B 20~60% / C 60~90% / D Bottom10%（N=1→B, N=2→A+B） |\n\n"
        )

        headers = [
            "姓名", "部门", "任务基数", "难度系数", "完成度(质)",
            "基础任务", "额外任务", "任务分", "工时", "工时分",
            "总分", "评级", "备注(出勤/评价)",
        ]

        lines: List[str] = []
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join(["---"] * len(headers)) + "|")

        data_loader.load_all()
        attends_by_usr = data_loader.monthly_attendances
        QUARTER_MONTHS: Dict[str, List[str]] = {
            "Q1": ["01", "02", "03"],
            "Q2": ["04", "05", "06"],
            "Q3": ["07", "08", "09"],
            "Q4": ["10", "11", "12"],
        }
        target_months = [f"{year}-{m}" for m in QUARTER_MONTHS.get(quarter, [])]
        WORK_DAYS_PER_MONTH = 22

        for r in sorted_rows:
            dept = r.get("dept_lv2") or r.get("dept_lv1") or "-"
            uid = r.get("user_id", "")

            # 备注：出勤天数 = 3个月22天 - Σabsence_count；再拼接 evaluation（若有）
            user_attends = attends_by_usr.get(uid, [])
            quarter_attends = [a for a in user_attends if a.get("ym") in target_months]
            total_absences = 0
            for a in quarter_attends:
                try:
                    total_absences += int(a.get("absence_count") or 0)
                except Exception:
                    pass
            approx_days = max(0, len(quarter_attends) * WORK_DAYS_PER_MONTH - total_absences)
            if approx_days == 0:
                approx_days = 3 * WORK_DAYS_PER_MONTH - total_absences
            evaluation = (r.get("evaluation") or "").strip()
            note_parts: List[str] = [f"出勤约{approx_days}天"]
            if evaluation:
                note_parts.append(evaluation[:40])
            note = " / ".join(note_parts)

            parts = [
                str(r.get("name", "")),
                dept,
                "100",
                _fmt2(r.get("difficulty_coef")),
                _fmt2(r.get("quality_efficiency_coef")),
                _fmt2(r.get("base_task_score")),
                _fmt_int(r.get("extra_task_score")),
                _fmt3(r.get("task_score")),
                _fmt2(r.get("quarterly_avg_work_hours")),
                _fmt2(r.get("work_hours_score")),
                _fmt3(r.get("total_score")),
                GRADE_COLOR_MD.get(r.get("grade", "C"), r.get("grade", "C")),
                note,
            ]
            lines.append("| " + " | ".join(parts) + " |")

        table_md = "\n".join(lines) + "\n\n"

        hint_md = (
            "> 💡 **说明**：任务基数**固定=100**，所有中间列（基础任务/任务分/工时分/总分）按上方公式严格推导；"
            "若需导出带完整公式列（F=100×D×E×0.8、H=(F+G)×0.7、J=MAX(0,(I-8)×3+15)、K=H+J）的 Excel 文件，"
            "请在「绩效考核」看板点击「导出Excel」按钮或让我帮您直接生成。\n"
        )

        full_md = kpi_md + table_md + hint_md

        return ToolResult(
            success=True,
            data={
                "markdown": full_md,
                "text": full_md,
                "row_count": n,
                "kpis": {"n": n, "avg_total_score": avg_k, "a_rate": a_cnt / n * 100, "d_rate": d_cnt / n * 100},
                "grade_distribution": {"A": a_cnt, "B": gd.get("B", 0), "C": gd.get("C", 0), "D": d_cnt},
                "rows": rows,
            }
        )
