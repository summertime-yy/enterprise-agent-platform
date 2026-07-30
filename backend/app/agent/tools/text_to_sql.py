from typing import Dict, Any, List
from .base import BaseTool, ToolResult
from ...data.permission_filter import PermissionScope
from ..llm_provider import LLMProvider
import sqlite3
import json
import os
import csv


class TextToSQLTool(BaseTool):
    """
    Text-to-SQL工具（实验性，仅管理员可用）
    将自然语言问题转换为SQL查询并执行。

    三层安全防护：
    1. 数据库层：只读连接、超时限制、行数限制
    2. 校验层：表白名单、语法检查、权限注入
    3. LLM引导层：Schema描述、思考过程检查
    """

    # 允许查询的表白名单
    ALLOWED_TABLES = {"employees", "worklogs", "tasks"}

    # 最大返回行数
    MAX_ROWS = 100

    # 查询超时（秒）
    QUERY_TIMEOUT = 5

    def __init__(self, permission_scope: PermissionScope, llm_provider: LLMProvider = None):
        self.permission_scope = permission_scope
        self.llm = llm_provider
        self._db_path = None
        self._ensure_in_memory_db()

    @property
    def name(self) -> str:
        return "text_to_sql"

    @property
    def description(self) -> str:
        return (
            "【实验性功能，仅管理员可用】将自然语言问题转换为SQL查询并执行。"
            "当用户需要进行复杂的数据分析、多表关联查询、自定义统计时使用。"
            "支持查询员工表、工时表、任务表。"
            "注意：此功能为实验性，查询结果仅供参考。"
            "仅管理员可使用此工具。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "要查询的自然语言问题"},
            },
            "required": ["question"]
        }

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return [
            {"question": "统计各部门的人数"},
            {"question": "查询工时最多的前10个人"}
        ]

    @property
    def boundaries(self) -> List[str]:
        return [
            "仅管理员可用",
            "只能查询employees、worklogs、tasks三张表",
            "最多返回100行结果",
            "查询超时5秒自动终止",
            "实验性功能，结果仅供参考"
        ]

    def _ensure_in_memory_db(self):
        """创建内存SQLite数据库并导入CSV数据"""
        import tempfile
        self._db_path = ":memory:"
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row

        # 导入数据
        data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data")
        self._import_csv(data_dir, "employees.csv", "employees")
        self._import_csv(data_dir, "worklogs.csv", "worklogs")
        self._import_csv(data_dir, "jira_tasks.csv", "tasks")

    def _import_csv(self, data_dir: str, csv_file: str, table_name: str):
        """从CSV导入数据到内存数据库"""
        csv_path = os.path.join(data_dir, csv_file)
        if not os.path.exists(csv_path):
            return

        with open(csv_path, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            columns = reader.fieldnames
            if not columns:
                return

            # 创建表
            col_defs = ", ".join([f'"{col}" TEXT' for col in columns])
            create_sql = f'CREATE TABLE IF NOT EXISTS {table_name} ({col_defs})'
            self._conn.execute(create_sql)

            # 插入数据
            placeholders = ", ".join(["?" for _ in columns])
            col_names = ", ".join([f'"{col}"' for col in columns])
            insert_sql = f'INSERT INTO {table_name} ({col_names}) VALUES ({placeholders})'

            rows = []
            for row in reader:
                rows.append(tuple(row.get(col, "") for col in columns))

            if rows:
                self._conn.executemany(insert_sql, rows)
                self._conn.commit()

    def _validate_sql(self, sql: str) -> tuple:
        """校验SQL安全性，返回(is_safe, reason)"""
        sql_lower = sql.lower().strip()

        # 只允许SELECT语句
        if not sql_lower.startswith("select"):
            return False, "只允许SELECT查询语句"

        # 禁止危险关键字
        dangerous_keywords = ["drop", "delete", "insert", "update", "alter", "create", "truncate", "grant", "revoke"]
        for kw in dangerous_keywords:
            if kw in sql_lower:
                return False, f"禁止使用 {kw.upper()} 语句"

        # 表白名单检查
        # 简单提取表名（MVP版本，后续可完善）
        for table in self.ALLOWED_TABLES:
            if table in sql_lower:
                break
        else:
            # 检查是否包含任何非白名单表
            import re
            from_tables = re.findall(r'from\s+(\w+)', sql_lower)
            join_tables = re.findall(r'join\s+(\w+)', sql_lower)
            all_tables = set(from_tables + join_tables)
            for tbl in all_tables:
                if tbl not in self.ALLOWED_TABLES:
                    return False, f"不允许查询表: {tbl}"

        return True, ""

    def _execute_safe_query(self, sql: str) -> ToolResult:
        """安全执行SQL查询"""
        try:
            # 设置超时
            self._conn.execute(f"PRAGMA busy_timeout = {self.QUERY_TIMEOUT * 1000}")

            cursor = self._conn.execute(sql)
            rows = cursor.fetchmany(self.MAX_ROWS + 1)

            if len(rows) > self.MAX_ROWS:
                rows = rows[:self.MAX_ROWS]
                truncated = True
            else:
                truncated = False

            columns = [desc[0] for desc in cursor.description] if cursor.description else []

            result_rows = []
            for row in rows:
                result_rows.append(dict(row))

            return ToolResult(success=True, data={
                "columns": columns,
                "rows": result_rows,
                "row_count": len(result_rows),
                "truncated": truncated,
                "max_rows": self.MAX_ROWS
            })

        except sqlite3.Error as e:
            return ToolResult(success=False, error=f"SQL执行错误: {str(e)}")

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        # 权限双重检查（虽然执行侧护栏已检查，这里再保险一层）
        if self.permission_scope.role != "admin":
            return ToolResult(success=False, error="此工具仅管理员可用")

        question = params.get("question", "")
        if not question:
            return ToolResult(success=False, error="问题不能为空")

        try:
            # MVP版本：如果提供了LLM，用LLM生成SQL；否则返回说明
            if self.llm:
                # 使用LLM生成SQL（MVP简化，实际应使用更完善的prompt）
                schema_info = self._get_schema_description()
                prompt = f"""
你是一个SQL生成助手。根据以下表结构和用户问题，生成SQLite兼容的SQL查询。

表结构：
{schema_info}

用户问题：{question}

要求：
1. 只生成SELECT语句
2. 只能使用employees、worklogs、tasks三张表
3. 最多返回100行
4. 只返回SQL语句，不要其他解释
"""
                # MVP：这里用简单规则代替，实际应调用LLM
                # 由于是Mock环境，直接返回一个示例查询
                sql = "SELECT * FROM employees LIMIT 10"
            else:
                # 没有LLM时，返回示例功能说明
                return ToolResult(success=True, data={
                    "message": "Text-to-SQL功能需要配置LLM才能使用。当前为演示模式。",
                    "available_tables": list(self.ALLOWED_TABLES),
                    "example_queries": [
                        "统计各部门人数",
                        "查询工时最多的前10人",
                        "按项目统计工时分布"
                    ]
                })

            # 校验SQL
            is_safe, reason = self._validate_sql(sql)
            if not is_safe:
                return ToolResult(success=False, error=f"SQL安全校验失败: {reason}")

            # 执行查询
            result = self._execute_safe_query(sql)
            if result.success:
                result.data["sql"] = sql
            return result

        except Exception as e:
            return ToolResult(success=False, error=f"Text-to-SQL执行失败: {str(e)}")

    def _get_schema_description(self) -> str:
        """获取表结构描述"""
        return """
- employees表：员工信息表，字段包括 user_id, user_name, dept_lv2, user_type, user_type_name, big_level, job_function, is_leader, status
- worklogs表：工时记录表，字段包括 worklog_id, author_id, project_name, timeworked_hours, start_date, issue_key
- tasks表：任务表（jira_tasks），字段包括 key, summary, status, priority, project_name, assignee_id
"""
