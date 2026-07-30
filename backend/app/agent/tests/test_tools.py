import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.agent.tools.query_worklogs import QueryWorklogsTool
from app.agent.tools.query_employees import QueryEmployeesTool
from app.agent.tools.query_tasks import QueryTasksTool
from app.agent.tools.text_to_sql import TextToSQLTool
from app.agent.tools.export_excel import ExportExcelTool
from app.data.permission_filter import PermissionScope


@pytest.fixture
def admin_scope():
    return PermissionScope(user_id="EMP001", role="admin")


# ===== QueryWorklogsTool tests =====
def test_query_worklogs_summary(admin_scope):
    tool = QueryWorklogsTool(admin_scope)
    result = tool.execute({"period_start": "2025-01-01", "period_end": "2025-03-31", "view_type": "summary"})
    assert result.success == True
    assert result.data["view_type"] == "summary"
    assert len(result.data["summary"]["departments"]) > 0


def test_query_worklogs_by_dept(admin_scope):
    tool = QueryWorklogsTool(admin_scope)
    result = tool.execute({"dept": "后端开发部", "period_start": "2025-01-01", "period_end": "2025-03-31", "view_type": "summary"})
    assert result.success == True
    assert len(result.data["summary"]["departments"]) == 1
    assert result.data["summary"]["departments"][0]["dept"] == "后端开发部"


def test_query_worklogs_missing_required_params(admin_scope):
    tool = QueryWorklogsTool(admin_scope)
    is_valid, error = tool.validate_params({})
    assert is_valid == False
    assert "period_start" in error


# ===== QueryEmployeesTool tests =====
def test_query_employees_list(admin_scope):
    tool = QueryEmployeesTool(admin_scope)
    result = tool.execute({"view_type": "list"})
    assert result.success == True
    assert result.data["total"] > 0
    assert len(result.data["employees"]) > 0


def test_query_employees_count(admin_scope):
    tool = QueryEmployeesTool(admin_scope)
    result = tool.execute({"view_type": "count"})
    assert result.success == True
    assert result.data["total"] > 0
    assert "by_dept" in result.data


def test_query_employees_by_dept(admin_scope):
    tool = QueryEmployeesTool(admin_scope)
    result = tool.execute({"dept": "后端开发部", "view_type": "list"})
    assert result.success == True
    for emp in result.data["employees"]:
        assert emp["dept_lv2"] == "后端开发部"


# ===== QueryTasksTool tests =====
def test_query_tasks_count(admin_scope):
    tool = QueryTasksTool(admin_scope)
    result = tool.execute({"view_type": "count"})
    assert result.success == True
    assert result.data["total"] > 0
    assert "by_status" in result.data


def test_query_tasks_list(admin_scope):
    tool = QueryTasksTool(admin_scope)
    result = tool.execute({"view_type": "list"})
    assert result.success == True
    assert result.data["total"] > 0


# ===== TextToSQLTool tests =====
def test_text_to_sql_admin_only(admin_scope):
    tool = TextToSQLTool(admin_scope)
    result = tool.execute({"question": "测试"})
    # 演示模式下返回功能说明
    assert result.success == True
    assert "available_tables" in result.data


def test_text_to_sql_employee_denied():
    employee_scope = PermissionScope(user_id="EMP001", role="employee")
    tool = TextToSQLTool(employee_scope)
    result = tool.execute({"question": "测试"})
    assert result.success == False
    assert "管理员" in result.error


# ===== ExportExcelTool tests =====
def test_export_excel_admin(admin_scope):
    tool = ExportExcelTool(admin_scope)
    result = tool.execute({
        "period_start": "2025-01-01",
        "period_end": "2025-03-31",
        "report_type": "hours_report"
    })
    assert result.success == True
    assert result.data["file_type"] == "xlsx"
    assert len(result.data["file_content_base64"]) > 0


def test_export_excel_employee_denied():
    employee_scope = PermissionScope(user_id="EMP001", role="employee")
    tool = ExportExcelTool(employee_scope)
    result = tool.execute({
        "period_start": "2025-01-01",
        "period_end": "2025-03-31",
        "report_type": "hours_report"
    })
    assert result.success == False
    assert "权限" in result.error
