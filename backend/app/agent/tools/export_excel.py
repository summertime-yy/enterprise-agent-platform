from typing import Dict, Any, List, Optional
from .base import BaseTool, ToolResult
from ...data.data_loader import data_loader
from ...data.permission_filter import PermissionFilter, PermissionScope
from ...core import HoursAnalyzer, AnalysisConfig, PeriodConfig, EmployeeFilters
from ...core.excel_exporter import ExcelExporter
from ...services.performance.service import build_performance_report, enrich_with_depts
from ...services.performance.exporter import export_to_excel as _export_perf_excel
import base64
import os
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


_QUARTER_MONTHS = {
    "Q1": (1, 3),
    "Q2": (4, 6),
    "Q3": (7, 9),
    "Q4": (10, 12),
}


def _quarter_to_period(year: int, quarter: str) -> Optional[tuple]:
    q = quarter.upper() if quarter else ""
    if q not in _QUARTER_MONTHS:
        return None
    start_m, end_m = _QUARTER_MONTHS[q]
    start_d = f"{year}-{start_m:02d}-01"
    if end_m == 12:
        end_d = f"{year}-12-31"
    else:
        import calendar
        last_day = calendar.monthrange(year, end_m + 1)[1] if False else None
    import calendar as cal
    end_day = cal.monthrange(year, end_m)[1]
    end_d = f"{year}-{end_m:02d}-{end_day}"
    return start_d, end_d


def _write_simple_table(ws, headers: List[str], rows: List[List[Any]]):
    header_font = Font(bold=True, size=11, color="FFFFFF")
    header_fill = PatternFill(start_color="4B3FE3", end_color="4B3FE3", fill_type="solid")
    thin = Side(style='thin', color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal='center', vertical='center', wrap_text=True)

    for col_idx, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=col_idx, value=h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = center
        c.border = border

    for r_idx, row in enumerate(rows, 2):
        for c_idx, val in enumerate(row, 1):
            c = ws.cell(row=r_idx, column=c_idx, value=val)
            c.border = border
            c.alignment = Alignment(vertical='center', wrap_text=True)

    for col_idx in range(1, len(headers) + 1):
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = 18


class ExportExcelTool(BaseTool):
    """
    Excel导出工具
    支持导出工时、人员、任务、绩效考核四种数据。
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
            "导出Excel报表。支持导出工时报表、人员名单、任务清单、绩效考核表等Excel文件。"
            "通过 data_type 参数指定导出类型：worklogs=工时、employees=人员、tasks=任务、performance=绩效。"
            "管理员和部门负责人可导出，普通员工不可导出。"
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "data_type": {
                    "type": "string",
                    "enum": ["worklogs", "employees", "tasks", "performance"],
                    "description": "导出数据类型：worklogs=工时报表、employees=人员名单、tasks=任务清单、performance=绩效考核表"
                },
                "dept": {"type": "string", "description": "部门名称，如'后端开发部'，不填则导出所有可访问部门"},
                "period_start": {"type": "string", "description": "开始日期，格式YYYY-MM-DD（工时/任务类必填）"},
                "period_end": {"type": "string", "description": "结束日期，格式YYYY-MM-DD（工时/任务类必填）"},
                "year": {"type": "integer", "description": "年份，如2025（绩效考核类必填）"},
                "quarter": {"type": "string", "description": "季度，如Q1/Q2/Q3/Q4（绩效考核类必填）"},
                "sort_by": {
                    "type": "string",
                    "enum": ["dept_grade", "total"],
                    "description": "绩效表排序方式：dept_grade=按部门分组+部门内按评级A→B→C→D（默认），total=按总分K降序"
                },
                "report_type": {
                    "type": "string",
                    "enum": ["hours_report"],
                    "description": "[已废弃，改用data_type] 兼容旧版：工时报表类型"
                }
            },
            "required": ["data_type"]
        }

    @property
    def examples(self) -> List[Dict[str, Any]]:
        return [
            {"data_type": "worklogs", "dept": "后端开发部", "period_start": "2025-01-01", "period_end": "2025-03-31"},
            {"data_type": "performance", "year": 2025, "quarter": "Q1"},
            {"data_type": "performance", "year": 2025, "quarter": "Q2", "dept": "后端开发部"},
            {"data_type": "employees", "dept": "前端开发部"},
            {"data_type": "tasks", "period_start": "2025-04-01", "period_end": "2025-06-30"},
        ]

    @property
    def boundaries(self) -> List[str]:
        return [
            "管理员和部门负责人可导出",
            "普通员工不可导出",
            "数据范围受权限限制"
        ]

    def _normalize_data_type(self, params: Dict[str, Any]) -> str:
        dt = params.get("data_type")
        if dt:
            return dt
        if params.get("report_type") == "hours_report":
            return "worklogs"
        return "worklogs"

    def _ensure_period(self, params: Dict[str, Any], data_type: str):
        if data_type == "performance":
            year = params.get("year")
            quarter = params.get("quarter")
            if year and quarter:
                p = _quarter_to_period(int(year), str(quarter))
                if p:
                    return p[0], p[1]
            return None, None
        ps = params.get("period_start")
        pe = params.get("period_end")
        if ps and pe:
            return ps, pe
        if data_type in ("worklogs", "tasks") and params.get("year") and params.get("quarter"):
            p = _quarter_to_period(int(params["year"]), str(params["quarter"]))
            if p:
                return p[0], p[1]
        return None, None

    def _export_worklogs(self, params: Dict[str, Any], employees, allowed_ids, dept_name: Optional[str]) -> ToolResult:
        period_start, period_end = self._ensure_period(params, "worklogs")
        if not period_start or not period_end:
            return ToolResult(success=False, error="工时导出需要 period_start 和 period_end 参数")

        period = PeriodConfig(start=period_start, end=period_end)
        filter_kwargs = {}
        if dept_name:
            filter_kwargs["depts"] = [dept_name]
        emp_filters = EmployeeFilters(**filter_kwargs) if filter_kwargs else EmployeeFilters()
        config = AnalysisConfig(period=period, filters=emp_filters)

        worklogs = self.pf.filter_worklogs(data_loader.worklogs, allowed_ids)
        analyzer = HoursAnalyzer(employees, worklogs, config)
        result = analyzer.analyze()

        exporter = ExcelExporter()
        excel_bytes = exporter.export_hours_report(result, employees)

        filename = f"工时投入情况汇总_{period_start}_{period_end}.xlsx"
        return ToolResult(success=True, data={
            "filename": filename,
            "file_type": "xlsx",
            "file_size": len(excel_bytes),
            "file_content_base64": base64.b64encode(excel_bytes).decode('utf-8'),
            "data_type": "worklogs",
            "period": f"{period_start} ~ {period_end}"
        })

    def _export_employees(self, params: Dict[str, Any], employees, dept_name: Optional[str]) -> ToolResult:
        emp_list = []
        for uid, emp in employees.items():
            if dept_name and emp.get("dept_lv2") != dept_name and emp.get("dept_lv1") != dept_name:
                continue
            emp_list.append([
                emp.get("user_id", ""),
                emp.get("user_name", ""),
                emp.get("dept_lv1", ""),
                emp.get("dept_lv2", ""),
                emp.get("user_type_name", ""),
                emp.get("big_level", ""),
                emp.get("job_function", ""),
                emp.get("hire_date", ""),
            ])

        wb = Workbook()
        ws = wb.active
        ws.title = "人员名单"
        headers = ["工号", "姓名", "一级部门", "二级部门", "人员类型", "职级", "岗位序列", "入职日期"]
        _write_simple_table(ws, headers, emp_list)

        buf = BytesIO()
        wb.save(buf)
        excel_bytes = buf.getvalue()

        dept_tag = dept_name or "全公司"
        filename = f"人员名单_{dept_tag}.xlsx"
        return ToolResult(success=True, data={
            "filename": filename,
            "file_type": "xlsx",
            "file_size": len(excel_bytes),
            "file_content_base64": base64.b64encode(excel_bytes).decode('utf-8'),
            "data_type": "employees",
            "total": len(emp_list)
        })

    def _export_tasks(self, params: Dict[str, Any], allowed_ids, dept_name: Optional[str]) -> ToolResult:
        period_start, period_end = self._ensure_period(params, "tasks")

        all_tasks = self.pf.filter_tasks(data_loader.tasks, allowed_ids)
        filtered = []
        for t in all_tasks:
            if dept_name and t.get("project_name") != dept_name and t.get("assignee_dept") != dept_name:
                pass
            created = t.get("created", "")
            if period_start and period_end:
                if created and (created < period_start or created > period_end):
                    continue
            status = t.get("issuestatus_name") or t.get("status") or ""
            priority = t.get("priority_name") or t.get("priority") or ""
            filtered.append([
                t.get("issue_key", ""),
                (t.get("summary") or "")[:100],
                t.get("project_name", ""),
                t.get("assignee_name") or "",
                status,
                priority,
                created,
                t.get("duedate", ""),
                t.get("timespent_hours", 0),
            ])

        wb = Workbook()
        ws = wb.active
        ws.title = "任务清单"
        headers = ["任务编号", "标题", "项目", "负责人", "状态", "优先级", "创建日期", "截止日期", "已耗工时(h)"]
        _write_simple_table(ws, headers, filtered)

        buf = BytesIO()
        wb.save(buf)
        excel_bytes = buf.getvalue()

        period_tag = f"{period_start}_{period_end}" if period_start and period_end else "all"
        dept_tag = dept_name or "all"
        filename = f"任务清单_{dept_tag}_{period_tag}.xlsx"
        return ToolResult(success=True, data={
            "filename": filename,
            "file_type": "xlsx",
            "file_size": len(excel_bytes),
            "file_content_base64": base64.b64encode(excel_bytes).decode('utf-8'),
            "data_type": "tasks",
            "total": len(filtered)
        })

    def _export_performance(self, params: Dict[str, Any]) -> ToolResult:
        year = params.get("year")
        quarter = params.get("quarter")
        if not year or not quarter:
            return ToolResult(success=False, error="绩效导出需要 year 和 quarter 参数")
        year = int(year)
        quarter = str(quarter).upper()

        dept_lv1 = None
        dept_lv2 = None
        dept = params.get("dept")
        if dept:
            all_depts_lv1 = set()
            all_depts_lv2 = set()
            data_loader.load_all()
            for emp in data_loader.employees.values():
                if emp.get("dept_lv1"):
                    all_depts_lv1.add(emp["dept_lv1"])
                if emp.get("dept_lv2"):
                    all_depts_lv2.add(emp["dept_lv2"])
            if dept in all_depts_lv2:
                dept_lv2 = dept
            elif dept in all_depts_lv1:
                dept_lv1 = dept
            else:
                dept_lv2 = dept

        sort_by = params.get("sort_by") or "dept_grade"
        if sort_by not in ("dept_grade", "total"):
            sort_by = "dept_grade"

        rows = build_performance_report(year=year, quarter=quarter)
        if dept_lv1:
            rows = [r for r in rows if r.get("dept_lv1") == dept_lv1]
        if dept_lv2:
            rows = [r for r in rows if r.get("dept_lv2") == dept_lv2]

        if not rows:
            return ToolResult(success=False, error=f"未找到 {year}年{quarter} 的绩效数据")

        rows = enrich_with_depts(rows)

        out_path = _export_perf_excel(rows, year=year, quarter=quarter,
                                       dept_lv1=dept_lv1, dept_lv2=dept_lv2,
                                       sort_by=sort_by)
        try:
            with open(out_path, "rb") as f:
                excel_bytes = f.read()
        except Exception as e:
            return ToolResult(success=False, error=f"读取绩效文件失败: {str(e)}")

        dept_tag = dept_lv1 or dept_lv2 or "全公司"
        filename = f"绩效考核表_{year}{quarter}_{dept_tag}.xlsx"
        return ToolResult(success=True, data={
            "filename": filename,
            "file_type": "xlsx",
            "file_size": len(excel_bytes),
            "file_content_base64": base64.b64encode(excel_bytes).decode('utf-8'),
            "data_type": "performance",
            "total": len(rows)
        })

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        try:
            if not self.pf.can_export():
                return ToolResult(success=False, error="您没有导出数据的权限")

            data_loader.load_all()
            employees = self.pf.filter_employees(data_loader.employees)
            allowed_ids = self.pf.get_allowed_employee_ids(data_loader.employees)

            data_type = self._normalize_data_type(params)
            dept_name = params.get("dept")

            if data_type == "worklogs":
                return self._export_worklogs(params, employees, allowed_ids, dept_name)
            elif data_type == "employees":
                return self._export_employees(params, employees, dept_name)
            elif data_type == "tasks":
                return self._export_tasks(params, allowed_ids, dept_name)
            elif data_type == "performance":
                return self._export_performance(params)
            else:
                return ToolResult(success=False, error=f"不支持的导出类型: {data_type}")

        except Exception as e:
            import traceback
            traceback.print_exc()
            return ToolResult(success=False, error=f"Excel导出失败: {str(e)}")
