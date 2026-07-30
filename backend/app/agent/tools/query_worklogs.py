from typing import Dict, Any, List
from .base import BaseTool, ToolResult
from ...data.data_loader import data_loader
from ...data.permission_filter import PermissionFilter, PermissionScope
from ...core import HoursAnalyzer, AnalysisConfig, PeriodConfig, EmployeeFilters


class QueryWorklogsTool(BaseTool):
    """
    工时投入查询工具
    当用户询问工时投入、工时分布、工时利用率、项目投入比例时使用。
    不用于任务查询或人员信息查询。
    """

    def __init__(self, permission_scope: PermissionScope):
        self.permission_scope = permission_scope
        self.pf = PermissionFilter(permission_scope)

    @property
    def name(self) -> str:
        return "query_worklogs"

    @property
    def description(self) -> str:
        return (
            "查询工时投入数据。当用户询问工时投入、工时分布、工时利用率、"
            "项目投入比例、加班情况、出勤统计时使用此工具。"
            "支持按部门、人员、项目、时间范围筛选。"
            "不用于任务查询或人员信息查询。"
            "不支持跨年度查询。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "dept": {"type": "string", "description": "部门名称，如'后端开发部'"},
                "person_name": {"type": "string", "description": "人员姓名"},
                "project_name": {"type": "string", "description": "项目名称"},
                "period_start": {"type": "string", "description": "开始日期，格式YYYY-MM-DD"},
                "period_end": {"type": "string", "description": "结束日期，格式YYYY-MM-DD"},
                "view_type": {
                    "type": "string",
                    "enum": ["summary", "detail", "project_breakdown"],
                    "description": "视图类型：summary=部门汇总，detail=人员明细，project_breakdown=项目拆分"
                }
            },
            "required": ["period_start", "period_end"]
        }

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return [
            {"dept": "后端开发部", "period_start": "2025-01-01", "period_end": "2025-03-31", "view_type": "summary"},
            {"person_name": "张三", "period_start": "2025-06-01", "period_end": "2025-06-30", "view_type": "detail"}
        ]

    @property
    def boundaries(self) -> List[str]:
        return ["不支持跨年度查询", "管理岗工时需人工调整后才准确", "数据来源为JIRA工时填报"]

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        try:
            data_loader.load_all()
            employees = self.pf.filter_employees(data_loader.employees)
            allowed_ids = self.pf.get_allowed_employee_ids(data_loader.employees)

            period = PeriodConfig(start=params["period_start"], end=params["period_end"])

            filter_kwargs = {}
            if params.get("dept"):
                filter_kwargs["depts"] = [params["dept"]]
            if params.get("person_name"):
                emp = data_loader.get_employee_by_name(params["person_name"])
                if not emp:
                    return ToolResult(success=False, error=f"未找到人员: {params['person_name']}")
                filter_kwargs["include_only"] = [emp["user_id"]]

            emp_filters = EmployeeFilters(**filter_kwargs) if filter_kwargs else EmployeeFilters()
            config = AnalysisConfig(period=period, filters=emp_filters)

            worklogs = self.pf.filter_worklogs(data_loader.worklogs, allowed_ids)
            analyzer = HoursAnalyzer(employees, worklogs, config)
            result = analyzer.analyze()

            view_type = params.get("view_type", "summary")
            if view_type == "summary":
                return ToolResult(success=True, data={"view_type": "summary", "summary": result["summary"], "meta": result["meta"]})
            elif view_type == "detail":
                return ToolResult(success=True, data={"view_type": "detail", "employee_detail": result["employee_detail"], "meta": result["meta"]})
            elif view_type == "project_breakdown":
                return ToolResult(success=True, data={"view_type": "project_breakdown", "project_summary": result["project_summary"], "meta": result["meta"]})
            else:
                return ToolResult(success=True, data=result)
        except Exception as e:
            return ToolResult(success=False, error=f"工时查询失败: {str(e)}")
