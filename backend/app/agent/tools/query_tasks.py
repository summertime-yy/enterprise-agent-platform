from typing import Dict, Any, List
from .base import BaseTool, ToolResult
from ...data.data_loader import data_loader
from ...data.permission_filter import PermissionFilter, PermissionScope


class QueryTasksTool(BaseTool):
    """
    任务数据查询工具
    当用户询问JIRA任务、任务状态、任务分布、项目任务时使用。
    不用于工时查询或人员信息查询。
    """

    def __init__(self, permission_scope: PermissionScope):
        self.permission_scope = permission_scope
        self.pf = PermissionFilter(permission_scope)

    @property
    def name(self) -> str:
        return "query_tasks"

    @property
    def description(self) -> str:
        return (
            "查询JIRA任务数据。当用户询问任务状态、任务分布、项目任务数量、"
            "负责人任务、待办任务时使用此工具。"
            "支持按项目、状态、负责人筛选。"
            "不用于工时查询或人员信息查询。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "project_name": {"type": "string", "description": "项目名称"},
                "status": {"type": "string", "description": "任务状态，如'Done'、'In Progress'"},
                "assignee_name": {"type": "string", "description": "负责人姓名"},
                "priority": {"type": "string", "description": "优先级，如'High'、'Medium'"},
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
            {"project_name": "项目A", "status": "In Progress", "view_type": "count"},
            {"assignee_name": "张三", "view_type": "list"}
        ]

    @property
    def boundaries(self) -> List[str]:
        return ["数据来源于JIRA系统", "仅展示权限范围内的任务"]

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        try:
            data_loader.load_all()
            employees = self.pf.filter_employees(data_loader.employees)
            allowed_ids = self.pf.get_allowed_employee_ids(data_loader.employees)
            tasks = self.pf.filter_tasks(data_loader.tasks, allowed_ids)

            def _norm(t: Dict[str, Any]) -> Dict[str, Any]:
                t = dict(t)
                t.setdefault("status", t.get("issuestatus_name") or "未知")
                t.setdefault("key", t.get("issue_key") or "")
                t.setdefault("priority", t.get("priority_name") or t.get("priority") or "未知")
                return t

            filtered: List[Dict[str, Any]] = []
            for raw in tasks:
                task = _norm(raw)
                if params.get("project_name") and task.get("project_name") != params["project_name"]:
                    continue
                if params.get("status"):
                    s = task.get("status", "")
                    if s != params["status"]:
                        continue
                if params.get("priority"):
                    p = task.get("priority", "")
                    if p != params["priority"]:
                        continue
                if params.get("assignee_name"):
                    assignee_id = task.get("assignee_id", "")
                    emp = employees.get(assignee_id, {})
                    if emp.get("user_name") != params["assignee_name"]:
                        continue
                filtered.append(task)

            view_type = params.get("view_type", "count")

            if view_type == "count":
                by_status: Dict[str, int] = {}
                by_project: Dict[str, int] = {}
                by_priority: Dict[str, int] = {}
                for task in filtered:
                    status = task.get("status") or "未知"
                    by_status[status] = by_status.get(status, 0) + 1
                    proj = task.get("project_name") or "未知"
                    by_project[proj] = by_project.get(proj, 0) + 1
                    prio = task.get("priority") or "未知"
                    by_priority[prio] = by_priority.get(prio, 0) + 1
                return ToolResult(success=True, data={
                    "view_type": "count",
                    "total": len(filtered),
                    "by_status": by_status,
                    "by_project": by_project,
                    "by_priority": by_priority
                })

            elif view_type == "detail":
                task_list = []
                for task in filtered[:100]:
                    assignee_name = task.get("assignee_name", "")
                    if not assignee_name:
                        assignee_id = task.get("assignee_id", "")
                        if assignee_id in employees:
                            assignee_name = employees[assignee_id].get("user_name", "")
                    task_list.append({
                        "key": task.get("key"),
                        "summary": task.get("summary"),
                        "status": task.get("status"),
                        "priority": task.get("priority"),
                        "project_name": task.get("project_name"),
                        "assignee_name": assignee_name,
                        "created": task.get("created"),
                    })
                return ToolResult(success=True, data={
                    "view_type": "detail",
                    "total": len(filtered),
                    "tasks": task_list
                })

            else:
                task_list = []
                for task in filtered[:100]:
                    task_list.append({
                        "key": task.get("key"),
                        "summary": (task.get("summary") or "")[:200],
                        "status": task.get("status"),
                        "priority": task.get("priority"),
                        "project_name": task.get("project_name"),
                        "assignee_name": task.get("assignee_name") or "",
                    })
                return ToolResult(success=True, data={
                    "view_type": "list",
                    "total": len(filtered),
                    "tasks": task_list
                })

        except Exception as e:
            return ToolResult(success=False, error=f"任务查询失败: {str(e)}")
