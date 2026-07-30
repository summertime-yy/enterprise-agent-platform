from typing import Dict, Any, List
from .base import BaseTool, ToolResult
from ...data.data_loader import data_loader
from ...data.permission_filter import PermissionFilter, PermissionScope
from ...core import HoursAnalyzer, AnalysisConfig, PeriodConfig, EmployeeFilters
from ...core.excel_exporter import ExcelExporter
import base64


class ExportExcelTool(BaseTool):
    """
    Excel导出工具
    当用户需要导出工时报表、人员数据、任务数据时使用。
    管理员和部门负责人可导出，普通员工不可导出。
    """

    def __init__(self, permission_scope: PermissionScope):
        self.permission_scope = permission_scope
        self.pf = PermissionFilter(permission_scope)

    @property
    def name(self) -> str:
        return "export_excel"

    @property
    def description(self) -> str:
        return (
            "导出Excel报表。当用户需要导出工时投入情况汇总表、"
            "部门工时统计、人员明细等Excel文件时使用此工具。"
            "支持按部门、时间范围筛选。"
            "管理员和部门负责人可导出，普通员工不可导出。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "dept": {"type": "string", "description": "部门名称，如'后端开发部'，不填则导出所有可访问部门"},
                "period_start": {"type": "string", "description": "开始日期，格式YYYY-MM-DD"},
                "period_end": {"type": "string", "description": "结束日期，格式YYYY-MM-DD"},
                "report_type": {
                    "type": "string",
                    "enum": ["hours_report"],
                    "description": "报表类型：hours_report=工时投入情况汇总表"
                }
            },
            "required": ["period_start", "period_end"]
        }

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return [
            {"dept": "后端开发部", "period_start": "2025-01-01", "period_end": "2025-03-31", "report_type": "hours_report"},
            {"period_start": "2025-06-01", "period_end": "2025-06-30", "report_type": "hours_report"}
        ]

    @property
    def boundaries(self) -> List[str]:
        return [
            "管理员和部门负责人可导出",
            "普通员工不可导出",
            "数据范围受权限限制"
        ]

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        try:
            # 权限检查
            if not self.pf.can_export():
                return ToolResult(success=False, error="您没有导出数据的权限")

            data_loader.load_all()
            employees = self.pf.filter_employees(data_loader.employees)
            allowed_ids = self.pf.get_allowed_employee_ids(data_loader.employees)

            period = PeriodConfig(start=params["period_start"], end=params["period_end"])

            filter_kwargs = {}
            if params.get("dept"):
                filter_kwargs["depts"] = [params["dept"]]

            emp_filters = EmployeeFilters(**filter_kwargs) if filter_kwargs else EmployeeFilters()
            config = AnalysisConfig(period=period, filters=emp_filters)

            worklogs = self.pf.filter_worklogs(data_loader.worklogs, allowed_ids)
            analyzer = HoursAnalyzer(employees, worklogs, config)
            result = analyzer.analyze()

            exporter = ExcelExporter()
            excel_bytes = exporter.export_hours_report(result, employees)

            # base64编码返回
            excel_base64 = base64.b64encode(excel_bytes).decode('utf-8')

            return ToolResult(success=True, data={
                "filename": f"工时投入情况汇总_{params['period_start']}_{params['period_end']}.xlsx",
                "file_type": "xlsx",
                "file_size": len(excel_bytes),
                "file_content_base64": excel_base64,
                "report_type": params.get("report_type", "hours_report"),
                "period": f"{params['period_start']} ~ {params['period_end']}"
            })

        except Exception as e:
            return ToolResult(success=False, error=f"Excel导出失败: {str(e)}")
