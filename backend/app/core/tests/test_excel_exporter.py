import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.core import AnalysisConfig, PeriodConfig, HoursAnalyzer
from app.core.excel_exporter import ExcelExporter
from app.data.data_loader import data_loader


@pytest.fixture
def setup_data():
    data_loader.load_all()
    return data_loader


def test_export_hours_report(setup_data):
    config = AnalysisConfig(period=PeriodConfig(start="2025-01-01", end="2025-03-31"))
    analyzer = HoursAnalyzer(setup_data.employees, setup_data.worklogs, config)
    result = analyzer.analyze()

    exporter = ExcelExporter()
    excel_bytes = exporter.export_hours_report(result, setup_data.employees)

    assert isinstance(excel_bytes, bytes)
    assert len(excel_bytes) > 0

    from openpyxl import load_workbook
    from io import BytesIO
    wb = load_workbook(BytesIO(excel_bytes))
    assert len(wb.sheetnames) == 4
    assert "项目线人员投入汇总" in wb.sheetnames
    assert "部门工时汇总" in wb.sheetnames
    assert "个人工时明细" in wb.sheetnames
    assert "项目投入汇总" in wb.sheetnames


def test_export_has_correct_headers(setup_data):
    config = AnalysisConfig(period=PeriodConfig(start="2025-01-01", end="2025-03-31"))
    analyzer = HoursAnalyzer(setup_data.employees, setup_data.worklogs, config)
    result = analyzer.analyze()

    exporter = ExcelExporter()
    excel_bytes = exporter.export_hours_report(result, setup_data.employees)

    from openpyxl import load_workbook
    from io import BytesIO
    wb = load_workbook(BytesIO(excel_bytes))
    ws = wb["个人工时明细"]
    headers = [ws.cell(row=1, column=c).value for c in range(1, 8)]
    assert "姓名" in headers
    assert "总工时(h)" in headers
    assert "利用率" in headers
