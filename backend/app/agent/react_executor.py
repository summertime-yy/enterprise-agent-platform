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

    def _build_routing_hint_message(self, perf_match) -> str:
        mode = perf_match.get("mode", "none")
        if mode not in ("force", "prompt_missing"):
            return ""
        lines = []
        lines.append("## 路由启发式（Routine Heuristic）")
        lines.append("")
        lines.append(f"当前用户输入疑似**绩效考核查询**请求（mode = {mode}）。")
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
            lines.append("请使用以上参数（或你自己从用户输入重新解析的等价参数）调用 query_performance_report。")
            lines.append("如果 query_performance_report 返回错误，再考虑调用其他工具。")
        elif mode == "prompt_missing":
            lines.append("检测到绩效关键词，但缺少**必填参数**，建议先向用户追问以下缺失项：")
            lines.append("")
            hints = perf_match.get("hints", [])
            for h in hints:
                lines.append(f"- **{h}**")
            lines.append("")
            lines.append("追问示例格式：`2025年Q1 后端开发部 绩效考核情况`")
            lines.append("")
            lines.append("**注意**：这只是路由启发式，并非强制指令。")
            lines.append("如果你从上下文中推断出缺失参数，也可以直接补全并调用工具。")
        lines.append("")
        lines.append("—— Pre-flight Hint（系统注入，不影响你按实际情况自由选择工具）")
        return "\n".join(lines)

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

        perf_match = _match_performance_query(user_input)
        if perf_match["mode"] != "none":
            hint_text = self._build_routing_hint_message(perf_match)
            self.context.add_system_addition(hint_text)
            truncated = hint_text if len(hint_text) <= 180 else hint_text[:180] + "..."
            yield {"type": "thought", "content": f"[Pre-flight Hint] 路由启发式已注入 context: {truncated}"}

        while iteration < self.max_iterations:
            iteration += 1

            try:
                # 输出思考中状态
                yield {"type": "thinking", "step": iteration}

                tool_schemas = self.tool_registry.get_all_schemas()
                messages = self.context.get_messages()
                response = await self.llm.chat(messages, tools=tool_schemas)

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

                        is_allowed, reason = self.execution_guard.check_tool_call(
                            tool_call.name, tool_call.arguments
                        )

                        if not is_allowed:
                            yield {"type": "tool_result", "tool": tool_call.name, "status": "error", "result": reason}
                            self.context.add_assistant_message(
                                content=response.content or "",
                                tool_calls=[{"id": tool_call.id, "name": tool_call.name, "arguments": tool_call.arguments}]
                            )
                            self.context.add_tool_result(tool_call.id, tool_call.name,
                                                        json.dumps({"error": reason}, ensure_ascii=False))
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
