# 项目会话记忆 - 企业内部Agent平台

> 整理时间：2026-07-30
> 最近更新：2026-08-04（v0.2.0 绩效考核模块全量上线 + 导出增强 + 5个浏览器bug修复）
> 目标位置：`/Users/yangyang/AI/AI-project/enterprise-agent-platform`
> 当前位置：`/Users/yangyang/AI/AI-project/enterprise-agent-platform`
> 基线 Tag：v0.1.0-base
> 当前 Tag：**v0.2.0**
> 稳定度：**MVP v0.2 完整可用** —— 6工具 + 绩效考核模块 + 前端下载按钮 + 路由优化，无重大BUG

---

## 一、项目概述

**项目名称**：企业内部Agent平台（Enterprise Agent Platform）
**技术栈**：FastAPI（后端） + React + Vite + TailwindCSS（前端） + SQLite（数据库） + DeepSeek LLM
**核心能力**：基于 ReAct 架构的企业人力数据分析 Agent，支持自然语言查询工时、人员、任务、绩效数据

### 1.1 已完成功能清单

| 模块 | 功能 | 状态 |
|------|------|------|
| **认证体系** | JWT登录、用户/角色表、权限控制 | ✅ 完成 |
| **数据层** | CSV数据加载、权限过滤（部门/角色） | ✅ 完成 |
| **分析引擎** | 工时分析、人员分析、核心引擎 | ✅ 完成 |
| **Excel导出** | 报表导出引擎（v0.2 支持4种data_type） | ✅ 完成 |
| **LLM Provider** | DeepSeek / Qwen / Mock 三种Provider | ✅ 完成 |
| **工具系统** | ToolRegistry + **6个内置工具** | ✅ 完成 |
| **三层护栏** | 输入侧/执行侧/输出侧安全护栏 | ✅ 完成 |
| **ReAct执行器** | SafeReActExecutor + ContextManager + **Pre-flight Hint注入** | ✅ 完成 |
| **System Prompt语义增强F1** | 工具路由判别表(6x4) + 15条Few-Shot + 工具名统一5处 | ✅ 完成 |
| **绩效考核工具6th** | query_performance_report 13列ABCD强制分布+权限过滤 | ✅ 完成 |
| **绩效考核服务模块** | services/performance/ 6个文件（calc/grading/agg/exporter/schema/service） | ✅ 完成 |
| **绩效考核前端看板** | Performance.jsx + 4个ECharts图表（部门A率/评级饼图/Top10/工时分布） | ✅ 完成 |
| **硬编码降级** | 删force/prompt_missing两个early return，降级为Pre-flight Hint | ✅ 完成 |
| **ContextManager.add_system_addition** | 会话级system消息注入，不修改原prompt | ✅ 完成 |
| **工具路由2层评测体系** | Layer1规则分类器80条基准100% / Layer2离线LLM脚本 | ✅ 完成 |
| **80条评测集** | 5主工具×(10正+5混淆) + 5条SQL = 80 含2条PERF-CONF-001/002 0容忍 | ✅ 完成 |
| **export_excel 增强 v0.2** | 4种data_type + 部门列 + 按部门+评级排序 + sort_by参数 | ✅ 完成 |
| **前端下载按钮** | 对话气泡下方绿色下载卡片 + CoT面板内下载按钮 | ✅ 完成 |
| **5个浏览器BUG修复** | 工时分析报错/未知状态/任务筛选/绩效看板部门/人员名单报错 | ✅ 完成 |
| **路由准确率提升** | Layer2 真实LLM：63.75% → 82.50% | ✅ 完成 |
| **后端API** | 工时/人员/任务/绩效/对话SSE/导出/反馈/通知 | ✅ 完成 |
| **前端页面** | 登录/对话/工时/人员/任务/绩效 6个页面 | ✅ 完成 |
| **CoT展示** | 时间线样式、默认折叠、进度条 | ✅ 完成 |
| **Markdown渲染** | 表格/标题/列表/代码等完整支持 | ✅ 完成 |
| **多轮对话** | 会话管理、上下文记忆 | ✅ 完成 |
| **时间注入** | 系统提示词自动注入当前时间 | ✅ 完成 |

### 1.2 6个内置工具（统一前缀 query_/export_/text_to_）

1. **query_worklogs**（工时查询）- 按部门/时间/视图类型查询工时数据
2. **query_employees**（人员查询）- 查询人员信息、统计、分布
3. **query_tasks**（任务查询）- 查询JIRA任务数据（已修复status/priority映射）
4. **query_performance_report ✨（绩效考核查询）** - 季度绩效考核季报表（13列 + A/B/C/D 强制分布 + admin/leader/本人权限）
5. **export_excel（Excel导出）** - 4种data_type：worklogs/employees/tasks/performance
   - performance 支持 `sort_by`：`dept_grade`（部门+评级，默认）/ `total`（总分降序）
   - 绩效表含部门列(C列)、部门首行高亮、冻结表头
   - 公式列全部保留：G(基础任务分) / I(任务分) / K(工时分) / L(总分)
6. **text_to_sql**（Text-to-SQL）- 自然语言转SQL查询（仅admin可用）

> 工具路由优先级规则（Layer 1 KEYWORD_SETS）：`export_excel` > `query_performance_report` > `query_tasks` > `query_employees` > `query_worklogs` > `text_to_sql`
> 关键 0 容忍：任何涉及「绩效考核 / 工时分 / 任务分 / 强制分布 / A档B档」的 query，绝不允许 routing 至 query_worklogs
> 黄金法则（system_prompt.md 最高优先级）：
> 1. 导出即一步：用户说导出/下载，直接一步调用 export_excel，禁止先 query_* 再导出
> 2. 任务完成率用任务工具：用 query_tasks，不要用 query_performance_report
> 3. SQL + 绩效K值：优先用 query_performance_report

---

## 二、关键配置

### 2.1 LLM配置（DeepSeek）

```
LLM_PROVIDER=deepseek
LLM_API_KEY=sk-3e8c0121e5174231a02cad03a0c677c3
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

> 注意：httpx 需设置 `trust_env=False` 避免代理干扰
> 在 llm_provider.py 的 4处 httpx.AsyncClient 中配置

### 2.2 后端启动

```bash
cd /Users/yangyang/AI/AI-project/enterprise-agent-platform/backend
unset PYTHONHOME PYTHONPATH
/usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

### 2.3 前端启动

```bash
cd /Users/yangyang/AI/AI-project/enterprise-agent-platform/frontend
npm run dev
```

默认端口：
- 后端：8080
- 前端：3000（Vite代理到后端，但SSE走直连）

### 2.4 测试账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| admin | admin123 | 管理员（全部数据权限 + Text-to-SQL） |
| zhangsan | zs123456 | 部门主管（本部门数据） |
| lisi | ls123456 | 普通员工（个人数据） |

### 2.5 Layer2 评测命令

```bash
# 全量评测（真实LLM）
cd backend
/usr/bin/python3 scripts/evaluate_routing_with_llm.py

# 指定case
/usr/bin/python3 scripts/evaluate_routing_with_llm.py --only-ids PERF-CONF-003,EXP-002

# dry-run（伪LLM，不耗token）
/usr/bin/python3 scripts/evaluate_routing_with_llm.py --dry-run
```

---

## 三、项目架构

### 3.1 后端目录结构

```
backend/
├── app/
│   ├── agent/                    # Agent核心层
│   │   ├── llm_provider.py       # LLM Provider抽象（DeepSeek/Qwen/Mock）
│   │   ├── tool_registry.py      # 工具注册中心
│   │   ├── context_manager.py    # 对话上下文管理（含 add_system_addition）
│   │   ├── react_executor.py     # SafeReActExecutor（Pre-flight Hint注入）
│   │   ├── guardrails/           # 三层护栏
│   │   │   ├── input_guard.py
│   │   │   ├── execution_guard.py
│   │   │   └── output_guard.py
│   │   ├── tools/                # 6个内置工具
│   │   │   ├── base.py
│   │   │   ├── query_worklogs.py
│   │   │   ├── query_employees.py
│   │   │   ├── query_tasks.py    # （已修复 _norm: issuestatus_name→status, issue_key→key）
│   │   │   ├── query_performance.py   # ★ 绩效考核查询
│   │   │   ├── export_excel.py   # ★ v0.2 增强：4种data_type + sort_by
│   │   │   ├── text_to_sql.py
│   │   │   └── routing_heuristic.py    # Layer1 规则分类器 + 80条评测集
│   │   ├── prompts/
│   │   │   └── system_prompt.md  # 系统提示词（6×4决策表 + 15条Few-Shot + 黄金法则）
│   │   └── tests/
│   ├── api/                      # API层
│   │   ├── auth.py
│   │   ├── chat.py               # 对话SSE + 会话管理
│   │   ├── employees.py
│   │   ├── tasks.py
│   │   ├── worklogs.py
│   │   ├── performance.py        # ★ 绩效考核API
│   │   └── export.py
│   ├── core/                     # 分析引擎核心
│   ├── data/                     # 数据加载 + 权限过滤
│   ├── models/                   # SQLAlchemy模型
│   ├── schemas/                  # Pydantic schema
│   ├── services/                 # 业务服务
│   │   └── performance/          # ★ 绩效考核服务模块（6个文件）
│   │       ├── __init__.py
│   │       ├── calculator.py     # 分数计算
│   │       ├── grading.py        # ABCD强制分布评级
│   │       ├── aggregator.py     # 数据聚合
│   │       ├── exporter.py       # Excel导出（v0.3 部门列+排序）
│   │       ├── schema.py         # 数据结构
│   │       └── service.py        # 主服务（build_performance_report + enrich_with_depts）
│   ├── config.py                 # Settings + .env 加载
│   ├── database.py
│   ├── dependencies.py
│   └── main.py
├── data/                         # CSV数据源
│   ├── employees.csv
│   ├── worklogs.csv
│   ├── jira_tasks.csv
│   ├── monthly_attendances.csv    # ★ 月度考勤（绩效计算用）
│   └── performance_review_forms.csv  # ★ 绩效打分表
├── tests/
│   ├── benchmark_tool_routing.py  # Layer1 pytest
│   ├── test_performance_calc.py   # ★ 绩效计算测试
│   ├── test_performance_service.py # ★ 绩效服务测试
│   ├── test_query_performance_tool.py # ★ 绩效工具测试
│   ├── test_performance_tool_gs.py   # ★ 绩效工具黄金集
│   └── test_api_performance.py   # ★ 绩效API测试
├── scripts/
│   └── evaluate_routing_with_llm.py  # ★ Layer2 真实LLM离线评测
├── .env                          # 环境变量（已填 deepseek）
├── .env.example
├── .gitignore                    # 含 generated_reports/ agent_workspace/ 等
├── init_db.py
└── requirements.txt
```

### 3.2 前端目录结构

```
frontend/
├── src/
│   ├── pages/
│   │   ├── Login.jsx             # 登录页
│   │   ├── Chat.jsx              # 智能对话页（核心，含下载卡片）
│   │   ├── Worklogs.jsx          # 工时分析页
│   │   ├── Employees.jsx         # 人员管理页
│   │   ├── Tasks.jsx             # 任务看板页（已修复筛选bug）
│   │   └── Performance.jsx       # ★ 绩效考核看板页
│   ├── components/
│   │   ├── Layout.jsx            # 侧边栏布局
│   │   └── charts/               # ★ ECharts图表组件
│   │       ├── PerformanceDeptABar.jsx    # 各部门A率柱状图
│   │       ├── PerformanceGradePie.jsx    # 评级分布饼图
│   │       ├── PerformanceTop10.jsx       # 总分Top10柱状图
│   │       └── PerformanceWorkHoursHist.jsx # 工时分布直方图
│   ├── context/
│   │   └── AuthContext.jsx       # 认证上下文
│   ├── utils/
│   │   └── api.js                # API封装（含buildQueryString）
│   ├── App.jsx
│   ├── main.jsx
│   └── index.css
├── tailwind.config.js
└── package.json
```

### 3.3 ReAct执行流程

```
用户提问 → thinking状态 → LLM分析 → thought输出 → tool_call
    ↑                                              ↓
    |                                          工具执行
    |                                              ↓
    └────── 下一轮思考 ← tool_result ← tool_result事件

达到最大步数(10)时：兜底逻辑 → 强制LLM基于已有数据生成最终回答
```

SSE事件类型：
- `conversation_id` - 会话ID
- `thinking` - 开始思考
- `thought` - 思考内容
- `tool_call` - 工具调用
- `tool_result` - 工具结果（含 `result.data.file_content_base64` 用于前端下载）
- `thought_final` - 最终思考（即将生成回答）
- `content` - 最终回答内容（逐字符）
- `done` - 完成
- `error` - 错误

### 3.4 绩效Excel导出结构（v0.3）

```
列: A=序号 B=姓名 C=部门 D=任务基数 E=难度系数 F=完成度系数
    G=基础任务分(=100*E*F*0.8) H=额外任务分 I=任务分(=(G+H)*0.7)
    J=季度日均工时 K=工时分(=MAX(0,(J-8)*3+15)) L=总分(=I+K)
    M=评级 N=评价
排序: 默认按 dept_grade（部门升序 + 评级S→D + 同评级总分降序）
高亮: 每个部门首行的部门单元格加黄色底色
冻结: 冻结前两行（表头）
```

---

## 四、已知问题与注意事项

### 4.1 数据现状
- 当前模拟数据中，工时记录数据较少或部分月份为0
- 人员数据：40人，5个二级部门（前端开发部/后端开发部/算法研究部/系统架构部/质量保障部）
- 一级部门均为「研发事业群」
- 任务数据：有JIRA任务数据（724条）
- 绩效数据：2025Q1 全公司 40人，A:8 B:16 C:12 D:4

### 4.2 代理问题
- DeepSeek API调用需使用 `trust_env=False` 避免系统代理干扰
- 已在 `llm_provider.py` 的4处 httpx.AsyncClient 中配置

### 4.3 SSE通信
- 前端使用 EventSource（GET请求）而非 fetch+POST
- 原因：Vite代理对SSE流式POST支持有问题
- Token通过 query 参数传递（EventSource不支持自定义header）
- CORS已在后端配置允许

### 4.4 Tool Call格式
- DeepSeek要求tool_calls格式：`{"id": "...", "type": "function", "function": {"name": "...", "arguments": "JSON字符串"}}`
- 已在 `context_manager.py` 的 `add_assistant_message` 中正确格式化

### 4.5 系统提示词时间变量
- 通过 `{{current_date}}` 等模板变量注入
- 在 `react_executor.py` 的 `_inject_time_variables` 方法中替换
- 支持：当前日期、昨天、本月、上月、今年、去年、季度等

### 4.6 前端下载机制
- export_excel 返回 `file_content_base64`（base64编码的xlsx）
- 前端 Chat.jsx 检测到 `step.result.file_content_base64` 时渲染下载卡片
- 点击下载：atob解码 → Uint8Array → Blob → URL.createObjectURL → 触发<a>下载
- 两个下载入口：消息气泡下方绿色卡片（主入口） + CoT面板工具详情内（次入口）

### 4.7 Layer2 评测已知情况
- 基线准确率约 63.75%，经3轮路由优化后约 82.50%
- EXP-010 等弱"导出"意图的case可能走追问（缺年季参数时属预期行为）
- 失败case集中在边界模糊场景，核心功能路由正确率高

---

## 五、最近迭代记录

### v0.2.0 本轮新增（2026-08-04 共5大项）

**1. 绩效考核全模块**
- 后端 services/performance/ 6个文件（calc/grading/agg/exporter/schema/service）
- query_performance_report 工具（第6个工具，13列 + ABCD强制分布 + 权限过滤）
- 绩效 API + Models + Schemas
- 前端 Performance.jsx 看板页 + 4个 ECharts 图表
- 5 个测试文件（calc/service/tool/gs/api）
- 新增数据：monthly_attendances.csv, performance_review_forms.csv

**2. export_excel 大增强**
- 从单功能（仅工时）扩展为 4 种 data_type：worklogs/employees/tasks/performance
- 绩效导出：C列部门 + 按部门+评级排序（默认dept_grade）+ 部门首行高亮 + 冻结表头
- 新增 sort_by 参数（dept_grade / total）
- 公式列全部保留（G/I/K/L 四列都是=开头）
- 向后兼容 report_type=hours_report

**3. 前端下载按钮**
- Chat.jsx 对话气泡下方新增绿色文件下载卡片（文件名+大小+条数+下载按钮）
- CoT 面板工具详情内也加下载按钮
- 修复 5 个浏览器测试BUG：
  - 工时分析快捷按钮报错（Chat.jsx 快捷按钮参数修正）
  - 任务看板"未知"状态（query_tasks.py _norm 映射issuestatus_name→status）
  - 任务列表无法筛选项目（Tasks.jsx allProjects 状态修复）
  - 绩效看板部门筛选&空数据（前端页面修复）
  - 人员名单快捷按钮报错（参数修正）

**4. 路由优化（3轮）**
- Round 1: react_executor.py 新增 _match_export_query / _match_sql_query + 导出/SQL启发式
- Round 2: system_prompt.md 新增「黄金法则」最高优先级章节
- Round 3: PERF-CONF 混合意图解析（任务完成率→task工具，评级分布→绩效工具）
- 结果：Layer2 准确率 63.75% → 82.50%

**5. 基础设施**
- evaluate_routing_with_llm.py 修复 LLMProvider 实例化错误（→ get_llm_provider()）
- .gitignore 完善（generated_reports/ agent_workspace/ 等）
- Git Tag: v0.2.0

### v0.1.0 基线（之前完成）

1. ReAct架构 + 5个基础工具 + 三层护栏
2. System Prompt F1 语义增强（6×4决策表 + 13条Few-Shot）
3. 工具路由2层评测体系（Layer1 100% / Layer2 dry-run 100%）
4. CoT默认折叠 + 进度条样式
5. 最大步数兜底机制（10轮）
6. 多轮对话上下文 + 会话管理
7. Markdown渲染（表格/标题/代码等）

---

## 六、工具路由两层评测体系速查

```
用户输入
  │
  └─▶ [Layer 1 规则分类器] 路由启发式（零token）
       ├─ KEYWORD_SETS（6工具关键词集）
       ├─ PRIORITY_ORDER：export > perf > tasks > employees > worklogs > sql
       └─ classify_detail() → 仅作为 Pre-flight Hint 注入 system addition，不决定实际调用
            │
            ▼
  [ReAct 循环]  （LLM 自主决策，最多 10 轮）
       │
       ├─ thinking → thought → tool_call（SSE）
       ├─ tool 执行（白名单 + 权限）
       └─ tool_result 回灌（含 file_content_base64）
            │
            ▼
  [Layer 2 真实 LLM 离线评测脚本 evaluate_routing_with_llm.py]
       ├─ 输入：ROUTING_BENCHMARK_CASES（80条）
       ├─ 5 个参数：--dry-run / --sample N / --only-ids a,b,c / --threshold 0.95 / --out-dir
       ├─ 3 个产物：summary.json / confusion_{date}.csv / failed_cases_{date}.md
       └─ exit 0（通过）/ 1（低于阈值）/ 2（运行异常）
```

关键规格：
- 80 条评测集：5 主工具 ×（10 正 + 5 混淆）+ 5 条 SQL
- 0 容忍：`PERF-CONF-001` / `PERF-CONF-002` 路由若到 query_worklogs 即 pytest.fail
- 5 处一致：system_prompt.md 工具名 / Few-Shot / 工具类 name / ToolRegistry 注册名 / KEYWORD_SETS

---

## 七、后续可优化方向

### P0（高价值）
1. **路由准确率继续提升**：从82.5% → 90%+，分析失败case针对性优化提示词
2. **持久化会话**：当前会话存在内存中，重启丢失。可接入数据库或Redis
3. **对话历史列表**：左侧增加会话列表，支持切换历史对话

### P1（中价值）
4. **更多工具**：增加日程查询、邮件发送、审批查询等企业工具
5. **流式思考**：当前思考内容一次性返回，可改为流式输出
6. **反馈机制**：用户对回答点赞/点踩，用于优化

### P2（低价值）
7. **数据填充**：当前工时数据较少，可补充更多模拟数据用于演示
8. **移动端适配**：当前界面以桌面端为主
9. **绩效更多维度**：支持半年/年度考核、多部门对比等

---

## 八、快速重启命令

```bash
# 后端（新开终端）
cd /Users/yangyang/AI/AI-project/enterprise-agent-platform/backend
unset PYTHONHOME PYTHONPATH
/usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload

# 前端（新开终端）
cd /Users/yangyang/AI/AI-project/enterprise-agent-platform/frontend
npm run dev

# 访问
# 前端：http://localhost:3000
# 后端API：http://localhost:8080
# 登录：admin / admin123

# Layer2 评测
cd backend
/usr/bin/python3 scripts/evaluate_routing_with_llm.py
```

---

## 九、Git 版本信息

| Tag | 日期 | 说明 |
|-----|------|------|
| v0.1.0-base | - | 基线版本：5工具 + 路由评测体系 |
| **v0.2.0** | 2026-08-04 | **当前版本**：绩效考核全模块 + 导出增强 + 前端下载按钮 + 5个bug修复 |

```bash
# 回退到基线
git checkout v0.1.0-base

# 查看tag列表
git tag -l

# 基于v0.2.0开新分支开发新功能
git checkout -b feature/xxx v0.2.0
```

---

*本文档由会话自动整理，用于新建会话时快速回忆上下文。新建会话后可让AI先读此文件。*
