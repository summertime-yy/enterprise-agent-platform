from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class ToolResult:
    """工具执行结果"""
    def __init__(self, success: bool, data: Any = None, error: str = None):
        self.success = success
        self.data = data
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        return {"success": self.success, "data": self.data, "error": self.error}


class BaseTool(ABC):
    """
    工具基类 - 遵循ACI(Agent-Computer Interface)设计规范

    每个工具必须包含：
    - name: 直观、动词开头、不缩写
    - description: 说明"什么时候用"而非只是"能做什么"，列出边界条件
    - parameters_schema: JSON Schema格式，类型明确、枚举值列出、必填项标注
    - examples: 每个参数附带1-2个真实示例
    - boundaries: 明确列出不适用场景和已知限制
    """

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        pass

    @property
    @abstractmethod
    def parameters_schema(self) -> Dict[str, Any]:
        pass

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return []

    @property
    def boundaries(self) -> List[str]:
        return []

    @abstractmethod
    def execute(self, params: Dict[str, Any]) -> ToolResult:
        pass

    def validate_params(self, params: Dict[str, Any]) -> tuple:
        """验证参数，返回(is_valid, error_message)"""
        required = self.parameters_schema.get("required", [])
        for param in required:
            if param not in params:
                return False, f"Missing required parameter: {param}"
        properties = self.parameters_schema.get("properties", {})
        for param_name, param_value in params.items():
            if param_name not in properties:
                continue
            expected_type = properties[param_name].get("type")
            if expected_type == "string" and not isinstance(param_value, str):
                return False, f"Parameter {param_name} should be string"
            if expected_type == "integer" and not isinstance(param_value, int):
                return False, f"Parameter {param_name} should be integer"
        return True, None

    def to_openai_function_schema(self) -> Dict[str, Any]:
        """转换为OpenAI Function Calling格式"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            }
        }
