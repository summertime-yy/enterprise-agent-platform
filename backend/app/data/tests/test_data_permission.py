import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.data.data_loader import data_loader
from app.data.permission_filter import PermissionFilter, PermissionScope


@pytest.fixture
def loader():
    data_loader.load_all()
    return data_loader


def test_admin_can_see_all(loader):
    scope = PermissionScope(user_id="EMP001", role="admin", dept_lv2="后端开发部")
    pf = PermissionFilter(scope)
    filtered = pf.filter_employees(loader.employees)
    assert len(filtered) == len(loader.employees)


def test_leader_sees_own_dept(loader):
    scope = PermissionScope(user_id="EMP001", role="leader", dept_lv2="后端开发部")
    pf = PermissionFilter(scope)
    filtered = pf.filter_employees(loader.employees)
    # 所有返回的都应该是后端开发部
    for emp in filtered.values():
        assert emp["dept_lv2"] == "后端开发部"
    # 数量应该少于全部人数
    assert len(filtered) < len(loader.employees)


def test_employee_sees_only_self(loader):
    scope = PermissionScope(user_id="EMP001", role="employee")
    pf = PermissionFilter(scope)
    filtered = pf.filter_employees(loader.employees)
    assert len(filtered) == 1
    assert "EMP001" in filtered


def test_worklog_filter_employee(loader):
    scope = PermissionScope(user_id="EMP001", role="employee")
    pf = PermissionFilter(scope)
    allowed = pf.get_allowed_employee_ids(loader.employees)
    filtered = pf.filter_worklogs(loader.worklogs, allowed)
    for wl in filtered:
        assert wl["author_id"] == "EMP001"


def test_can_export_admin(loader):
    admin_scope = PermissionScope(user_id="EMP001", role="admin")
    assert PermissionFilter(admin_scope).can_export() == True
    employee_scope = PermissionScope(user_id="EMP002", role="employee")
    assert PermissionFilter(employee_scope).can_export() == False
