from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from typing import Dict, Any
from io import BytesIO


class ExcelExporter:
    """Excel导出引擎 - 生成工时投入情况汇总表"""

    def __init__(self):
        self.header_font_white = Font(bold=True, size=11, color="FFFFFF")
        self.header_fill = PatternFill(start_color="4B3FE3", end_color="4B3FE3", fill_type="solid")
        self.thin_border = Border(
            left=Side(style='thin'), right=Side(style='thin'),
            top=Side(style='thin'), bottom=Side(style='thin')
        )
        self.center_align = Alignment(horizontal='center', vertical='center', wrap_text=True)

    def export_hours_report(self, analysis_result: Dict[str, Any], employees_data: Dict[str, Dict]) -> bytes:
        """
        导出工时投入情况汇总Excel，包含4个Sheet：
        1. 项目线人员投入汇总（主表）
        2. 部门工时汇总
        3. 个人工时明细
        4. 项目投入汇总
        """
        wb = Workbook()

        ws1 = wb.active
        ws1.title = "项目线人员投入汇总"
        self._write_project_allocation_sheet(ws1, analysis_result, employees_data)

        ws2 = wb.create_sheet("部门工时汇总")
        self._write_dept_summary_sheet(ws2, analysis_result)

        ws3 = wb.create_sheet("个人工时明细")
        self._write_employee_detail_sheet(ws3, analysis_result)

        ws4 = wb.create_sheet("项目投入汇总")
        self._write_project_summary_sheet(ws4, analysis_result)

        output = BytesIO()
        wb.save(output)
        output.seek(0)
        return output.getvalue()

    def _write_headers(self, ws, headers, row=1):
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = self.header_font_white
            cell.fill = self.header_fill
            cell.alignment = self.center_align
            cell.border = self.thin_border

    def _write_project_allocation_sheet(self, ws, result, employees_data):
        all_projects = [p["project"] for p in result["project_summary"]["projects"]]
        base_headers = ["序号", "姓名", "工号", "部门", "岗位序列", "职级", "人员类型", "部门经理"]
        project_headers = all_projects
        tail_headers = ["合计", "出勤天数", "标准工时", "实际工时", "出勤率"]
        headers = base_headers + project_headers + tail_headers
        self._write_headers(ws, headers)

        # 收集所有员工数据
        all_employees = []
        for dept, emps in result["employee_detail"].items():
            for emp in emps:
                all_employees.append(emp)

        row = 2
        for idx, emp in enumerate(all_employees, 1):
            emp_info = employees_data.get(emp["user_id"], {})
            col = 1

            # 基础信息
            ws.cell(row=row, column=col, value=idx).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp.get("user_name", "")).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp.get("user_id", "")).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp_info.get("dept_lv2", "")).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp_info.get("job_function", "")).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp.get("big_level", "")).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp.get("user_type_name", "")).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp_info.get("dept_manager", "")).border = self.thin_border
            col += 1

            # 各项目工时
            total_hours = emp.get("total_hours", 0)
            by_project = emp.get("by_project", {})
            for proj in all_projects:
                hours = by_project.get(proj, 0)
                cell = ws.cell(row=row, column=col, value=round(hours, 1))
                cell.border = self.thin_border
                cell.alignment = self.center_align
                col += 1

            # 合计等
            ws.cell(row=row, column=col, value=round(total_hours, 1)).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=emp.get("work_days", 0)).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=result["meta"]["standard_hours"]).border = self.thin_border
            col += 1
            ws.cell(row=row, column=col, value=round(total_hours, 1)).border = self.thin_border
            col += 1
            utilization = emp.get("utilization_rate", 0)
            ws.cell(row=row, column=col, value=f"{utilization}%").border = self.thin_border

            row += 1

        # 自动调整列宽
        for col_idx in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = 12

    def _write_dept_summary_sheet(self, ws, result):
        headers = ["部门", "人数", "总工时(h)", "人均工时(h)", "利用率"]
        self._write_headers(ws, headers)

        row = 2
        for dept_data in result["summary"]["departments"]:
            ws.cell(row=row, column=1, value=dept_data["dept"]).border = self.thin_border
            ws.cell(row=row, column=2, value=dept_data["count"]).border = self.thin_border
            ws.cell(row=row, column=3, value=dept_data["total_hours"]).border = self.thin_border
            ws.cell(row=row, column=4, value=dept_data["avg_hours"]).border = self.thin_border
            ws.cell(row=row, column=5, value=f"{dept_data['utilization_rate']}%").border = self.thin_border
            row += 1

        # 合计行
        summary = result["summary"]
        ws.cell(row=row, column=1, value="合计").border = self.thin_border
        ws.cell(row=row, column=1).font = Font(bold=True)
        ws.cell(row=row, column=2, value=summary["grand_count"]).border = self.thin_border
        ws.cell(row=row, column=3, value=summary["grand_total"]).border = self.thin_border
        avg = round(summary["grand_total"] / summary["grand_count"], 1) if summary["grand_count"] > 0 else 0
        ws.cell(row=row, column=4, value=avg).border = self.thin_border
        ws.cell(row=row, column=5, value=f"{summary['grand_avg_utilization']}%").border = self.thin_border

        for col_idx in range(1, 6):
            ws.column_dimensions[get_column_letter(col_idx)].width = 15

    def _write_employee_detail_sheet(self, ws, result):
        headers = ["部门", "姓名", "总工时(h)", "工时记录数", "工作天数", "日均工时(h)", "利用率"]
        self._write_headers(ws, headers)

        row = 2
        for dept, emps in result["employee_detail"].items():
            for emp in emps:
                ws.cell(row=row, column=1, value=dept).border = self.thin_border
                ws.cell(row=row, column=2, value=emp["user_name"]).border = self.thin_border
                ws.cell(row=row, column=3, value=round(emp["total_hours"], 1)).border = self.thin_border
                ws.cell(row=row, column=4, value=emp["records"]).border = self.thin_border
                ws.cell(row=row, column=5, value=emp["work_days"]).border = self.thin_border
                ws.cell(row=row, column=6, value=emp["avg_daily_hours"]).border = self.thin_border
                ws.cell(row=row, column=7, value=f"{emp['utilization_rate']}%").border = self.thin_border
                row += 1

        for col_idx in range(1, 8):
            ws.column_dimensions[get_column_letter(col_idx)].width = 15

    def _write_project_summary_sheet(self, ws, result):
        headers = ["项目名称", "总工时(h)", "占比"]
        self._write_headers(ws, headers)

        row = 2
        for proj in result["project_summary"]["projects"]:
            ws.cell(row=row, column=1, value=proj["project"]).border = self.thin_border
            ws.cell(row=row, column=2, value=proj["total_hours"]).border = self.thin_border
            ws.cell(row=row, column=3, value=f"{proj['percentage']}%").border = self.thin_border
            row += 1

        # 合计行
        grand = result["project_summary"]["grand_total"]
        ws.cell(row=row, column=1, value="合计").border = self.thin_border
        ws.cell(row=row, column=1).font = Font(bold=True)
        ws.cell(row=row, column=2, value=grand).border = self.thin_border
        ws.cell(row=row, column=3, value="100%").border = self.thin_border

        for col_idx in range(1, 4):
            ws.column_dimensions[get_column_letter(col_idx)].width = 30 if col_idx == 1 else 15
