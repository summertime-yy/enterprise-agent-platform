import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.agent.tools.base import BaseTool, ToolResult
from app.agent.tool_registry import ToolRegistry


class EchoTool(BaseTool):
    @property
    def name(self): return "echo"

    @property
    def description(self): return "回显输入的消息。用于测试和调试。"

    @property
    def parameters_schema(self):
        return {
            "type": "object",
            "properties": {"message": {"type": "string", "description": "要回显的消息"}},
            "required": ["message"]
        }

    def execute(self, params):
        return ToolResult(success=True, data={"echo": params["message"]})


def test_register_and_execute():
    registry = ToolRegistry()
    registry.register(EchoTool())
    assert registry.has_tool("echo") == True
    result = registry.execute("echo", {"message": "test"})
    assert result.success == True
    assert result.data["echo"] == "test"


def test_missing_required_param():
    registry = ToolRegistry()
    registry.register(EchoTool())
    result = registry.execute("echo", {})
    assert result.success == False
    assert "Missing required parameter" in result.error


def test_tool_not_found():
    registry = ToolRegistry()
    result = registry.execute("nonexistent", {})
    assert result.success == False
    assert "Tool not found" in result.error


def test_get_schemas():
    registry = ToolRegistry()
    registry.register(EchoTool())
    schemas = registry.get_all_schemas()
    assert len(schemas) == 1
    assert schemas[0]["function"]["name"] == "echo"
