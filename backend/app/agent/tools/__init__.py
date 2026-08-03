from .base import BaseTool, ToolResult
from ..tool_registry import ToolRegistry

tool_registry = ToolRegistry()
if not hasattr(tool_registry, "tools"):
    tool_registry.tools = tool_registry._tools

from . import performance_report
