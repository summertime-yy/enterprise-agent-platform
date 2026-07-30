import csv
from typing import Dict, List, Any
from pathlib import Path


class DataLoader:
    """从CSV加载三表数据到内存"""

    def __init__(self, data_dir: str = None):
        if data_dir is None:
            data_dir = str(Path(__file__).parent.parent.parent / "data")
        self.data_dir = data_dir
        self._employees: Dict[str, Dict] = {}
        self._tasks: List[Dict] = []
        self._worklogs: List[Dict] = []
        self._loaded = False

    def load_all(self):
        if self._loaded:
            return
        self._load_employees()
        self._load_tasks()
        self._load_worklogs()
        self._loaded = True

    def _load_employees(self):
        with open(f"{self.data_dir}/employees.csv", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                self._employees[row["user_id"]] = row

    def _load_tasks(self):
        with open(f"{self.data_dir}/jira_tasks.csv", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                self._tasks.append(row)

    def _load_worklogs(self):
        with open(f"{self.data_dir}/worklogs.csv", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                self._worklogs.append(row)

    @property
    def employees(self) -> Dict[str, Dict]:
        self.load_all()
        return self._employees

    @property
    def tasks(self) -> List[Dict]:
        self.load_all()
        return self._tasks

    @property
    def worklogs(self) -> List[Dict]:
        self.load_all()
        return self._worklogs

    def get_dept_list(self) -> List[str]:
        """获取所有部门列表"""
        self.load_all()
        return sorted(set(e["dept_lv2"] for e in self._employees.values()))

    def get_employee_by_name(self, name: str) -> Dict:
        """按姓名查找员工"""
        self.load_all()
        for e in self._employees.values():
            if e["user_name"] == name:
                return e
        return None


# 全局单例
data_loader = DataLoader()
