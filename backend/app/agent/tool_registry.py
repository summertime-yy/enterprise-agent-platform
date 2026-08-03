from __future__ import annotations
from typing import Dict, List, Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .tools.base import BaseTool, ToolResult


class ToolRegistry:
    """工具注册中心 - 管理所有可用工具"""

    def __init__(self):
        self._tools: Dict[str, "BaseTool"] = {}

    def register(self, tool: "BaseTool") -> None:
        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> Optional["BaseTool"]:
        return self._tools.get(name)

    def has_tool(self, name: str) -> bool:
        return name in self._tools

    def execute(self, tool_name: str, params: Dict[str, Any]) -> "ToolResult":
        from .tools.base import ToolResult as _TR
        tool = self._tools.get(tool_name)
        if not tool:
            return _TR(success=False, error=f"Tool not found: {tool_name}")
        is_valid, error_msg = tool.validate_params(params)
        if not is_valid:
            return _TR(success=False, error=f"Parameter validation failed: {error_msg}")
        try:
            return tool.execute(params)
        except Exception as e:
            return _TR(success=False, error=f"Tool execution error: {str(e)}")

    def get_all_schemas(self) -> List[Dict[str, Any]]:
        return [tool.to_openai_function_schema() for tool in self._tools.values()]

    def get_tool_names(self) -> List[str]:
        return list(self._tools.keys())
