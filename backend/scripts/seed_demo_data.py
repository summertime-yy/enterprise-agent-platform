#!/usr/bin/env python3
import argparse
import csv
import random
import os
import subprocess
import sys
from datetime import date, timedelta, datetime
from pathlib import Path
from faker import Faker

DEPARTMENTS = [
    "前端开发部",
    "后端开发部",
    "算法研究部",
    "系统架构部",
    "质量保障部",
]
DEPT_LV1 = "研发事业群"
FIXED_NAMES = {
    0: "黄芳",
    2: "傅鑫",
}
FIXED_DEPT = {
    0: "后端开发部",
}
LEVEL_MAP = {
    "L1": ("初级", "P", "1"),
    "L2": ("中级", "P", "2"),
    "L3": ("高级", "P", "3"),
    "L4": ("专家", "P", "4"),
    "L5": ("资深专家", "P", "5"),
}
ISSUE_TYPES = [
    ("10001", "任务"),
    ("10002", "缺陷"),
    ("10003", "需求"),
]
PRIORITIES = [
    ("1", "紧急"),
    ("2", "高"),
    ("3", "中"),
    ("4", "低"),
]
STATUSES = [
    ("10001", "待办"),
    ("10002", "进行中"),
    ("10003", "已完成"),
    ("10004", "已关闭"),
]
PROJECTS = [
    (101, "企业Agent平台", "EAP"),
    (102, "数据中台V2", "DATA"),
    (103, "移动端重构", "MOB"),
    (104, "AI对话引擎", "AIC"),
]


def _parse_args():
    p = argparse.ArgumentParser(description="Seed demo CSV data for enterprise-agent-platform")
    p.add_argument("--num-employees", type=int, required=True)
    p.add_argument("--out-dir", type=str, required=True)
    p.add_argument("--reset", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--verify", action="store_true")
    return p.parse_args()


def _reset(out_dir):
    for name in [
        "employees.csv",
        "worklogs.csv",
        "jira_tasks.csv",
        "monthly_attendances.csv",
        "performance_review_forms.csv",
    ]:
        p = os.path.join(out_dir, name)
        if os.path.exists(p):
            os.unlink(p)


def _write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for r in rows:
            w.writerow(r)


def _gen_employees(num, fake, rng):
    levels_per_dept = {d: list(LEVEL_MAP.keys()) for d in DEPARTMENTS}
    per_dept = num // len(DEPARTMENTS)
    remainder = num % len(DEPARTMENTS)
    dept_quota = {}
    for i, d in enumerate(DEPARTMENTS):
        dept_quota[d] = per_dept + (1 if i < remainder else 0)
    for emp_idx, dept in FIXED_DEPT.items():
        if emp_idx < num:
            dept_quota[dept] = max(dept_quota.get(dept, 0), 1)

    assignment = {}
    dept_used = {d: 0 for d in DEPARTMENTS}
    for emp_idx in range(num):
        if emp_idx in FIXED_DEPT:
            dept = FIXED_DEPT[emp_idx]
            assignment[emp_idx] = dept
            dept_used[dept] += 1

    for emp_idx in range(num):
        if emp_idx in assignment:
            continue
        chosen = None
        for d in DEPARTMENTS:
            if dept_used[d] < dept_quota[d]:
                chosen = d
                break
        if chosen is None:
            chosen = min(dept_used, key=dept_used.get)
        assignment[emp_idx] = chosen
        dept_used[chosen] += 1

    dept_members = {d: [] for d in DEPARTMENTS}
    for emp_idx, dept in assignment.items():
        dept_members[dept].append(emp_idx)

    rows = []
    all_employees = []
    for emp_idx in range(num):
        dept = assignment[emp_idx]
        members = dept_members[dept]
        idx_in_dept = members.index(emp_idx)
        leader_idx_in_dept = rng.randrange(len(members))
        is_leader = 1 if idx_in_dept == leader_idx_in_dept else 0
        sex = "M" if emp_idx % 2 == 0 else "F"
        user_type_val = 0 if rng.random() < 0.9 else 1
        user_type_name = "正式" if user_type_val == 0 else "实习"
        level_key = rng.choice(levels_per_dept[dept])
        level_type, big_level, small_level = LEVEL_MAP[level_key]
        hire_start = date(2018, 1, 1)
        hire_end = date(2023, 12, 31)
        delta_days = (hire_end - hire_start).days
        hire_date = hire_start + timedelta(days=rng.randrange(delta_days + 1))
        if emp_idx in FIXED_NAMES:
            name_zh = FIXED_NAMES[emp_idx]
        else:
            name_zh = fake.name()
        emp_id = f"EMP{emp_idx + 1:03d}"
        emp = {
            "user_id": emp_id,
            "user_num": emp_id,
            "user_name": name_zh,
            "dept_id": 100 + DEPARTMENTS.index(dept),
            "dept_lv1": DEPT_LV1,
            "dept_lv2": dept,
            "dept_lv2_short": dept[:2],
            "level_type": level_type,
            "big_level": big_level,
            "small_level": small_level,
            "user_type": user_type_val,
            "user_type_name": user_type_name,
            "status": 1,
            "status_name": "在职",
            "is_leader": is_leader,
            "leader_id": "",
            "hire_date": hire_date.isoformat(),
            "sex": sex,
        }
        all_employees.append(emp)
        rows.append(list(emp.values()))

    for emp in all_employees:
        if emp["is_leader"] == 0:
            dept = emp["dept_lv2"]
            leaders = [e for e in all_employees if e["dept_lv2"] == dept and e["is_leader"] == 1]
            if leaders:
                emp["leader_id"] = leaders[0]["user_id"]
                for i, r in enumerate(rows):
                    if r[0] == emp["user_id"]:
                        r[15] = emp["leader_id"]
                        break
    headers = [
        "user_id", "user_num", "user_name", "dept_id", "dept_lv1", "dept_lv2",
        "dept_lv2_short", "level_type", "big_level", "small_level", "user_type",
        "user_type_name", "status", "status_name", "is_leader", "leader_id",
        "hire_date", "sex",
    ]
    return headers, rows, all_employees


def _gen_worklogs(employees, fake, rng):
    rows = []
    wid = 1
    year = 2025
    issue_key_counter = {p[0]: 1 for p in PROJECTS}
    for month in range(1, 13):
        d = date(year, month, 1)
        while d.month == month:
            weekday = d.weekday()
            if weekday < 5:
                if rng.random() < 0.98:
                    for emp in employees:
                        entries_per_day = 1
                        if rng.random() < 0.35:
                            entries_per_day = 2
                        for _k in range(entries_per_day):
                            if rng.random() < 0.92:
                                hours = round(rng.uniform(1, 10), 1)
                                if rng.random() < 0.65:
                                    hours = round(rng.uniform(6, 9), 1)
                                hours = min(hours, 10)
                                secs = int(hours * 3600)
                                proj = rng.choice(PROJECTS)
                                issue_key_counter[proj[0]] += 1
                                issue_key = f"{proj[2]}-{issue_key_counter[proj[0]]}"
                                rows.append([
                                    wid,
                                    proj[0] * 1000 + issue_key_counter[proj[0]],
                                    issue_key,
                                    emp["user_id"],
                                    emp["user_name"],
                                    d.isoformat(),
                                    secs,
                                    hours,
                                    fake.sentence(nb_words=6),
                                    proj[0],
                                    proj[1],
                                ])
                                wid += 1
            d += timedelta(days=1)
    headers = [
        "worklog_id", "issue_id", "issue_key", "author_id", "author_name",
        "start_date", "timeworked_sec", "timeworked_hours", "worklog_body",
        "project_id", "project_name",
    ]
    return headers, rows


def _gen_jira_tasks(employees, fake, rng):
    rows = []
    issue_id = 10000
    min_count_per_dept = 100
    dept_assigned_count = {d: 0 for d in DEPARTMENTS}
    per_project = 80
    total_needed = len(DEPARTMENTS) * min_count_per_dept + len(PROJECTS) * per_project
    created_start = date(2025, 1, 1)
    created_end = date(2025, 6, 30)
    created_total_days = (created_end - created_start).days
    while len(rows) < total_needed or any(c < min_count_per_dept for c in dept_assigned_count.values()):
        proj = rng.choice(PROJECTS)
        emp = rng.choice(employees)
        dept_assigned_count[emp["dept_lv2"]] += 1
        itype = rng.choice(ISSUE_TYPES)
        pri = rng.choice(PRIORITIES)
        st = rng.choice(STATUSES)
        diff_num = rng.choice([1, 2, 3, 4, 5])
        diff_map = {1: "简单", 2: "较易", 3: "中等", 4: "较难", 5: "困难"}
        created = created_start + timedelta(days=rng.randrange(created_total_days + 1))
        due = created + timedelta(days=rng.randrange(7, 60))
        plan_start = created + timedelta(days=rng.randrange(0, 5))
        plan_end = plan_start + timedelta(days=rng.randrange(5, 30))
        actual_start = plan_start + timedelta(days=rng.randrange(-2, 3))
        resolution = None
        if st[0] in ("10003", "10004"):
            resolution = actual_start + timedelta(days=rng.randrange(3, 20))
        estimate_h = round(rng.uniform(8, 120), 1)
        spent_h = round(rng.uniform(0, estimate_h + 10), 1) if st[0] != "10001" else 0
        remaining = max(0, estimate_h - spent_h)
        rows.append([
            issue_id,
            f"{proj[2]}-{issue_id % 9000 + 1000}",
            proj[0], proj[1], proj[2],
            emp["user_id"], emp["user_name"], emp["dept_lv2"],
            fake.sentence(nb_words=8),
            itype[0], itype[1],
            pri[0], pri[1],
            st[0], st[1],
            diff_map[diff_num], diff_num,
            rng.choice(["P0", "P1", "P2", "P3"]),
            rng.choice(["研发任务", "优化", "缺陷修复", "新功能"]),
            rng.choice([0, 20, 40, 60, 80, 100]),
            "", "", "",
            created.isoformat(),
            due.isoformat(),
            plan_start.isoformat(), plan_end.isoformat(),
            actual_start.isoformat(),
            resolution.isoformat() if resolution else "",
            int(estimate_h * 3600), estimate_h,
            int(remaining * 3600), remaining,
            int(spent_h * 3600), spent_h,
        ])
        issue_id += 1
    headers = [
        "issue_id", "issue_key", "project_id", "project_name", "project_key",
        "assignee_id", "assignee_name", "assignee_dept", "summary",
        "issuetype", "issuetype_name", "priority", "priority_name",
        "issuestatus", "issuestatus_name", "difficulty_level", "difficulty_num",
        "task_package_level", "task_type", "actual_progress",
        "parent_id", "parent_issue_key", "link_type",
        "created", "duedate", "plan_start_date", "plan_end_date",
        "actual_start_date", "resolutiondate",
        "original_estimate_sec", "original_estimate_hours",
        "timeestimate_sec", "timeestimate_hours",
        "timespent_sec", "timespent_hours",
    ]
    return headers, rows


def _gen_monthly_attendances(employees, rng):
    rows = []
    _id = 1
    for emp in employees:
        for month in range(1, 13):
            ym = f"2025-{month:02d}"
            rows.append([
                _id,
                emp["user_id"],
                ym,
                emp["user_type_name"],
                emp["dept_lv1"],
                emp["dept_lv2"],
                round(rng.uniform(7.5, 8.5), 2),
                rng.randint(0, 2),
                round(rng.uniform(0, 16), 1),
                rng.randint(0, 3),
                rng.randint(0, 30),
                rng.randint(0, 2),
                rng.randint(0, 1),
                rng.randint(0, 1),
            ])
            _id += 1
    headers = [
        "id", "user_id", "ym", "emp_type", "dept_lv1", "dept_lv2",
        "work_hours_avg_day", "absence_count", "absence_hours",
        "late_count", "late_minutes", "early_leave_count",
        "missing_clock_count", "makeup_clock_count",
    ]
    return headers, rows


def _gen_performance(employees, fake, rng):
    rows = []
    _id = 1
    year = 2025
    reviewer_pool = [e["user_id"] for e in employees if e["is_leader"] == 1]
    if not reviewer_pool:
        reviewer_pool = [e["user_id"] for e in employees[:3]]
    for emp in employees:
        for q in range(1, 5):
            evaluated = date(year, 3 * q, 15) + timedelta(days=rng.randrange(-5, 15))
            reviewer = rng.choice(reviewer_pool)
            while reviewer == emp["user_id"] and len(reviewer_pool) > 1:
                reviewer = rng.choice(reviewer_pool)
            status = rng.choice(["已完成", "已完成", "已完成", "草稿"])
            rows.append([
                _id,
                emp["user_id"],
                year,
                f"Q{q}",
                round(rng.uniform(0.7, 1.1), 3),
                round(rng.uniform(0.8, 1.2), 3),
                round(rng.uniform(0.9, 1.1), 3),
                round(rng.uniform(0, 10), 1),
                reviewer,
                status,
                evaluated.isoformat(),
                rng.choice([0, 1]),
                rng.choice([0, 1]),
                rng.choice([0, 1]),
                rng.choice([0, 1]),
            ])
            _id += 1
    headers = [
        "id", "user_id", "year", "quarter",
        "task_completion_rate", "difficulty_coef", "quality_efficiency_coef",
        "extra_task_score", "reviewer_id", "status", "evaluated_at",
        "evaluation_exceed", "evaluation_cross_project",
        "evaluation_fill_in", "evaluation_tough_battle",
    ]
    return headers, rows


def main():
    args = _parse_args()
    rng = random.Random(args.seed)
    fake = Faker("zh_CN")
    fake.seed_instance(args.seed)
    os.makedirs(args.out_dir, exist_ok=True)
    if args.reset:
        _reset(args.out_dir)

    emp_headers, emp_rows, employees = _gen_employees(args.num_employees, fake, rng)
    _write_csv(os.path.join(args.out_dir, "employees.csv"), emp_headers, emp_rows)

    wl_headers, wl_rows = _gen_worklogs(employees, fake, rng)
    _write_csv(os.path.join(args.out_dir, "worklogs.csv"), wl_headers, wl_rows)

    jt_headers, jt_rows = _gen_jira_tasks(employees, fake, rng)
    _write_csv(os.path.join(args.out_dir, "jira_tasks.csv"), jt_headers, jt_rows)

    ma_headers, ma_rows = _gen_monthly_attendances(employees, rng)
    _write_csv(os.path.join(args.out_dir, "monthly_attendances.csv"), ma_headers, ma_rows)

    pr_headers, pr_rows = _gen_performance(employees, fake, rng)
    _write_csv(os.path.join(args.out_dir, "performance_review_forms.csv"), pr_headers, pr_rows)

    if args.verify:
        print("---- seed verify ----")
        for name in [
            "employees.csv", "worklogs.csv", "jira_tasks.csv",
            "monthly_attendances.csv", "performance_review_forms.csv",
        ]:
            p = os.path.join(args.out_dir, name)
            with open(p, "r", encoding="utf-8") as f:
                n = sum(1 for _ in f)
            print(f"  {name}: {n} lines")

    project_root = Path(__file__).resolve().parent.parent.parent
    target_data_dir = project_root / "backend" / "data"
    actual_out_dir = Path(args.out_dir).resolve()
    mock_script = project_root / "scripts" / "generate_performance_mock_data.py"
    if actual_out_dir == target_data_dir and mock_script.exists():
        print("Running generate_performance_mock_data.py to align performance tables...")
        subprocess.run(
            [sys.executable, str(mock_script)],
            check=True,
            capture_output=True,
            text=True,
        )


if __name__ == "__main__":
    main()
