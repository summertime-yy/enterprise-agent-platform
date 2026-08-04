"""绩效评级分档引擎（v0.2 绩效MVP）。

比例：A=20% / B=40% / C=30% / D=10%，Banker Rounding（四舍六入五成双），
差额优先补/减 B 档。同分排序优先级：总分降序 > 员工类型升序(正式1<外包2<实习3)
> 入职日期升序 > user_id 字典序。N=1 直评 B；N=2 评 A+B（跳过 C/D）。
"""
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Dict, List


def distribute_grade(records: List[Dict]) -> Dict[str, str]:
    """按强制比例给一组员工分档。

    records: 元素为 dict，必须包含
        user_id (str), total_score (float),
        emp_type (int, 1=正式/2=外包/3=实习), hire_date (str, ISO 日期，如 '2022-01-01')
    返回：{user_id: grade}
    """
    N = len(records)
    if N == 0:
        return {}

    # 同分排序优先级：(-总分, 员工类型升序, 入职早优先, user_id 字典序)
    sorted_records = sorted(
        records,
        key=lambda r: (
            -float(r["total_score"]),
            int(r["emp_type"]),
            str(r["hire_date"]),
            str(r["user_id"]),
        ),
    )

    # 特殊分支：单人直评 B，避免单人拿 A/D
    if N == 1:
        return {sorted_records[0]["user_id"]: "B"}

    # 特殊分支：双人评 A+B，比例不成立时取高一档
    if N == 2:
        return {
            sorted_records[0]["user_id"]: "A",
            sorted_records[1]["user_id"]: "B",
        }

    # 配额：按比例乘 N 取 0 位小数（Banker Rounding）
    raw = {"A": N * 0.2, "B": N * 0.4, "C": N * 0.3, "D": N * 0.1}
    quota = {
        k: int(Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
        for k, v in raw.items()
    }

    # 调整：总和必须 = N，差额 ±1 加到/减去"中间档位" B（不足加B、过剩减B，依次 C/A/D）
    diff = N - sum(quota.values())
    while diff > 0:
        for k in ("B", "C", "A", "D"):
            if diff > 0:
                quota[k] += 1
                diff -= 1
    while diff < 0:
        for k in ("B", "C", "D", "A"):
            if diff < 0 and quota[k] > 0:
                quota[k] -= 1
                diff += 1

    # 按排名顺序塞配额（排序后的前 quota[A] 名为 A，其余依次）
    result: Dict[str, str] = {}
    idx = 0
    for grade in ("A", "B", "C", "D"):
        for _ in range(quota[grade]):
            result[sorted_records[idx]["user_id"]] = grade
            idx += 1
    return result
