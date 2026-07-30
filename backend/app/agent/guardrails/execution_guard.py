from typing import Tuple, Dict, Any
from ..tool_registry import ToolRegistry
from ...data.permission_filter import PermissionScope


class ExecutionGuard:
    """
    执行侧护栏 - 防止越权操作、工具滥用

    防护机制：
    1. 工具白名单：只允许调用注册过的工具
    2. 参数校验：验证参数类型、范围、格式
    3. 权限注入：自动注入权限过滤条件
    """

    def __init__(self, tool_registry: ToolRegistry, permission_scope: PermissionScope):
        self.tool_registry = tool_registry
        self.permission_scope = permission_scope

    def check_tool_call(self, tool_name: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        # 1. 工具白名单检查
        if not self.tool_registry.has_tool(tool_name):
            return False, f"工具不在白名单中: {tool_name}"

        tool = self.tool_registry.get_tool(tool_name)

        # 2. 参数验证
        is_valid, error = tool.validate_params(params)
        if not is_valid:
            return False, f"参数验证失败: {error}"

        # 3. 权限检查
        if not self._check_permission(tool_name, params):
            return False, "权限不足，无法执行此操作"

        return True, ""

    def _check_permission(self, tool_name: str, params: Dict[str, Any]) -> bool:
        role = self.permission_scope.role
        if tool_name == "text_to_sql":
            return role == "admin"
        if tool_name == "export_excel":
            return role in ["admin", "leader"]
        return True
