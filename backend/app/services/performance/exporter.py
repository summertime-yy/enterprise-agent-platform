"""绩效报表Excel导出（v0.3 增加部门列+按部门评级排序）。

红线：G/I/K/M 四列全部是=开头的Excel公式字符串，不是硬编码值。
G=C*D*E*0.8*0.7 ... 公式列随部门列插入整体右移
Excel列映射：
A:seq B:name C:dept D:task_base E:difficulty F:quality
G:base(=C*D*E*0.8 → =100*E*F*0.8) H:extra I:task(=(G+H)*0.7 → =(G+H)*0.7)
J:avg_hours K:hours(=MAX(0,(J-8)*3+15)) L:total(=I+K → =I+K)
M:grade N:evaluation
"""
import os
import hashlib
from pathlib import Path
from typing import List, Optional, Dict, Any
import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill

from .schema import PerfReportRow


GRADE_ORDER = {"S": 0, "A": 1, "B": 2, "C": 3, "D": 4, "E": 5}


def _safe_dir() -> Path:
    out_dir = Path(__file__).parent.parent.parent.parent / "data" / "generated_reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def _hash6(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:6]


def _sort_rows(rows: List[Dict[str, Any]], sort_by: str = "dept_grade") -> List[Dict[str, Any]]:
    """对绩效行排序。

    sort_by:
      - "dept_grade": 按部门(升序) + 部门内按评级(S→D) + 同评级按总分K(降序)
      - "total": 按总分K降序（旧行为）
    """
    if sort_by == "total":
        return sorted(rows, key=lambda r: r.get("total_score", 0), reverse=True)

    # 默认: dept_grade
    def _sort_key(r):
        dept = r.get("dept_lv2") or r.get("dept_lv1") or r.get("dept") or ""
        grade = r.get("grade", "B")
        grade_idx = GRADE_ORDER.get(grade, 99)
        total = r.get("total_score", 0)
        return (dept, grade_idx, -total)

    return sorted(rows, key=_sort_key)


def export_to_excel(
    rows: List[PerfReportRow],
    year: int,
    quarter: str,
    dept_lv1: Optional[str] = None,
    dept_lv2: Optional[str] = None,
    sort_by: str = "dept_grade",
) -> str:
    """导出生成xlsx。返回绝对路径。

    排序规则（sort_by）：
      - "dept_grade": 按部门分组 + 部门内按评级A→B→C→D + 同评级按总分降序（默认）
      - "total": 按总分K降序

    红线：公式列全部是=开头字符串：
      G3 = "=100*E3*F3*0.8"   (基础任务分 = 任务基数*难度*完成度*0.8)
      I3 = "=(G3+H3)*0.7"     (任务分 = (基础+额外)*0.7)
      K3 = "=MAX(0,(J3-8)*3+15)"  (工时分)
      L3 = "=I3+K3"           (总分 = 任务分 + 工时分)
    """
    out_dir = _safe_dir()
    dept_tag = dept_lv1 or dept_lv2 or "all"
    dept_safe = dept_tag.replace("/", "_").replace("\\", "_")
    stamp = f"{year}{quarter}_{dept_safe}"
    h6 = _hash6(f"{stamp}_{len(rows)}_{sort_by}")
    filename = f"performance_{stamp}_{h6}.xlsx"
    out_path = out_dir / filename

    wb = openpyxl.Workbook(write_only=False)
    ws = wb.active
    ws.title = f"{year}{quarter}绩效"

    thin = Side(border_style="thin", color="BBBBBB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_font = Font(bold=True)
    header_fill = PatternFill("solid", fgColor="DDEBF7")
    dept_fill = PatternFill("solid", fgColor="FFF2CC")

    # 排序
    sorted_rows = _sort_rows(rows, sort_by=sort_by)

    # 重新编号
    for idx, r in enumerate(sorted_rows, start=1):
        r["seq"] = idx

    headers = [
        ("A", "序号"),
        ("B", "姓名"),
        ("C", "部门"),
        ("D", "任务基数D(固定100)"),
        ("E", "难度系数E"),
        ("F", "完成度系数F"),
        ("G", "基础任务分G"),
        ("H", "额外任务分H"),
        ("I", "任务分I"),
        ("J", "季度日均工时J"),
        ("K", "工时分K"),
        ("L", "总分L"),
        ("M", "评级M"),
        ("N", "评价N"),
    ]
    for col, title in headers:
        cell = ws[f"{col}2"]
        cell.value = title
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
        cell.border = border

    float_cols = {"D", "E", "F", "G", "H", "I", "J", "K", "L"}
    center_cols = {"A", "B", "C", "M"}

    last_dept = None
    for i, row in enumerate(sorted_rows, start=3):
        r = row
        dept_name = r.get("dept_lv2") or r.get("dept_lv1") or r.get("dept") or ""
        ws[f"A{i}"] = r["seq"]
        ws[f"B{i}"] = r["name"]
        ws[f"C{i}"] = dept_name
        ws[f"D{i}"] = 100
        ws[f"E{i}"] = r["difficulty_coef"]
        ws[f"F{i}"] = r["quality_efficiency_coef"]
        ws[f"G{i}"] = f"=100*E{i}*F{i}*0.8"
        ws[f"H{i}"] = r["extra_task_score"]
        ws[f"I{i}"] = f"=(G{i}+H{i})*0.7"
        ws[f"J{i}"] = r["quarterly_avg_work_hours"]
        ws[f"K{i}"] = f"=MAX(0,(J{i}-8)*3+15)"
        ws[f"L{i}"] = f"=I{i}+K{i}"
        ws[f"M{i}"] = r["grade"]
        ws[f"N{i}"] = r["evaluation"]

        # 部门分组高亮：每个部门第一行的部门单元格加底色
        row_dept_fill = dept_fill if dept_name != last_dept else None
        last_dept = dept_name

        for col_letter in "ABCDEFGHIJKLMN":
            c = ws[f"{col_letter}{i}"]
            c.border = border
            if col_letter in center_cols:
                c.alignment = Alignment(horizontal="center")
            if col_letter in float_cols:
                c.number_format = '0.00'
            if col_letter == "C" and row_dept_fill:
                c.fill = row_dept_fill

    widths = {
        "A": 6, "B": 12, "C": 16, "D": 14, "E": 12, "F": 14,
        "G": 14, "H": 14, "I": 12, "J": 16, "K": 12, "L": 12,
        "M": 8, "N": 32
    }
    for col_letter, w in widths.items():
        ws.column_dimensions[col_letter].width = w

    # 冻结表头
    ws.freeze_panes = "A3"

    wb.save(str(out_path))
    return str(out_path.resolve())
