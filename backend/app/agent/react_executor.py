import json
import asyncio
import re
import uuid as _uuid_mod
from datetime import datetime, timedelta
from typing import AsyncGenerator, Dict, Any, Optional, Tuple
from .llm_provider import LLMProvider
from .tool_registry import ToolRegistry
from .context_manager import ContextManager
from .guardrails import InputGuard, ExecutionGuard, OutputGuard
from ..data.permission_filter import PermissionScope

uuid = _uuid_mod.uuid4


_PERF_KEYWORDS = [
    "绩效", "考核", "评级", "grade", "综合总分", "任务基数",
    "强制分布", "K值", "KPI排名", "季度考核", "年度考核",
    "绩效报表", "绩效汇总", "绩效明细", "绩效考核表",
    "任务分", "工时分", "A档", "B档", "C档", "D档", "A档卓越", "D档需改进",
]

_EXPORT_KEYWORDS = [
    "导出", "下载", "发我文件", "导出来", "导表", "保存附件",
    "xlsx", "excel", "Excel", "报表附件", "报表下载",
]

_SQL_KEYWORDS = [
    "用SQL", "写SQL", "SQL查询", "sql语句", "SQL语句",
    "自定义统计", "多表关联", "join", "JOIN",
    "group by", "GROUP BY", "窗口函数",
]


def _match_performance_query(user_input: str) -> Dict[str, Any]:
    """高性能关键词匹配 → 优先强制 query_performance_report 工具调用。

    返回: dict 字段:
      - mode: 'force'(年+季全,直接execute) / 'prompt_missing'(有绩效关键词但缺年/季,直接输出追问) / 'none'(不匹配)
      - params: 若 mode=force 则为参数
      - hints: 若 mode=prompt_missing 则为缺失项列表
    """
    empty: Dict[str, Any] = {"mode": "none"}
    if not user_input:
        return empty
    text = user_input
    has_kw = any(k in text for k in _PERF_KEYWORDS)
    if not has_kw:
        return empty

    y_match = re.search(r"(20[2-5]\d)\s*年?", text)
    year = int(y_match.group(1)) if y_match else None
    q_match = re.search(r"第?([1-4])季度|Q([1-4])", text, re.IGNORECASE)
    quarter = None
    if q_match:
        qv = q_match.group(1) or q_match.group(2)
        quarter = f"Q{qv}"
    if year is None or quarter is None:
        hints = []
        if year is None:
            hints.append("年份（2024 / 2025 / 2026）")
        if quarter is None:
            hints.append("季度（Q1 / Q2 / Q3 / Q4）")
        return {"mode": "prompt_missing", "hints": hints}

    dept2_match = re.search(
        r"(后端开发部|前端开发部|算法研究部|质量保障部|系统架构部)", text
    )
    dept1_match = re.search(r"(研发事业群)", text)
    params: Dict[str, Any] = {"year": year, "quarter": quarter}
    if dept2_match:
        params["dept_lv2"] = dept2_match.group(1)
    elif dept1_match:
        params["dept_lv1"] = dept1_match.group(1)

    uid_match = re.search(r"EMP\d{3}", text)
    if uid_match:
        params["user_id"] = uid_match.group(0)

    return {"mode": "force", "params": params, "year": year, "quarter": quarter}


def _match_export_query(user_input: str) -> Dict[str, Any]:
    """导出关键词匹配 → 优先强制 export_excel 工具调用。

    返回: {'mode': 'force'|'suggest'|'none', 'reason': str}
      - force: 强导出意图（导出/下载/xlsx等明确文件动作词）
      - suggest: 弱导出暗示（先查询再下载这种两段式）
      - none: 不匹配
    """
    empty: Dict[str, Any] = {"mode": "none"}
    if not user_input:
        return empty
    text = user_input
    strong = False
    weak = False

    strong_kws = [
        "导出", "下载", "发我文件", "发我xlsx", "发我excel", "保存附件",
        "导出来", "导表", "报表附件", "报表下载", "xlsx", "excel文件",
    ]
    weak_kws = [
        "再导出来", "再下载", "然后导出", "先查再导", "先查再导出",
        "查完导出来", "查询再导出", "查完导出",
    ]
    if any(k in text for k in strong_kws):
        strong = True
    if any(k in text for k in weak_kws):
        weak = True

    if strong:
        return {"mode": "force", "reason": "检测到明确的导出/下载文件动作"}
    if weak:
        return {"mode": "suggest", "reason": "检测到先查后导的两段式意图"}
    return empty


def _match_sql_query(user_input: str, is_admin: bool) -> Dict[str, Any]:
    """Text-to-SQL 关键词匹配 → 管理员身份下强制优先 text_to_sql。

    返回: {'mode': 'force'|'none', 'reason': str}
    """
    empty: Dict[str, Any] = {"mode": "none"}
    if not user_input or not is_admin:
        return empty
    text = user_input
    trigger_kws = [
        "用SQL", "写SQL", "SQL查询", "sql语句", "SQL语句",
        "写个SQL", "写一条SQL", "sql查", "SQL查",
        "自定义统计", "多表关联", "join一下", "JOIN一下",
        "窗口函数", "group by", "GROUP BY",
    ]
    if any(k in text for k in trigger_kws):
        return {"mode": "force", "reason": "检测到SQL自定义查询意图 + 管理员权限"}
    return empty


class SafeReActExecutor:
    """
    安全的ReAct循环执行器

    核心逻辑：
    while iteration < max_iterations:
        response = llm.chat(messages, tools=schemas)
        if response.has_tool_calls:
            执行工具 → 结果加入消息 → 继续循环
        else:
            输出最终答案 → break

    防护机制：
    - 最大轮次限制（防死循环）
    - 工具白名单 + 参数校验
    - 自我纠错（工具执行错误时自动重试）
    - 输入侧提示注入防护
    """

    def __init__(
        self,
        llm_provider: LLMProvider,
        tool_registry: ToolRegistry,
        permission_scope: PermissionScope,
        system_prompt: str = None,
        max_iterations: int = 10,
    ):
        self.llm = llm_provider
        self.tool_registry = tool_registry
        self.permission_scope = permission_scope
        self.max_iterations = max_iterations

        self.input_guard = InputGuard()
        self.execution_guard = ExecutionGuard(tool_registry, permission_scope)
        self.output_guard = OutputGuard()

        if system_prompt is None:
            system_prompt = self._load_default_system_prompt()
        system_prompt += self.input_guard.get_system_prompt_addition()
        self.context = ContextManager(system_prompt=system_prompt)

    def _load_default_system_prompt(self) -> str:
        import os
        prompt_path = os.path.join(os.path.dirname(__file__), "prompts", "system_prompt.md")
        try:
            with open(prompt_path, "r", encoding="utf-8") as f:
                prompt = f.read()
            return self._inject_time_variables(prompt)
        except FileNotFoundError:
            return "你是企业内部人力数据分析助手。"

    def _inject_time_variables(self, prompt: str) -> str:
        """向系统提示词注入当前时间变量"""
        now = datetime.now()
        weekday_map = {0: "一", 1: "二", 2: "三", 3: "四", 4: "五", 5: "六", 6: "日"}

        # 本月第一天和最后一天
        current_month_start = now.replace(day=1)
        if current_month_start.month == 12:
            next_month = current_month_start.replace(year=current_month_start.year + 1, month=1)
        else:
            next_month = current_month_start.replace(month=current_month_start.month + 1)
        current_month_end = next_month - timedelta(days=1)

        # 上月第一天和最后一天
        if current_month_start.month == 1:
            last_month_start = current_month_start.replace(year=current_month_start.year - 1, month=12)
        else:
            last_month_start = current_month_start.replace(month=current_month_start.month - 1)
        last_month_end = current_month_start - timedelta(days=1)

        # 昨天
        yesterday = now - timedelta(days=1)

        replacements = {
            "{{current_date}}": now.strftime("%Y-%m-%d"),
            "{{current_time}}": now.strftime("%H:%M:%S"),
            "{{current_weekday}}": weekday_map[now.weekday()],
            "{{current_year}}": str(now.year),
            "{{last_year}}": str(now.year - 1),
            "{{yesterday_date}}": yesterday.strftime("%Y-%m-%d"),
            "{{current_month_start}}": current_month_start.strftime("%Y-%m-%d"),
            "{{current_month_end}}": current_month_end.strftime("%Y-%m-%d"),
            "{{last_month_start}}": last_month_start.strftime("%Y-%m-%d"),
            "{{last_month_end}}": last_month_end.strftime("%Y-%m-%d"),
        }

        for key, value in replacements.items():
            prompt = prompt.replace(key, value)

        return prompt

    def _get_tool_display_name(self, tool_name: str) -> str:
        """获取工具的中文显示名"""
        name_map = {
            "query_worklogs": "工时查询",
            "query_employees": "人员查询",
            "query_tasks": "任务查询",
            "export_excel": "Excel导出",
            "text_to_sql": "Text-to-SQL",
            "query_performance_report": "绩效查询",
        }
        return name_map.get(tool_name, tool_name)

    def _build_routing_hint_message(self, perf_match, export_match, sql_match, user_input: str) -> str:
        hints: List[str] = []

        if perf_match.get("mode") in ("force", "prompt_missing"):
            mode = perf_match["mode"]
            lines = []
            lines.append(f"### 绩效查询（PERF）路由启发式（mode = {mode}）")
            lines.append("")
            if mode == "force":
                lines.append("检测到完整的年+季参数，建议**优先调用 query_performance_report 工具**。")
                lines.append("")
                lines.append("已解析参数：")
                year = perf_match.get("year")
                quarter = perf_match.get("quarter")
                params = perf_match.get("params", {})
                lines.append(f"- year = {year}")
                lines.append(f"- quarter = {quarter}")
                lines.append(f"- params = {json.dumps(params, ensure_ascii=False)}")
                lines.append("")

                # PERF-CONF 消解：任务完成率 / grade分布 等混合意图判断
                task_kw = ["任务完成率", "完成率分布", "story完成", "bug数量", "任务数", "任务分布", "任务状态", "任务优先级"]
                has_task_intent = any(k in user_input for k in task_kw)
                perf_kw_only = ["grade分布", "A档", "B档", "C档", "D档", "综合总分", "强制分布", "工时分", "任务分", "K值"]
                has_perf_only = any(k in user_input for k in perf_kw_only)

                if has_task_intent and has_perf_only:
                    lines.append("")
                    lines.append("⚠️ **混合意图检测**：用户同时提到了绩效维度（grade/工时分/K值）和任务维度（任务完成率/bug数）。")
                    lines.append("")
                    lines.append("**判定规则（优先级从高到低）：**")
                    lines.append("1. 如果明确提到「任务完成率」「bug 数量」「story 数量」等**任务侧指标**，请调用 **query_tasks**（视图类型 count，按状态/优先级/项目分组）。")
                    lines.append("   - 「任务完成率」= 已完成任务数 / 总任务数，属于任务层面统计，用 query_tasks。")
                    lines.append("2. 如果核心是「每个人的绩效得分」「grade 分布」「综合总分 K」「工时分/任务分」等**绩效侧指标**，才调用 query_performance_report。")
                    lines.append("3. 同时有 grade分布 + 任务完成率 时，**任务完成率权重更高**，优先用 query_tasks。")
                    lines.append("")

                lines.append("请使用以上参数（或你自己从用户输入重新解析的等价参数）调用 query_performance_report。")
                lines.append("如果 query_performance_report 返回错误，再考虑调用其他工具。")
            elif mode == "prompt_missing":
                lines.append("检测到绩效关键词，但缺少**必填参数**，建议先向用户追问以下缺失项：")
                lines.append("")
                for h in perf_match.get("hints", []):
                    lines.append(f"- **{h}**")
                lines.append("")
                lines.append("追问示例格式：`2025年Q1 后端开发部 绩效考核情况`")
            hints.append("\n".join(lines))

        if export_match.get("mode") in ("force", "suggest"):
            mode = export_match["mode"]
            lines = []
            lines.append(f"### 导出（EXPORT）路由启发式（mode = {mode}）")
            lines.append("")
            lines.append(f"判定依据：{export_match.get('reason', '')}")
            lines.append("")
            if mode == "force":
                lines.append("**【强指令】用户明确要求生成文件并下载/导出，必须第一步就调用 export_excel 工具。**")
                lines.append("")

                data_type_hint = "tasks"
                if any(k in user_input for k in ["工时", "考勤", "工时分布", "工时汇总", "打卡"]):
                    data_type_hint = "worklogs"
                elif any(k in user_input for k in ["人员", "员工", "花名册", "名单", "职级分布", "人员档案"]):
                    data_type_hint = "employees"
                elif any(k in user_input for k in ["绩效", "考核", "评级", "grade", "总分K", "K值", "A档", "B档", "C档", "D档", "KPI"]):
                    data_type_hint = "performance"
                elif any(k in user_input for k in ["任务", "JIRA", "jira", "bug", "story", "issue", "待办"]):
                    data_type_hint = "tasks"

                lines.append(f"**MUST: data_type = `{data_type_hint}`**")
                lines.append("")
                lines.append("export_excel 参数：")
                lines.append("- `data_type`（必填）：已建议如上")
                lines.append("- `period_start` / `period_end`：工时/任务类必填 YYYY-MM-DD")
                lines.append("- `year` / `quarter`：绩效类必填（如 2025, Q1）")
                lines.append("- `dept`：可选，部门筛选")
                lines.append("- `sort_by`：绩效排序方式，`dept_grade`=按部门+按评级（默认），`total`=按总分降序")
                lines.append("- `report_type`：已废弃，不要传")
                lines.append("")
                lines.append("**DO NOT：禁止先调用 query_* 工具再导出，必须直接一步调用 export_excel。**")
            else:
                lines.append("检测到「先查再导」意图，请先调用查询工具获取数据，再调用 export_excel 生成文件。")
            hints.append("\n".join(lines))

        if sql_match.get("mode") == "force":
            lines = []
            lines.append("### Text-to-SQL 路由启发式（mode = force）")
            lines.append("")
            lines.append(f"判定依据：{sql_match.get('reason', '')}")
            lines.append("")

            perf_kw_in_sql = ["综合总分", "K值", "强制分布", "A档", "B档", "C档", "D档",
                              "grade", "绩效", "考核", "任务分", "工时分"]
            has_perf_context = any(k in user_input for k in perf_kw_in_sql)

            if has_perf_context:
                lines.append("⚠️ **混合意图检测**：用户同时提到了「SQL」和「绩效相关指标（K值/综合总分/grade等）」。")
                lines.append("")
                lines.append("**判定规则（优先级从高到低）：**")
                lines.append("1. 如果核心目标是**查询绩效数据/排名/分布**（如「各部门K值」「各部门grade分布」），只是随口提到\"用SQL\"，请**优先调用 query_performance_report**（专用工具，结果更准确）。")
                lines.append("   - 关键词权重：「K值」「综合总分」「grade分布」「A档B档C档D档」 > 「SQL」「用SQL」")
                lines.append("2. 如果明确是「练习SQL」「需要SQL语句」「想直接看原始表数据」「自定义多表 join」等 SQL 原生意图，才调用 **text_to_sql**。")
                lines.append("")
            else:
                lines.append("用户明确要求**用 SQL / 自定义统计 / 多表关联**查询，且当前为管理员权限。")
                lines.append("")
                lines.append("请**直接调用 text_to_sql 工具**，参数 `question` 填入用户的自然语言查询原句。")
                lines.append("")

            lines.append("text_to_sql 可访问表：")
            lines.append("- `employees`：员工表（user_id, user_name, dept_lv1, dept_lv2, user_type_name, big_level, job_function, hire_date）")
            lines.append("- `worklogs`：工时表（worklog_id, author_id, issue_key, project_name, time_spent_hours, work_date, dept_lv2）")
            lines.append("- `jira_tasks`：任务表（issue_id, issue_key, project_name, assignee_id, assignee_name, assignee_dept, summary, issuetype_name, priority_name, issuestatus_name, timespent_hours, created, duedate）")
            lines.append("- `performance_review_forms`：绩效表（user_id, year, quarter, task_completion_rate, difficulty_coef, quality_efficiency_coef, extra_task_score, grade)")
            lines.append("- `monthly_attendances`：月考勤表（user_id, ym, work_hours_avg_day, attendance_days）")
            lines.append("")
            lines.append("**重要：直接调用工具，不要先输出权限确认等文字。**")
            hints.append("\n".join(lines))

        if not hints:
            return ""

        header = "## 路由启发式（Routine Heuristic / Pre-flight Hint）\n"
        header += "\n以下为系统注入的路由建议，优先级从上到下递减。请优先采纳 top 建议。\n"
        footer = "\n\n—— Pre-flight Hint（系统注入，不影响你按实际情况自由选择工具；若判断明显不合理可忽略）"
        return header + "\n\n---\n\n".join(hints) + footer

    async def run(self, user_input: str) -> AsyncGenerator[Dict[str, Any], None]:
        # 输入侧护栏检查
        is_safe, reason = self.input_guard.check(user_input)
        if not is_safe:
            yield {"type": "error", "message": reason}
            return

        if self.input_guard.is_high_risk_operation(user_input):
            yield {"type": "thought", "content": "检测到高风险操作，已记录操作日志。"}

        self.context.add_user_message(user_input)

        iteration = 0

        is_admin = self.permission_scope.role == "admin"
        perf_match = _match_performance_query(user_input)
        export_match = _match_export_query(user_input)
        sql_match = _match_sql_query(user_input, is_admin)

        if any(m.get("mode") != "none" for m in [perf_match, export_match, sql_match]):
            hint_text = self._build_routing_hint_message(perf_match, export_match, sql_match, user_input)
            self.context.add_system_addition(hint_text)
            truncated = hint_text if len(hint_text) <= 200 else hint_text[:200] + "..."
            yield {"type": "thought", "content": f"[Pre-flight Hint] 路由启发式已注入 context: {truncated}"}

        def _to_text(obj: Any) -> str:
            """Convert tool result to plain text for final LLM summary fallback."""
            if obj is None:
                return ""
            if isinstance(obj, str):
                return obj
            try:
                return json.dumps(obj, ensure_ascii=False, indent=2)
            except Exception:
                return str(obj)

        buffered_tool_results_text: List[str] = []

        while iteration < self.max_iterations:
            iteration += 1

            try:
                # 输出思考中状态
                yield {"type": "thinking", "step": iteration}

                tool_schemas = self.tool_registry.get_all_schemas()
                messages = self.context.get_messages()
                try:
                    response = await self.llm.chat(messages, tools=tool_schemas)
                except Exception as llm_err:
                    # LLM调用失败，如果已有工具结果，直接基于已有结果输出摘要
                    if buffered_tool_results_text:
                        combined_text = "\n\n".join(buffered_tool_results_text)
                        fallback_summary = (
                            f"以下是已查询到的数据（LLM二次生成失败，展示原始结果摘要）：\n\n{combined_text}"
                        )
                        for char in fallback_summary:
                            yield {"type": "content", "content": char}
                            await asyncio.sleep(0.005)
                        yield {"type": "done"}
                        return
                    raise llm_err

                if response.tool_calls:
                    # 输出思考内容
                    if response.content and response.content.strip():
                        yield {"type": "thought", "content": response.content}

                    for tool_call in response.tool_calls:
                        tool_display = self._get_tool_display_name(tool_call.name)
                        yield {
                            "type": "tool_call",
                            "tool_call_id": tool_call.id,
                            "tool": tool_call.name,
                            "tool_display": tool_display,
                            "params": tool_call.arguments
                        }

                        is_allowed, guard_reason = self.execution_guard.check_tool_call(
                            tool_call.name, tool_call.arguments
                        )

                        if not is_allowed:
                            yield {"type": "tool_result", "tool": tool_call.name, "status": "error", "result": guard_reason}
                            self.context.add_assistant_message(
                                content=response.content or "",
                                tool_calls=[{"id": tool_call.id, "name": tool_call.name, "arguments": tool_call.arguments}]
                            )
                            self.context.add_tool_result(tool_call.id, tool_call.name,
                                                        json.dumps({"error": guard_reason}, ensure_ascii=False))
                            continue

                        result = self.tool_registry.execute(tool_call.name, tool_call.arguments)

                        # 生成摘要信息
                        result_summary = self._get_result_summary(tool_call.name, result)
                        yield {
                            "type": "tool_result",
                            "tool": tool_call.name,
                            "tool_display": tool_display,
                            "status": "ok" if result.success else "error",
                            "result": result.data if result.success else result.error,
                            "summary": result_summary
                        }

                        self.context.add_assistant_message(
                            content=response.content or "",
                            tool_calls=[{"id": tool_call.id, "name": tool_call.name, "arguments": tool_call.arguments}]
                        )

                        result_str = json.dumps(result.to_dict(), ensure_ascii=False)
                        wrapped_result = self.input_guard.wrap_tool_result(result_str)
                        self.context.add_tool_result(tool_call.id, tool_call.name, wrapped_result)

                        if result.success and result.data is not None:
                            buffered_tool_results_text.append(
                                f"[{tool_display}] {result_summary}\n{_to_text(result.data)}"
                            )

                    continue

                else:
                    is_safe, _ = self.output_guard.check(response.content)
                    final_content = response.content if is_safe else self.output_guard.sanitize(response.content)

                    # 输出最终思考完成状态
                    yield {"type": "thought_final", "content": response.content if response.content and response.content.strip() else "分析完成，正在生成回答"}

                    for char in final_content:
                        yield {"type": "content", "content": char}
                        await asyncio.sleep(0.01)

                    yield {"type": "done"}
                    return

            except Exception as e:
                import traceback
                traceback.print_exc()
                # 兜底：如果已有工具结果，直接输出原始结果摘要
                if buffered_tool_results_text:
                    combined_text = "\n\n".join(buffered_tool_results_text)
                    fallback_summary = (
                        f"[兜底] 生成最终文字时出错: {str(e)}\n以下是已查询到的原始数据：\n\n{combined_text}"
                    )
                    for char in fallback_summary:
                        yield {"type": "content", "content": char}
                        await asyncio.sleep(0.005)
                    yield {"type": "done"}
                    return
                yield {"type": "error", "message": f"处理出错: {str(e)}"}
                return

        # 达到最大步数时的兜底：让LLM基于已有信息生成最终回答
        yield {"type": "thinking", "step": self.max_iterations + 1}

        try:
            messages = self.context.get_messages()
            # 不带tools调用，强制LLM生成最终回答
            response = await self.llm.chat(
                messages + [{"role": "system", "content": "你已经进行了多轮工具调用但仍未完成分析。请基于当前已获取的所有数据，直接给出你能提供的最完整的回答。如果数据不足，请如实说明哪些数据缺失，并基于已有数据给出部分结论。不要继续调用工具。"}],
                tools=None
            )

            is_safe, _ = self.output_guard.check(response.content)
            final_content = response.content if is_safe else self.output_guard.sanitize(response.content)

            yield {"type": "thought_final", "content": "已达到最大思考轮次，基于现有数据生成回答"}

            for char in final_content:
                yield {"type": "content", "content": char}
                await asyncio.sleep(0.01)

            yield {"type": "done"}
            return

        except Exception as e:
            import traceback
            traceback.print_exc()
            # 兜底：如果已有工具结果，直接输出原始结果摘要
            if buffered_tool_results_text:
                combined_text = "\n\n".join(buffered_tool_results_text)
                fallback_summary = (
                    f"[兜底] 达到最大轮次且最终生成失败: {str(e)}\n以下是已查询到的原始数据：\n\n{combined_text}"
                )
                for char in fallback_summary:
                    yield {"type": "content", "content": char}
                    await asyncio.sleep(0.005)
                yield {"type": "done"}
                return
            yield {"type": "error", "message": f"处理出错: {str(e)}"}
            return

    def _get_result_summary(self, tool_name: str, result) -> str:
        """生成工具结果的摘要信息"""
        if not result.success:
            return f"执行失败: {result.error}"

        data = result.data

        if tool_name == "query_employees":
            total = data.get("total", 0)
            view_type = data.get("view_type", "list")
            if view_type == "count":
                return f"查询到 {total} 条人员记录"
            elif view_type == "list":
                emps = data.get("employees", [])
                return f"查询到 {len(emps) if isinstance(emps, list) else total} 位员工信息"
            else:
                return f"查询到 {total} 条记录"

        elif tool_name == "query_worklogs":
            total = data.get("total_hours", 0)
            count = data.get("total_records", data.get("count", 0))
            return f"查询到 {count} 条工时记录，合计 {total} 小时"

        elif tool_name == "query_tasks":
            total = data.get("total", 0)
            return f"查询到 {total} 条任务记录"

        elif tool_name == "query_performance_report":
            n = data.get("row_count") if isinstance(data, dict) else None
            if n is None and isinstance(data, dict):
                md = data.get("markdown", "") or data.get("text", "")
                lines = [ln for ln in md.splitlines() if ln.strip().startswith("|") and "---" not in ln]
                non_hdr = [ln for ln in lines if "员工号" not in ln and "KPI" not in ln and "总人数" not in ln and "综合总分K平均分" not in ln and "A档卓越率" not in ln and "D档需改进率" not in ln]
                n = len(non_hdr)
            return f"查询到 {n if n is not None else '若干'} 条绩效考核记录"

        elif tool_name == "export_excel":
            return "Excel文件生成成功"

        elif tool_name == "text_to_sql":
            return "SQL查询执行完成"

        else:
            return "执行完成"
