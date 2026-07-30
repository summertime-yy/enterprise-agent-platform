from typing import Dict, Any, List
from .base import BaseTool, ToolResult
from ...data.data_loader import data_loader
from ...data.permission_filter import PermissionFilter, PermissionScope


class QueryEmployeesTool(BaseTool):
    """
    人员信息查询工具
    当用户询问人员信息、部门人员、职级分布、人员类型等时使用。
    不用于工时查询或任务查询。
    """

    def __init__(self, permission_scope: PermissionScope):
        self.permission_scope = permission_scope
        self.pf = PermissionFilter(permission_scope)

    @property
    def name(self) -> str:
        return "query_employees"

    @property
    def description(self) -> str:
        return (
            "查询人员信息。当用户询问人员信息、部门人员列表、职级分布、"
            "人员类型统计、岗位序列分布时使用此工具。"
            "支持按部门、职级、人员类型筛选。"
            "不用于工时查询或任务查询。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "dept": {"type": "string", "description": "部门名称，如'后端开发部'"},
                "user_type": {"type": "string", "description": "人员类型，如'正式员工'、'实习生'"},
                "big_level": {"type": "string", "description": "职级，如'P6'、'M2'"},
                "view_type": {
                    "type": "string",
                    "enum": ["list", "detail", "count"],
                    "description": "视图类型：list=列表，detail=详情，count=统计"
                }
            },
            "required": []
        }

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return [
            {"dept": "后端开发部", "view_type": "list"},
            {"user_type": "实习生", "view_type": "count"}
        ]

    @property
    def boundaries(self) -> List[str]:
        return ["不包含薪资等敏感信息", "数据来源于员工主数据"]

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        try:
            data_loader.load_all()
            employees = self.pf.filter_employees(data_loader.employees)

            # 应用筛选
            filtered = {}
            for eid, emp in employees.items():
                if params.get("dept") and emp.get("dept_lv2") != params["dept"]:
                    continue
                if params.get("user_type") and emp.get("user_type_name") != params["user_type"]:
                    continue
                if params.get("big_level") and emp.get("big_level") != params["big_level"]:
                    continue
                filtered[eid] = emp

            view_type = params.get("view_type", "list")

            if view_type == "count":
                # 按维度统计
                by_dept = {}
                by_type = {}
                by_level = {}
                for emp in filtered.values():
                    dept = emp.get("dept_lv2", "未知")
                    by_dept[dept] = by_dept.get(dept, 0) + 1
                    utype = emp.get("user_type_name", "未知")
                    by_type[utype] = by_type.get(utype, 0) + 1
                    level = emp.get("big_level", "未知")
                    by_level[level] = by_level.get(level, 0) + 1
                return ToolResult(success=True, data={
                    "view_type": "count",
                    "total": len(filtered),
                    "by_dept": by_dept,
                    "by_user_type": by_type,
                    "by_level": by_level
                })

            elif view_type == "detail":
                # 返回详情列表
                emp_list = []
                for eid, emp in filtered.items():
                    emp_list.append({
                        "user_id": emp.get("user_id"),
                        "user_name": emp.get("user_name"),
                        "dept_lv2": emp.get("dept_lv2"),
                        "user_type_name": emp.get("user_type_name"),
                        "big_level": emp.get("big_level"),
                        "job_function": emp.get("job_function"),
                        "is_leader": emp.get("is_leader"),
                    })
                return ToolResult(success=True, data={
                    "view_type": "detail",
                    "employees": sorted(emp_list, key=lambda x: x.get("dept_lv2", ""))
                })

            else:  # list
                emp_list = []
                for eid, emp in filtered.items():
                    emp_list.append({
                        "user_id": emp.get("user_id"),
                        "user_name": emp.get("user_name"),
                        "dept_lv2": emp.get("dept_lv2"),
                        "user_type_name": emp.get("user_type_name"),
                        "big_level": emp.get("big_level"),
                    })
                return ToolResult(success=True, data={
                    "view_type": "list",
                    "total": len(emp_list),
                    "employees": sorted(emp_list, key=lambda x: x.get("dept_lv2", ""))
                })

        except Exception as e:
            return ToolResult(success=False, error=f"人员查询失败: {str(e)}")
