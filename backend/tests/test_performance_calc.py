"""绩效MVP批次1 单元测试（设计文档 v0.1-draft 第五章 5.1 节）

覆盖：calculator 4 纯函数 / aggregator 季度工时聚合 / grading 比例分档。
小数断言统一用 pytest.approx(..., abs=1e-3)。
"""
import pytest

from app.services.performance.calculator import (
    calc_task_base,
    calc_base_task_score,
    calc_task_score,
    calc_work_hours_score,
)
from app.services.performance.aggregator import aggregate_quarterly_avg_work_hours
from app.services.performance.grading import distribute_grade


# ---------------------------------------------------------------------------
# ① calculator：C / F / H / J / K 公式
# ---------------------------------------------------------------------------

def test_base_task_formula():
    # 红线2 Spot Check: C=98 -> 98
    assert calc_task_base(0.98) == pytest.approx(98.0, abs=1e-3)
    assert calc_task_base(1.0) == pytest.approx(100.0, abs=1e-3)
    assert calc_task_base(0.5) == pytest.approx(50.0, abs=1e-3)
    # clamp(0,100)
    assert calc_task_base(1.5) == pytest.approx(100.0, abs=1e-3)
    assert calc_task_base(-0.1) == pytest.approx(0.0, abs=1e-3)


def test_difficulty_clamp_08_11():
    # D/E 输入 0.5 -> clamp 0.8；1.5 -> clamp 1.1
    # base=100, E=1.0
    assert calc_base_task_score(100.0, 0.5, 1.0) == pytest.approx(100 * 0.8 * 1.0 * 0.8, abs=1e-3)
    assert calc_base_task_score(100.0, 1.5, 1.0) == pytest.approx(100 * 1.1 * 1.0 * 0.8, abs=1e-3)
    # quality_efficiency 同样 clamp
    assert calc_base_task_score(100.0, 1.0, 0.5) == pytest.approx(100 * 1.0 * 0.8 * 0.8, abs=1e-3)
    assert calc_base_task_score(100.0, 1.0, 1.5) == pytest.approx(100 * 1.0 * 1.1 * 0.8, abs=1e-3)
    # 范围内不 clamp
    assert calc_base_task_score(100.0, 0.9, 0.95) == pytest.approx(100 * 0.9 * 0.95 * 0.8, abs=1e-3)


def test_base_task_score_formula():
    # 红线2 Spot Check: C=100 D=1.1 E=1.1 -> F=96.8
    assert calc_base_task_score(100.0, 1.1, 1.1) == pytest.approx(96.8, abs=1e-3)


def test_extra_task_clamp_to_20():
    # G 输入 25 -> clamp 20（硬封顶）
    # base=100: 不 clamp 应为 (100+25)*0.7=87.5，clamp 后为 (100+20)*0.7=84
    assert calc_task_score(100.0, 25.0) == pytest.approx(84.0, abs=1e-3)
    assert calc_task_score(100.0, 20.0) == pytest.approx(84.0, abs=1e-3)
    # 负数 -> clamp 0
    assert calc_task_score(100.0, -5.0) == pytest.approx(70.0, abs=1e-3)


def test_task_score_formula():
    # 红线2 Spot Check: F=96.8 G=20 -> H=81.76
    assert calc_task_score(96.8, 20.0) == pytest.approx(81.76, abs=1e-3)


def test_work_hours_score_boundary():
    # 红线2 Spot Check: I=8->15, I=7->12, I=3->0（下限保护）
    assert calc_work_hours_score(8.0) == pytest.approx(15.0, abs=1e-3)
    assert calc_work_hours_score(10.0) == pytest.approx(21.0, abs=1e-3)
    assert calc_work_hours_score(12.0) == pytest.approx(27.0, abs=1e-3)
    assert calc_work_hours_score(7.0) == pytest.approx(12.0, abs=1e-3)
    assert calc_work_hours_score(3.0) == pytest.approx(0.0, abs=1e-3)


# ---------------------------------------------------------------------------
# ② aggregator：季度工时聚合（缺月跳过 / 全缺兜底 8.0）
# ---------------------------------------------------------------------------

def test_quarterly_avg_3_months():
    # 9.9 + 10 + 8.5 -> 28.4 / 3 = 9.4667
    assert aggregate_quarterly_avg_work_hours([9.9, 10.0, 8.5]) == pytest.approx(9.4667, abs=1e-3)


def test_quarterly_avg_missing_1_month():
    # 缺 2 月：只平均存在的 1+3 月 = (9.9 + 8.5) / 2 = 9.2
    assert aggregate_quarterly_avg_work_hours([9.9, 8.5]) == pytest.approx(9.2, abs=1e-3)
    # None 也视为缺失
    assert aggregate_quarterly_avg_work_hours([9.9, None, 8.5]) == pytest.approx(9.2, abs=1e-3)


def test_quarterly_avg_all_missing_returns_8():
    # 3 月都无 -> 8.0 兜底
    assert aggregate_quarterly_avg_work_hours([]) == pytest.approx(8.0, abs=1e-3)
    assert aggregate_quarterly_avg_work_hours([None, None, None]) == pytest.approx(8.0, abs=1e-3)


# ---------------------------------------------------------------------------
# ③ grading：比例分档（Banker Rounding + N=1/N=2 特殊分支 + 同分优先级）
# ---------------------------------------------------------------------------

def _rec(uid, score, emp_type=1, hire_date="2020-01-01"):
    return {"user_id": uid, "total_score": score, "emp_type": emp_type, "hire_date": hire_date}


def test_grade_distribution_10_people():
    records = [_rec(f"U{i}", 100 - i) for i in range(10)]
    result = distribute_grade(records)
    assert len(result) == 10
    from collections import Counter
    c = Counter(result.values())
    assert c["A"] == 2
    assert c["B"] == 4
    assert c["C"] == 3
    assert c["D"] == 1
    # 排名前 2 名 = A
    assert result["U0"] == "A" and result["U1"] == "A"


def test_grade_distribution_8_people():
    records = [_rec(f"U{i}", 100 - i) for i in range(8)]
    result = distribute_grade(records)
    from collections import Counter
    c = Counter(result.values())
    assert c["A"] == 2
    assert c["B"] == 3
    assert c["C"] == 2
    assert c["D"] == 1
    assert sum(c.values()) == 8


@pytest.mark.parametrize("n,expected", [
    (1, {"U0": "B"}),
    (2, {"U0": "A", "U1": "B"}),
])
def test_grade_distribution_small_N(n, expected):
    records = [_rec(f"U{i}", 100 - i) for i in range(n)]
    assert distribute_grade(records) == expected


def test_grade_same_score_priority():
    # 3 人同总分，emp_type 不同：正式(1) > 外包(2) > 实习(3)
    records = [
        _rec("INTERN", 80.0, emp_type=3, hire_date="2023-01-01"),
        _rec("OUTSRC", 80.0, emp_type=2, hire_date="2022-06-01"),
        _rec("FULL", 80.0, emp_type=1, hire_date="2022-01-01"),
    ]
    result = distribute_grade(records)
    assert result["FULL"] == "A"    # 正式员工优先拿高档
    assert result["OUTSRC"] == "B"
    assert result["INTERN"] == "C"

    # 同 emp_type 同分：入职早者优先拿高一档（N=2 特殊分支 A+B）
    records2 = [
        _rec("LATE", 80.0, emp_type=1, hire_date="2021-01-01"),
        _rec("EARLY", 80.0, emp_type=1, hire_date="2020-01-01"),
    ]
    result2 = distribute_grade(records2)
    assert result2["EARLY"] == "A"
    assert result2["LATE"] == "B"
