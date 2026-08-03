from typing import List, Dict, Any
from dataclasses import dataclass, field
import json


@dataclass
class ConversationContext:
    messages: List[Dict[str, Any]] = field(default_factory=list)
    max_messages: int = 20


class ContextManager:
    """
    上下文管理器 - 滑动窗口策略

    MVP实现：
    1. 系统提示词始终保留
    2. 超出消息数限制时，丢弃最早的用户-助手对话对
    3. 工具结果大表格自动截断为摘要
    """

    def __init__(self, system_prompt: str = "", max_messages: int = 20):
        self.system_prompt = system_prompt
        self.max_messages = max_messages
        self.context = ConversationContext(max_messages=max_messages)
        if system_prompt:
            self.context.messages.append({"role": "system", "content": system_prompt})

    def add_user_message(self, content: str) -> None:
        self.context.messages.append({"role": "user", "content": content})
        self._truncate_if_needed()

    def add_assistant_message(self, content: str, tool_calls: List = None) -> None:
        msg = {"role": "assistant", "content": content}
        if tool_calls:
            # 转换为OpenAI兼容格式:
            # {"id": "...", "type": "function", "function": {"name": "...", "arguments": "..."}}
            formatted_tool_calls = []
            for tc in tool_calls:
                # 兼容多种输入格式
                if isinstance(tc, dict):
                    tc_id = tc.get("id", tc.get("tool_call_id", ""))
                    tc_name = tc.get("name", tc.get("tool", ""))
                    tc_args = tc.get("arguments", tc.get("params", {}))
                else:
                    # ToolCall对象
                    tc_id = getattr(tc, "id", "")
                    tc_name = getattr(tc, "name", "")
                    tc_args = getattr(tc, "arguments", {})

                # arguments必须是JSON字符串
                if isinstance(tc_args, dict):
                    args_str = json.dumps(tc_args, ensure_ascii=False)
                else:
                    args_str = str(tc_args)

                formatted_tool_calls.append({
                    "id": tc_id,
                    "type": "function",
                    "function": {
                        "name": tc_name,
                        "arguments": args_str,
                    }
                })
            msg["tool_calls"] = formatted_tool_calls
        self.context.messages.append(msg)
        self._truncate_if_needed()

    def add_tool_result(self, tool_call_id: str, tool_name: str, result: str) -> None:
        truncated_result = self._truncate_large_result(result)
        self.context.messages.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "name": tool_name,
            "content": truncated_result
        })
        self._truncate_if_needed()

    def add_system_addition(self, content: str) -> None:
        """追加一条 system 附加消息。用于 Pre-flight Hint、权限说明等会话级附加信息。

        *不修改*全局共享的 system_prompt 原字符串（它是所有会话共享的模板）。
        """
        self.context.messages.append({"role": "system", "content": content})
        self._truncate_if_needed()

    def get_messages(self) -> List[Dict[str, Any]]:
        return list(self.context.messages)

    def clear(self) -> None:
        system_msg = self.context.messages[0] if self.context.messages and self.context.messages[0]["role"] == "system" else None
        self.context.messages.clear()
        if system_msg:
            self.context.messages.append(system_msg)

    def _truncate_if_needed(self) -> None:
        if len(self.context.messages) <= self.max_messages:
            return
        system_msg = None
        start_idx = 0
        if self.context.messages and self.context.messages[0]["role"] == "system":
            system_msg = self.context.messages[0]
            start_idx = 1
        excess = len(self.context.messages) - self.max_messages
        remove_count = min(excess, len(self.context.messages) - start_idx)
        # 确保移除偶数条（用户-助手对）
        if remove_count % 2 != 0:
            remove_count += 1
        new_messages = [system_msg] if system_msg else []
        new_messages.extend(self.context.messages[start_idx + remove_count:])
        self.context.messages = new_messages

    def _truncate_large_result(self, result: str, max_chars: int = 2000) -> str:
        if len(result) <= max_chars:
            return result
        return result[:max_chars] + "\n\n[结果已截断，完整内容请查看详情]"

    @property
    def message_count(self) -> int:
        return len(self.context.messages)
