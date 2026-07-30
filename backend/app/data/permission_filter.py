from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass
class PermissionScope:
    """权限范围定义"""
    user_id: str
    role: str  # admin / leader / employee
    dept_lv2: Optional[str] = None
    username: str = ""

    @property
    def can_view_all(self) -> bool:
        return self.role == "admin"

    @property
    def is_leader(self) -> bool:
        return self.role == "leader"

    @property
    def is_employee(self) -> bool:
        return self.role == "employee"


class PermissionFilter:
    """根据角色过滤数据 — 数据层第二道防线"""

    def __init__(self, scope: PermissionScope):
        self.scope = scope

    def filter_employees(self, employees: Dict[str, Dict]) -> Dict[str, Dict]:
        """过滤员工数据"""
        if self.scope.can_view_all:
            return employees

        if self.scope.is_leader and self.scope.dept_lv2:
            # 部门负责人：只能看本部门
            return {
                eid: emp for eid, emp in employees.items()
                if emp.get("dept_lv2") == self.scope.dept_lv2
            }

        if self.scope.is_employee:
            # 普通员工：只能看自己
            return {
                eid: emp for eid, emp in employees.items()
                if eid == self.scope.user_id
            }

        return {}

    def filter_worklogs(self, worklogs: List[Dict], allowed_employee_ids: set) -> List[Dict]:
        """过滤工时记录"""
        if self.scope.can_view_all:
            return worklogs
        return [wl for wl in worklogs if wl.get("author_id") in allowed_employee_ids]

    def filter_tasks(self, tasks: List[Dict], allowed_employee_ids: set) -> List[Dict]:
        """过滤任务数据"""
        if self.scope.can_view_all:
            return tasks
        return [t for t in tasks if t.get("assignee_id") in allowed_employee_ids]

    def get_allowed_employee_ids(self, employees: Dict[str, Dict]) -> set:
        """获取允许访问的员工ID集合"""
        filtered = self.filter_employees(employees)
        return set(filtered.keys())

    def can_export(self) -> bool:
        """是否可以导出数据"""
        return self.scope.role in ["admin", "leader"]
