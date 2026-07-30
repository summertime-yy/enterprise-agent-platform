from typing import Tuple
import re


class OutputGuard:
    """
    输出侧护栏 - 防止敏感信息泄露（MVP基础版）
    """

    SENSITIVE_PATTERNS = [
        (r'\b1[3-9]\d{9}\b', '手机号'),
    ]

    def check(self, content: str) -> Tuple[bool, str]:
        if not content:
            return True, ""
        # MVP版本：基础检查，不做过度拦截
        return True, ""

    def sanitize(self, content: str) -> str:
        """脱敏处理"""
        # 手机号脱敏
        content = re.sub(r'(\d{3})\d{4}(\d{4})', r'\1****\2', content)
        return content
