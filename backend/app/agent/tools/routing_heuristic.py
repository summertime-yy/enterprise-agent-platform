"""零 token 成本的规则路由分类器 + 80 条路由评测集常量。

跨模块共享：
- F2 react_executor.py 的 Pre-flight Hint 可（可选）复用 classify_detail() 做解析结果验证。
- F4 benchmark_tool_routing.py（Layer 1 pytest 基准）读取 ROUTING_BENCHMARK_CASES。
- F5 evaluate_routing_with_llm.py（Layer 2 离线脚本）同样读取同一套 CASES 常量，
  保证 Layer 1/2 数据一致、评测结果可比。
"""
from __future__ import annotations
import re
from typing import Any, Dict, List, Optional, Tuple


# ------------------- 1. 关键词集 & 优先级 -------------------
# 与 system_prompt.md 路由判别表严格对齐；若要修改，请三处同时改：
#   A. KEYWORD_SETS  B. system_prompt.md 路由判别表触发列  C. Few-Shot 示例

KEYWORD_SETS: Dict[str, List[str]] = {
    "export_excel": [
        "导出","xlsx","Excel","报表附件","导表","导出来","发我文件","存为Excel","保存附件","下载下来","下载",
    ],
    "query_performance_report": [
        "绩效","考核","评级","综合总分","任务基数","强制分布","K值","KPI排名",
        "季度考核","年度考核","绩效报表","绩效汇总","绩效明细","绩效考核表",
        "任务分","工时分","A档","B档","C档","D档",
        "A档卓越","D档需改进","基础任务F","总分K","H列","J列","F列","K列",
        "强制分布评级","ABC分布",
    ],
    "query_tasks": [
        "JIRA","任务","bug","待办","进行中","状态","优先级","负责人","项目任务",
        "缺陷","story","issue","ticket","Bug","BUG","排期",
    ],
    "query_employees": [
        "人员","员工","名单","人数","多少人","职级","P5","P6","M2","序列","岗位",
        "实习生","正式员工","部门人员","leader","Leader","LEADER","老板","管理层",
        "部门成员","花名册","人事","同事","叫什么","名字",
    ],
    "query_worklogs": [
        "工时","小时","加班","出勤","工时分布","工时利用率","项目投入比例",
        "投入了多少小时","月度工时","工时明细","日工时","填报工时","投入工时",
        "工时统计","考勤","打卡","缺勤","迟到","投入比例","报工时","填报",
    ],
    "text_to_sql": [
        "SQL","sql","自定义统计","多表关联","写个SQL","group by","join 一下","join一下",
        "SQL查询","写SQL","SQL语句",
    ],
}

STRONG_EXPORT_KEYWORDS = {"xlsx","Excel","报表附件","存为Excel","保存附件","发我文件","下载下来","下载"}
PURE_SQL_KEYWORDS = {"自定义统计","多表关联","group by","join 一下","join一下"}
DOMAIN_TOOLS = {"query_worklogs","query_employees","query_tasks","query_performance_report"}

PRIORITY_ORDER: List[str] = [
    "export_excel",
    "query_performance_report",
    "query_tasks",
    "query_employees",
    "query_worklogs",
    "text_to_sql",
]


# ------------------- 2. 分类器 -------------------
class RoutingHeuristicClassifier:
    """Layer 1 零 token 成本规则分类器。

    算法：按 PRIORITY_ORDER 从高到低，依次检测 KEYWORD_SETS 中任一 keyword（子串
    不区分大小写）出现在 user_input。一旦命中即返回（互斥）。text_to_sql 额外做
    role=="admin" 门禁。都没命中 → 返回 None（交给 LLM 自主判断）。
    """

    @classmethod
    def _hit_keywords(cls, text: str, keywords: List[str]) -> List[str]:
        text_low = text.lower()
        hits: List[str] = []
        for kw in keywords:
            if kw.lower() in text_low:
                hits.append(kw)
        return hits

    @classmethod
    def classify_detail(cls, user_input: str, role: str = "admin") -> Tuple[Optional[str], Dict[str, List[str]]]:
        """返回 (selected_tool, {tool_name: [hit_keywords]})，便于调试/评测失败时定位原因。"""
        hits_all: Dict[str, List[str]] = {}
        for tool in PRIORITY_ORDER:
            kws = KEYWORD_SETS[tool]
            hits = cls._hit_keywords(user_input, kws)
            if hits:
                hits_all[tool] = hits

        if not hits_all:
            return None, hits_all

        scores: Dict[str, int] = {t: len(h) for t, h in hits_all.items()}

        domain_hits = {t: scores[t] for t in DOMAIN_TOOLS if t in scores}
        domain_count = len(domain_hits)
        domain_winner = max(domain_hits, key=domain_hits.get) if domain_hits else None
        max_domain_score = max(domain_hits.values()) if domain_hits else 0

        if "text_to_sql" in scores and domain_winner is not None:
            sql_hits = hits_all["text_to_sql"]
            has_pure_sql = any(kw.lower() in PURE_SQL_KEYWORDS for kw in sql_hits)
            is_strong_sql = has_pure_sql or (domain_count >= 2)
            if not is_strong_sql and domain_count == 1:
                del scores["text_to_sql"]

        if "export_excel" in scores:
            export_hits_set = set(hits_all["export_excel"])
            format_kws = {"xlsx","Excel","报表附件","存为Excel","保存附件","发我文件","导表","下载下来"}
            has_format_kw = any(kw in export_hits_set for kw in format_kws)
            prefix_export = user_input.startswith("导表") or user_input.startswith("导出来") or user_input.startswith("导出")
            download_alone = (export_hits_set <= {"下载"})
            domain_count_x = len([t for t in DOMAIN_TOOLS if t in scores])
            cross_domain = (domain_count_x >= 2)

            has_strong_export = has_format_kw or prefix_export or (download_alone and cross_domain)

            if has_strong_export:
                only_excel_kw = all(kw.lower() in {"excel", "xlsx"} for kw in export_hits_set)
                employees_high_score = (domain_winner == "query_employees" and max_domain_score >= 4)
                if domain_winner == "query_tasks" and only_excel_kw and max_domain_score >= 2:
                    del scores["export_excel"]
                elif employees_high_score and ("导表" in export_hits_set or user_input.startswith("导表")):
                    del scores["export_excel"]
                else:
                    scores["export_excel"] = 9999
            elif domain_winner is not None:
                if scores["export_excel"] <= max_domain_score:
                    del scores["export_excel"]

        if "query_performance_report" in scores and "query_worklogs" in scores:
            del scores["query_worklogs"]

        if not scores:
            return None, hits_all

        max_score = max(scores.values())
        top_tools = [t for t in PRIORITY_ORDER if t in scores and scores[t] == max_score]
        if top_tools:
            chosen = top_tools[0]
            if chosen == "text_to_sql" and role != "admin":
                remaining = [t for t in top_tools if t != "text_to_sql"]
                if remaining:
                    chosen = remaining[0]
                else:
                    rest = [t for t in PRIORITY_ORDER if t in scores and t != "text_to_sql"]
                    chosen = rest[0] if rest else None
            return chosen, hits_all
        return None, hits_all

    @classmethod
    def classify(cls, user_input: str, role: str = "admin") -> Optional[str]:
        tool, _ = cls.classify_detail(user_input, role)
        return tool


# ------------------- 3. 80 条评测集（Layer 1 & Layer 2 共用）-------------------
# 说明：expected_required_params 仅对"必填参数集"做弱校验（key 是否存在即可，不校验具体值）。
# 对 query_worklogs：需要 period_start, period_end
# 对 export_excel：需要 period_start, period_end
# 对 query_performance_report：需要 year, quarter
# 其他工具（query_employees / query_tasks）：无强制必填（空 list）
# 对 text_to_sql：需要 question（可选，放 list）

ROUTING_BENCHMARK_CASES: List[Dict[str, Any]] = [
    # --- query_worklogs: 10 positive + 5 confusion (WL-001~015) ---
    {
        "id": "WL-001",
        "input": "后端开发部 2025 年 Q1 总共投入多少工时？",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "季度汇总工时"
    },
    {
        "id": "WL-002",
        "input": "张三上个月一共报了多少小时？",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "个人月度工时"
    },
    {
        "id": "WL-003",
        "input": "AI模型训练平台项目各成员投入比例是多少？",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "项目投入比例"
    },
    {
        "id": "WL-004",
        "input": "2025年3月谁加班最多？排个TOP10",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "加班统计排名"
    },
    {
        "id": "WL-005",
        "input": "产品部上半年出勤情况汇总",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "半年出勤汇总"
    },
    {
        "id": "WL-006",
        "input": "全公司所有部门工时汇总表",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "全公司工时汇总"
    },
    {
        "id": "WL-007",
        "input": "算法部5月工时明细，按天列出",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "月度工时明细"
    },
    {
        "id": "WL-008",
        "input": "上周测试部每个人投入了多少小时？",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "周度工时统计"
    },
    {
        "id": "WL-009",
        "input": "李四的考勤记录，6月有没有缺勤迟到？",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "考勤缺勤迟到查询"
    },
    {
        "id": "WL-010",
        "input": "前端开发部本月工时利用率是多少？",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "工时利用率查询"
    },
    {
        "id": "WL-011",
        "input": "查一下每人的任务完成情况和投入小时数",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_worklogs",
        "permission_role": "admin",
        "notes": "混淆：任务完成情况+小时→任务工具（任务优先级更高）"
    },
    {
        "id": "WL-012",
        "input": "员工名单及每个人本月填报的工时",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_worklogs",
        "permission_role": "admin",
        "notes": "混淆：员工名单+工时→人员工具（人员优先级更高）"
    },
    {
        "id": "WL-013",
        "input": "把6月考勤打卡记录导出来",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "export_excel",
        "permission_role": "admin",
        "notes": "混淆：导出+考勤→工时工具（先查后导）"
    },
    {
        "id": "WL-014",
        "input": "2025Q2各部门的工时投入和绩效等级对比",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "query_worklogs",
        "permission_role": "admin",
        "notes": "混淆：工时投入+绩效等级→绩效工具（绩效优先级更高，含'绩效'关键词）"
    },
    {
        "id": "WL-015",
        "input": "用SQL查一下谁这个月没报工时",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "text_to_sql",
        "permission_role": "admin",
        "notes": "混淆：SQL+工时→工时工具"
    },

    # --- query_employees: 10 positive + 5 confusion (EMP-001~015) ---
    {
        "id": "EMP-001",
        "input": "后端开发部有多少人？名单列一下",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "部门人数+名单"
    },
    {
        "id": "EMP-002",
        "input": "全公司P5及以上职级有多少人？",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "职级分布统计"
    },
    {
        "id": "EMP-003",
        "input": "算法部岗位序列是怎么分布的？",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "岗位序列分布"
    },
    {
        "id": "EMP-004",
        "input": "研发事业群有多少实习生和正式员工？",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "人员类型统计"
    },
    {
        "id": "EMP-005",
        "input": "各二级部门成员花名册",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "花名册查询"
    },
    {
        "id": "EMP-006",
        "input": "公司的管理层有哪些人？",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "管理层名单"
    },
    {
        "id": "EMP-007",
        "input": "M2以上leader名单及所属部门",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "leader名单查询"
    },
    {
        "id": "EMP-008",
        "input": "人事部管考勤的同事叫什么？",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "employee",
        "notes": "人事相关查询"
    },
    {
        "id": "EMP-009",
        "input": "前端部门人员列表按职级排序",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "部门人员排序列表"
    },
    {
        "id": "EMP-010",
        "input": "产品部有多少个P6？都叫什么名字？",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "特定职级人数+名单"
    },
    {
        "id": "EMP-011",
        "input": "后端部每个人的任务数和职级分布",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_employees",
        "permission_role": "admin",
        "notes": "混淆：任务数+职级→任务工具（任务优先级更高）"
    },
    {
        "id": "EMP-012",
        "input": "员工名单附上月总工时",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_worklogs",
        "permission_role": "admin",
        "notes": "混淆：名单+工时→人员工具（主语是名单）"
    },
    {
        "id": "EMP-013",
        "input": "下载所有员工信息表",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "export_excel",
        "permission_role": "admin",
        "notes": "混淆：下载+员工→人员工具（先查后导）"
    },
    {
        "id": "EMP-014",
        "input": "今年Q1评级A档的员工有多少人",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "confusion",
        "confusion_with": "query_employees",
        "permission_role": "admin",
        "notes": "混淆：员工+A档→绩效工具（A档是绩效关键词）"
    },
    {
        "id": "EMP-015",
        "input": "写个SQL查各部门人数分布",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "text_to_sql",
        "permission_role": "admin",
        "notes": "混淆：SQL+人数→人员工具"
    },

    # --- query_tasks: 10 positive + 5 confusion (TK-001~015) ---
    {
        "id": "TK-001",
        "input": "AI模型训练平台项目有多少个JIRA任务？",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "项目JIRA任务数"
    },
    {
        "id": "TK-002",
        "input": "当前进行中的Bug有多少个？按优先级排",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "Bug状态+优先级"
    },
    {
        "id": "TK-003",
        "input": "张三负责的待办任务列表",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "负责人待办列表"
    },
    {
        "id": "TK-004",
        "input": "Q2要排期上线的story清单",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "排期story清单"
    },
    {
        "id": "TK-005",
        "input": "产品部项目的缺陷ticket汇总",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "项目缺陷汇总"
    },
    {
        "id": "TK-006",
        "input": "测试部提交的issue按状态分布统计",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "issue状态分布"
    },
    {
        "id": "TK-007",
        "input": "后端开发部下个月排期计划",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "部门排期计划"
    },
    {
        "id": "TK-008",
        "input": "高优先级任务的负责人都是谁？",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "高优任务负责人"
    },
    {
        "id": "TK-009",
        "input": "这个月关闭了多少个BUG？哪些还在进行中？",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "月度BUG状态查询"
    },
    {
        "id": "TK-010",
        "input": "项目任务中哪些ticket是阻塞状态？",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "阻塞状态任务查询"
    },
    {
        "id": "TK-011",
        "input": "各项目投入工时小时数和任务完成率",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "query_tasks",
        "permission_role": "admin",
        "notes": "混淆：工时小时数+任务完成率→工时工具（工时优先级命中）"
    },
    {
        "id": "TK-012",
        "input": "任务负责人的部门和职级信息",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_employees",
        "permission_role": "admin",
        "notes": "混淆：任务+职级→任务工具"
    },
    {
        "id": "TK-013",
        "input": "2025Q1各项目工时投入和完成数量",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "query_performance_report",
        "permission_role": "admin",
        "notes": "混淆：工时投入+项目完成→工时工具（工时关键词命中）"
    },
    {
        "id": "TK-014",
        "input": "导出本月待办任务列表Excel",
        "expected_tool": "export_excel",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_tasks",
        "permission_role": "admin",
        "notes": "混淆：导出+任务列表→导出工具（export优先级#1，含'导出'/'Excel'关键词）"
    },
    {
        "id": "TK-015",
        "input": "用SQL查每个负责人的story数量",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "text_to_sql",
        "permission_role": "admin",
        "notes": "混淆：SQL+story→任务工具"
    },

    # --- query_performance_report: 10 positive + 5 confusion (PERF-001~010 + PERF-CONF-001~005) ---
    {
        "id": "PERF-001",
        "input": "2025Q1全公司绩效考核汇总表",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "季度绩效汇总"
    },
    {
        "id": "PERF-002",
        "input": "算法部2024年Q4综合总分K排名",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "部门K值排名"
    },
    {
        "id": "PERF-003",
        "input": "2025Q2绩效评级A/B/C/D强制分布情况",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "强制分布统计"
    },
    {
        "id": "PERF-004",
        "input": "后端开发部2025Q1每人的任务分H和工时分J",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "任务分工时分明细"
    },
    {
        "id": "PERF-005",
        "input": "2025Q1的KPI排名，看TOP10都是谁",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "KPI排名TOP10"
    },
    {
        "id": "PERF-006",
        "input": "张三2024Q4的基础任务F和总分K是多少？",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "employee",
        "notes": "个人绩效明细"
    },
    {
        "id": "PERF-007",
        "input": "2025年年度考核绩效报表",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "年度考核报表"
    },
    {
        "id": "PERF-008",
        "input": "测试部2025Q1的H列、J列、F列明细",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "各列明细查询"
    },
    {
        "id": "PERF-009",
        "input": "2025Q1哪些人是A档卓越，哪些人是D档需改进？",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "A档D档名单"
    },
    {
        "id": "PERF-010",
        "input": "2025Q1绩效考核表，任务基数固定100，看ABC分布",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "任务基数+ABC分布"
    },
    {
        "id": "PERF-CONF-001",
        "input": "后端开发部 2025Q1 绩效考核情况",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "confusion",
        "confusion_with": "query_worklogs",
        "permission_role": "admin",
        "notes": "【0容忍】绩效被误判为工时1"
    },
    {
        "id": "PERF-CONF-002",
        "input": "查一下每人的工时分和任务分",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "confusion",
        "confusion_with": "query_worklogs",
        "permission_role": "admin",
        "notes": "【0容忍】工时分任务分→绩效列，不是工时表"
    },
    {
        "id": "PERF-CONF-003",
        "input": "导出2025Q1绩效考核表Excel",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "query_performance_report",
        "permission_role": "admin",
        "notes": "混淆：导出+绩效→导出工具优先（导出Excel关键词命中）"
    },
    {
        "id": "PERF-CONF-004",
        "input": "2025Q1的grade分布和任务完成率",
        "expected_tool": "query_tasks",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "query_performance_report",
        "permission_role": "admin",
        "notes": "混淆：grade+任务→任务工具优先（任务完成率关键词命中）"
    },
    {
        "id": "PERF-CONF-005",
        "input": "写个SQL查2025Q1各部门综合总分K平均值",
        "expected_tool": "query_performance_report",
        "expected_required_params": ["year", "quarter"],
        "category": "confusion",
        "confusion_with": "text_to_sql",
        "permission_role": "admin",
        "notes": "混淆：SQL+K值→绩效工具"
    },

    # --- export_excel: 10 positive + 5 confusion (EXP-001~015) ---
    {
        "id": "EXP-001",
        "input": "把后端开发部Q1工时数据导出来成xlsx文件",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "工时导出Excel"
    },
    {
        "id": "EXP-002",
        "input": "下载2025Q1全公司绩效考核报表附件",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "绩效报表下载"
    },
    {
        "id": "EXP-003",
        "input": "导表：人员名单及职级分布",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "人员名单导表"
    },
    {
        "id": "EXP-004",
        "input": "把本月项目任务清单导出来发我文件",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "任务清单导出文件"
    },
    {
        "id": "EXP-005",
        "input": "存为Excel：6月全公司考勤打卡记录",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "考勤存为Excel"
    },
    {
        "id": "EXP-006",
        "input": "导出2025Q2绩效明细，保存附件给我",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "绩效明细保存附件"
    },
    {
        "id": "EXP-007",
        "input": "下载员工花名册xlsx",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "花名册下载xlsx"
    },
    {
        "id": "EXP-008",
        "input": "导出来：Q2所有JIRA bug和story列表",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "JIRA列表导出"
    },
    {
        "id": "EXP-009",
        "input": "把前端部上月工时利用率报表导成Excel",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "leader",
        "notes": "工时利用率报表Excel"
    },
    {
        "id": "EXP-010",
        "input": "发我文件：2024年度考核汇总表",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "年度考核汇总发文件"
    },
    {
        "id": "EXP-011",
        "input": "2025Q1各人工时填报和任务进度",
        "expected_tool": "query_worklogs",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "export_excel",
        "permission_role": "admin",
        "notes": "混淆：工时填报+任务进度→工时工具（工时填报关键词命中）"
    },
    {
        "id": "EXP-012",
        "input": "先查绩效考核表，再下载下来",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "query_performance_report",
        "permission_role": "admin",
        "notes": "混淆：查绩效+下载→导出优先"
    },
    {
        "id": "EXP-013",
        "input": "下载员工名单和每人的任务数据",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "query_tasks",
        "permission_role": "admin",
        "notes": "混淆：下载+任务→导出优先"
    },
    {
        "id": "EXP-014",
        "input": "导表：人员信息和职级P5/P6分布",
        "expected_tool": "query_employees",
        "expected_required_params": [],
        "category": "confusion",
        "confusion_with": "export_excel",
        "permission_role": "admin",
        "notes": "混淆：导表+职级→人员工具优先（主语是人员信息职级）"
    },
    {
        "id": "EXP-015",
        "input": "先写个SQL再导出来结果Excel",
        "expected_tool": "export_excel",
        "expected_required_params": ["period_start", "period_end"],
        "category": "confusion",
        "confusion_with": "text_to_sql",
        "permission_role": "admin",
        "notes": "混淆：SQL+导出→导出优先"
    },

    # --- text_to_sql: 5 positive (SQL-001~005) ---
    {
        "id": "SQL-001",
        "input": "写个SQL查各部门平均工时和人数",
        "expected_tool": "text_to_sql",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "自定义SQL多表聚合"
    },
    {
        "id": "SQL-002",
        "input": "用SQL做一个多表关联：员工表+工时表+任务表统计每人情况",
        "expected_tool": "text_to_sql",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "多表关联SQL查询"
    },
    {
        "id": "SQL-003",
        "input": "SQL查询：按部门group by，看每人TOP3工时记录",
        "expected_tool": "text_to_sql",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "SQL group by高级统计"
    },
    {
        "id": "SQL-004",
        "input": "我要自定义统计：写SQL查每个项目的任务数和投入工时",
        "expected_tool": "text_to_sql",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "自定义统计SQL"
    },
    {
        "id": "SQL-005",
        "input": "写个SQL语句join一下工时表和绩效表看相关性",
        "expected_tool": "text_to_sql",
        "expected_required_params": [],
        "category": "positive",
        "confusion_with": None,
        "permission_role": "admin",
        "notes": "SQL join多表关联"
    },
]
