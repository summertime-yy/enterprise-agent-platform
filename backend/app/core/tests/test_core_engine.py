import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.core import AnalysisConfig, PeriodConfig, HoursAnalyzer
from app.data.data_loader import data_loader


@pytest.fixture
def setup_data():
    data_loader.load_all()
    return data_loader


def test_hours_analysis_basic(setup_data):
    config = AnalysisConfig(
        period=PeriodConfig(start="2025-01-01", end="2025-03-31")
    )
    analyzer = HoursAnalyzer(setup_data.employees, setup_data.worklogs, config)
    result = analyzer.analyze()

    assert "summary" in result
    assert "employee_detail" in result
    assert "project_summary" in result
    assert "meta" in result
    assert result["meta"]["total_employees"] > 0
    assert result["meta"]["total_worklogs"] > 0
    assert len(result["summary"]["departments"]) > 0


def test_hours_analysis_by_dept(setup_data):
    config = AnalysisConfig.for_dept_hours("后端开发部")
    analyzer = HoursAnalyzer(setup_data.employees, setup_data.worklogs, config)
    result = analyzer.analyze()

    assert len(result["summary"]["departments"]) == 1
    assert result["summary"]["departments"][0]["dept"] == "后端开发部"


def test_hours_analysis_exclude_interns(setup_data):
    from app.core.analysis_config import EmployeeFilters
    config = AnalysisConfig(
        period=PeriodConfig(start="2025-01-01", end="2025-03-31"),
        filters=EmployeeFilters(exclude_interns=True)
    )
    analyzer = HoursAnalyzer(setup_data.employees, setup_data.worklogs, config)
    result = analyzer.analyze()

    # 验证没有实习生
    for dept, emps in result["employee_detail"].items():
        for emp in emps:
            assert emp["user_type_name"] != "实习生"
