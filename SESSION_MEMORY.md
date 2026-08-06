# 项目会话记忆 - 企业内部Agent平台

> 整理时间：2026-07-30
> 最近更新：**2026-08-06（v0.2.0 + 稳定性&防回归补丁 + Windows迁移准备三份文档）**
> 目标位置：`/Users/yangyang/AI/AI-project/enterprise-agent-platform`
> 当前位置：`/Users/yangyang/AI/AI-project/enterprise-agent-platform`
> 基线 Tag：v0.1.0-base
> 当前 Tag：**v0.2.0**（稳定性补丁未打 Tag，代码版本 = v0.2.0 + 8月5日补丁集，等价 v0.2.1-pre）
> 稳定度：**🟢 MVP v0.2 完整可用 + 稳定防回归** —— 6工具 + 绩效考核 + 会话历史 + 反馈系统 + 用户管理 + SSE POST安全版 + 错误分级 + 一键启停脚本 + 跨平台迁移就绪
> ⚠️ **过时信息警示**：本文档 v0.2.0 之前的"LLM配置/后端端口/SSE方式/启动命令/代理配置"5 类条目已于 2026-08-05 集体修正，**读的时候以「二、关键配置」和「五、最近迭代记录」为准**，之前散落的旧说明只保留作历史对照不改。

---

## 一、项目概述

**项目名称**：企业内部Agent平台（Enterprise Agent Platform）
**技术栈**：FastAPI + Uvicorn（后端） + React 18 + Vite 5 + TailwindCSS（前端） + SQLite（数据库） + JWT（认证） + DeepSeek V4 Flash（LLM）
**核心能力**：基于 ReAct 架构的企业人力数据分析 Agent，支持自然语言查询工时/人员/任务/绩效 + Text-to-SQL(admin) + Excel导出 + 会话历史持久化 + 反馈闭环 + 用户管理

### 1.1 已完成功能清单（按时间倒序：最新在上）

| 模块 | 功能 | 状态 |
|------|------|------|
| **🔧 稳定性&防回归补丁（2026-08-05）** | SSE安全升级(GET→POST+Auth Header) / 错误分级auth/param/internal / ASGI死锁修复 / Vite代理target8080→8000 / vite反缓存头+build contenthash / Chat.jsx硬编码API_BASE改为空串走代理 / 前端SSE fetch+ReadableStream / Shell环境变量污染清理+start.sh显式export LLM / 8000+3000端口清理 / 启动start.sh+停止stop.sh一键脚本+4步自检 | ✅ 完成 |
| **🪟 跨平台迁移准备（2026-08-06）** | 3份迁移文档（打包清单/Windows兼容指南/新会话承接） + PowerShell start.ps1/stop.ps1脚本（WINDOWS_COMPAT_GUIDE.md内给出） | ✅ 文档完成 |
| **M2-09 用户管理（admin专属，R1第3模块）** | 后端5新API(create/list/upd/del/重置密码，全Depends(get_current_admin)) / 前端Users.jsx 7列表格+3弹窗 / 18 pytest / 红线：非admin 403×5全过 / admin不能删自己禁用自己 400×3全过 | ✅ 完成 |
| **M2-06 会话历史（R1第1模块）** | conversations+messages表模型+CRUD API / ConversationSidebar组件（折叠在智能对话下方）/ 双栏布局(左列表+右对话区) / 过滤非user/assistant消息避免tool JSON渲染 / 会话标题/重命名/删除 | ✅ 完成 |
| **M4-02 反馈系统闭环UI（R1第2模块）** | 气泡右下点赞/点踩 / 点踩弹出Modal（5类反馈+补充意见）/ Feedback后端CRUD / Feedback.jsx管理后台（admin看全量+筛选+状态更新/employee仅看本人）/ 模型+API+前端全端到端 | ✅ 完成 |
| **一键启停自检** | start.sh（显式export LLM_* → 清端口 → 起uvicorn/Vite → 4步自检health/login/SSE/ViteProxy） / stop.sh（双端口+进程名双杀） | ✅ 完成 |
| **SSE POST 安全版** | chat.py POST /stream + 鉴权从Header读 + 错误分三类带error_type / SSE payload统一封装 / 首字节预读request.body()防ASGI死锁 / Chat.jsx fetch+ReadableStream + Authorization:Bearer / 兼容保留GET /stream（query.token，3个月后下线） | ✅ 完成 |
| **认证体系** | JWT登录、用户/角色表、权限控制（admin/leader/employee） | ✅ 完成 |
| **数据层** | CSV数据加载(5份)、3层权限过滤（admin全/leader部门/employee本人） | ✅ 完成 |
| **分析引擎** | 工时分析、人员分析、核心引擎、绩效计算 | ✅ 完成 |
| **Excel导出** | 报表导出引擎 v0.2（4种data_type + 部门列 + 部门评级排序 + 公式列保留） | ✅ 完成 |
| **LLM Provider** | DeepSeek / Qwen / Mock 三种Provider + httpx默认读取系统代理环境变量 | ✅ 完成 |
| **工具系统** | ToolRegistry + **6个内置工具**（含query_performance_report第6工具） | ✅ 完成 |
| **三层护栏** | 输入侧/执行侧/输出侧安全护栏（白名单+admin限权+敏感脱敏） | ✅ 完成 |
| **ReAct执行器** | SafeReActExecutor + ContextManager + Pre-flight Hint注入 + max_iterations兜底 | ✅ 完成 |
| **System Prompt语义增强F1** | 工具路由判别表(6×4) + 15条Few-Shot + 工具名统一5处 + 黄金法则3条 | ✅ 完成 |
| **绩效考核全模块** | query_performance_report 13列ABCD强制分布 + services/performance/6文件 + Performance.jsx看板4ECharts图 | ✅ 完成 |
| **硬编码降级** | 删force/prompt_missing两个early return，降级为Pre-flight Hint | ✅ 完成 |
| **工具路由2层评测体系** | Layer1 pytest 80条基准100% / Layer2 evaluate_routing_with_llm.py（dry-run 100% / real-LLM 约82.50%） | ✅ 完成 |
| **前端下载卡片** | 消息气泡下方绿色下载卡 + CoT面板内下载按钮（双入口） | ✅ 完成 |
| **前端页面** | 登录/对话/工时/人员/任务/绩效/反馈/用户管理 **共8页面** | ✅ 完成 |
| **CoT展示** | 时间线样式、默认折叠、节点进度条 | ✅ 完成 |
| **Markdown渲染** | 表格/标题/列表/代码块等13种元素完整支持 | ✅ 完成 |
| **时间注入** | 系统提示词自动注入当前日期/昨天/本月/季度等13种相对时间 | ✅ 完成 |
| **query_worklogs 预参数抽取** | react_executor._match_worklogs_query() 支持13种时间表达+部门+人名+视图类型自动抽取，LLM不可用时避免反复追问参数 | ✅ 完成 |

### 1.2 6个内置工具（统一前缀 query_/export_/text_to_）

1. **query_worklogs**（工时查询）- 按部门/时间/视图类型查询工时数据；**新增 _match_worklogs_query 预参数抽取**（13种时间+部门+人名+视图），无LLM也能出结果
2. **query_employees**（人员查询）- 查询人员信息、统计、分布
3. **query_tasks**（任务查询）- 查询JIRA任务数据（_norm映射 issuestatus_name→status / issue_key→key）
4. **query_performance_report ✨（绩效考核查询）** - 季度绩效考核季报表（13列 + A/B/C/D 强制分布 + admin/leader/本人权限）
5. **export_excel（Excel导出）** - 4种data_type：worklogs/employees/tasks/performance
   - performance 支持 `sort_by`：`dept_grade`（部门+评级，默认）/ `total`（总分降序）
   - 绩效表含 C 列部门、部门首行高亮、冻结前两行
   - 公式列全部保留（G/I/K/L 四列都是 = 开头公式字符串）
6. **text_to_sql**（Text-to-SQL）- 自然语言转SQL查询（仅admin可用，执行护栏白名单）

> 工具路由优先级规则（Layer1 KEYWORD_SETS）：`export_excel` > `query_performance_report` > `query_tasks` > `query_employees` > `query_worklogs` > `text_to_sql`
> 关键 0 容忍：任何涉及「绩效考核 / 工时分 / 任务分 / 强制分布 / A档B档」的 query，绝不允许 routing 至 query_worklogs
> 黄金法则（system_prompt.md 最高优先级）：
> 1. 导出即一步：用户说导出/下载，直接一步调用 export_excel，禁止先 query_* 再导出
> 2. 任务完成率用任务工具：用 query_tasks，不要用 query_performance_report
> 3. SQL + 绩效K值：优先用 query_performance_report

### 1.3 配套文档（项目根目录，迁移+新会话必读）

| 文档 | 作用 | 必读时机 |
|------|------|---------|
| `PROJECT_MIGRATION_CHECKLIST.md` | 打包清单 / 11类绝对不能拷的东西 / 机密单独传递 / 3种搬运方式 / Go/No-Go判定 | 拷到Windows机器前 + 刚解压完 |
| `WINDOWS_COMPAT_GUIDE.md` | 三件套安装 / Git Bash alias 补丁 / PowerShell start.ps1+stop.ps1 / 5大坑 / 手动自检命令 / 日志排查顺序 | 解压完装环境+启动时 |
| `NEW_TRAE_SESSION_ONBOARDING.md` | 新 Trae 会话开场白 Prompt 整段复制即可 + 7条过时标记必知 + 6道承接验证题 + 6处防御性注释行号核对 | 启动自检跑通、开新Trae会话前 |
| `PROJECT_TRACKER.md` + `.xlsx` | 56项需求全景追踪表（完成/部分/未开始）/ 用户旅程图 / 7模块工时汇总 / Excel筛选版 | 规划下一步推进什么时读 |
| `SESSION_MEMORY.md`（本文件）| 自动整理版会话记忆 + 代码/配置真实状态（**以本文件最新更新时间的那版为准**） | 新建会话辅助；具体过时配置以「关键配置」+ 承接文档优先 |

---

## 二、关键配置（✅ 当前真实状态！2026-08-05 大改后生效）

> ⚠️ **本节内容优先级高于文档中任何其他散落的旧配置**。凡与下面冲突的，一律以下面为准。

### 2.1 LLM配置（DeepSeek V4 Flash，✅ 真实值）

```
LLM_PROVIDER=deepseek
LLM_API_KEY=sk-3e8c0121e5174231a02cad03a0c677c3
LLM_BASE_URL=https://api.deepseek.com/v1      # 必须带 /v1！少了拼接错
LLM_MODEL=deepseek-v4-flash                   # ✅ 不是 deepseek-chat！V4 Flash 要 reasoning_content 拼接
```

> **关于代理**：llm_provider.py 所有 `httpx.AsyncClient(timeout=60.0)` ✅ **现在是默认 trust_env=True**，不再写 `trust_env=False`。这样系统 HTTPS_PROXY / HTTP_PROXY 环境变量才会生效。之前写 `trust_env=False` 的原因（旧代理干扰）已经通过清理 ~/.zshrc LLM_* 旧导出 + start.sh 显式 export LLM_* 覆盖解决，不需要再关代理了。
> 新增：V4 Flash 返回 `content` 可能为空，只有 `reasoning_content` 有字；DeepSeekProvider.chat() 里已经把 `reasoning_content + content` 拼接起来了，不用外面再处理。

### 2.2 后端真实监听端口（✅ 不是8080！）

- 后端：**`127.0.0.1:8000`**
- 前端 dev：**`127.0.0.1:3000`**
- Vite proxy target：**`http://127.0.0.1:8000`**（在 vite.config.js 写死，不能再改回 8080）

为什么是127.0.0.1 不是 0.0.0.0 / localhost：Vite 和 uvicorn 都显式 host=127.0.0.1，避免 Windows 上默认 IPv6 [::1] 和后端 IPv4 对不上导致登录/代理失败。

### 2.3 SSE 对话接口（✅ 当前首选方式是 POST + Authorization Header）

```
✅ 推荐：POST  http://127.0.0.1:8000/api/chat/stream
   Headers:
     Content-Type: application/json
     Authorization: Bearer <token>        # 安全！token 不进 URL 不被log/代理记录
     Accept: text/event-stream
   Body: {"message": "...", "conversation_id": "<可选，传了就进原会话>"}

⚠️ 兼容保留（不推荐，日志会告警，3个月后下线）：
   GET  http://127.0.0.1:/api/chat/stream?token=<token>&message=...
```

**前端当前真实实现**：frontend/src/pages/Chat.jsx 的 handleSubmit() 用 `fetch(POST) + ReadableStream`，不是 EventSource(GET)。`const API_BASE = ''` 空串，请求走相对路径经过 Vite 代理到 8000，**再没有硬编码 http://localhost:8080** 了。

**错误分级（error_type 字段必带）**：
- `auth` → 401 + 前端：清 localStorage.token，跳 /login
- `param` → 4xx + 前端：消息卡片红色显示"请求错误：xxx"
- `internal` → 5xx + 前端：展开后端返回的 detail 堆栈供排查
- 无 error_type 且 fetch 抛错（ECONNREFUSED/超时等）→ 前端："连接断开，请重试"+ 指数退避重试

**隐蔽修复**：chat.py POST /stream 路由外层，任何 yield 之前先 `await request.body()` 预读到内存，再 return StreamingResponse(...)。不做这个会遇到 ASGI receive/http.request 先被 send 占了、后面 read body 就死锁（SSE 首字节一直不返回）。

### 2.4 启动/停止（✅ 一键脚本优先，不建议手动分开启）

macOS / Linux / Git Bash on Windows：
```bash
# 启动：自动清端口残留 → 显式export LLM_* 覆盖Shell脏变量 → 起前后端 → 4步自检
bash start.sh
# 停止：杀3000/8000端口 + 按命令行片段兜底杀（node vite / uvicorn / python main.py）
bash stop.sh
```

Windows PowerShell（WINDOWS_COMPAT_GUIDE.md §3.3 给出完整脚本）：
```powershell
.\.venv\Scripts\Activate.ps1     # 必须先激活虚拟环境！不然python指到系统python
.\start.ps1                     # 内部自动先调 stop.ps1 清端口
.\stop.ps1
```

start 脚本的 4 步自检（任何一步失败 = 服务没准备好，别直接开浏览器聊）：
1. **health**：GET /health → `status=="ok"` 且 `llm_provider=="deepseek"`（不是mock/custom！）
2. **login**：POST admin/admin123 → 拿到非空 access_token
3. **SSE POST**：POST /api/chat/stream（带Bearer）读 5s → 必须收到 conversation_id 事件
4. **Vite proxy**：POST 3000:/api/auth/login（走代理）→ 返回 token，证明 3000→8000 链路打通

### 2.5 Python/Node 虚拟环境与依赖（✅ 真实路径）

```bash
# 后端（项目根下建，backend/ 同级；不是 backend/venv！）
py -3 -m venv .venv          # Windows
# macOS: python3 -m venv .venv
pip install -r backend/requirements.txt
python backend/init_db.py    # 建SQLite库+默认3用户

# 前端
cd frontend
npm install                  # 必须用 package-lock.json 锁版本；package-lock.json 别删
```

### 2.6 测试账号（演示用，没改）

| 用户名 | 密码 | 角色 | 数据权限边界 |
|--------|------|------|------------|
| admin | admin123 | 管理员 | 全公司数据 + Text-to-SQL + query_performance_report 全量 + 用户管理全权限 |
| zhangsan | zs123456 | 部门主管（后端开发部） | 本部门所有人员的工时/任务/绩效 |
| lisi | ls123456 | 普通员工 | 仅本人数据（绩效只返回本人1行，工时只有自己的填报） |

### 2.7 pytest / Layer2 评测命令

```bash
# pytest 全量（macOS / Windows 都一样，.venv 已激活的情况下）
cd backend
python -m pytest -q           # 应该 100+ passed（含用户管理新18条、绩效5+条等）

# Layer2 评测脚本
python scripts/evaluate_routing_with_llm.py                 # 真实LLM全量
python scripts/evaluate_routing_with_llm.py --dry-run       # 伪LLM，不花token，100%过
python scripts/evaluate_routing_with_llm.py --only-ids PERF-CONF-001,EXP-002
```

---

## 三、项目架构

### 3.1 后端目录结构（新增 2026-08 用户/反馈/会话 + performance 模块）

```
backend/
├── app/
│   ├── agent/                      # Agent核心层
│   │   ├── llm_provider.py         # DeepSeek/V4 Flash已适配reasoning_content；trust_env默认True
│   │   ├── tool_registry.py        # 工具注册中心（白名单+权限注入）
│   │   ├── context_manager.py      # 对话上下文管理 + add_system_addition
│   │   ├── react_executor.py       # SafeReActExecutor + 预参数抽取_match_worklogs_query
│   │   ├── guardrails/             # 三层护栏（input/execution/output）
│   │   ├── tools/                  # 6个内置工具
│   │   │   ├── query_worklogs.py   # 工时查询 + __13种时间预参数抽取__
│   │   │   ├── query_performance.py # ★ 绩效考核查询（13列+ABCD强制分布）
│   │   │   ├── export_excel.py     # ★ v0.2: 4种data_type + 部门列 + 公式列保留
│   │   │   └── routing_heuristic.py # Layer1 规则分类器 + 80条评测集
│   │   └── tests/                  # Agent 单测（llm_provider/react_executor/tool_registry等）
│   ├── api/                        # API层
│   │   ├── chat.py                 # ★ 对话SSE：POST /stream（主）+ GET /stream（兼容）+ 错误分级3类
│   │   ├── employees.py / tasks.py / worklogs.py / performance.py
│   │   ├── export.py               # export_excel HTTP端点
│   │   ├── feedback.py             # ★ 反馈CRUD（M4-02）
│   │   └── 👉 用户API已在auth.py / user_service.py 扩展（create/list/upd/del/重置密码，admin-only）
│   ├── core/                       # 分析引擎核心
│   ├── data/                       # CSV加载 + 3角色PermissionFilter
│   ├── models/                     # SQLAlchemy模型：新增 User / Conversation / Message / Feedback
│   ├── schemas/                    # Pydantic schema
│   ├── services/
│   │   ├── performance/            # 绩效考核服务（calc/grading/agg/exporter/schema/service 6文件）
│   │   ├── auth_service.py
│   │   ├── chat_service.py
│   │   ├── feedback_service.py
│   │   └── user_service.py         # ★ 用户管理业务逻辑（M2-09）
│   ├── config.py                   # Settings + .env 加载（env_file优先，显式LLM_*覆盖）
│   ├── database.py
│   ├── dependencies.py             # get_db / get_current_user / get_current_admin
│   └── main.py                     # 入口；/health 返回 status/llm_provider/llm_model/llm_base_url/llm_api_key_last4
├── data/                           # ★ 5份CSV（少了演示就空）
│   ├── employees.csv  worklogs.csv  jira_tasks.csv
│   ├── monthly_attendances.csv  performance_review_forms.csv
├── tests/                          # pytest 全量（100+用例）
│   ├── benchmark_tool_routing.py   # Layer1 80条基准（100%）
│   ├── test_user_management.py     # ★ M2-09用户管理 18条（admin-only + 自删自禁用红线）
│   ├── test_conversation_api.py  test_chat_persistence.py  test_feedback_service.py  等
│   └── performance 专项5文件（calc/service/tool/gs/api）
├── scripts/
│   ├── evaluate_routing_with_llm.py # Layer2 真实LLM评测
│   └── seed_demo_data.py           # （待完善）Faker生成更多演示数据
├── .env                            # 环境变量（见 §2.1，别进Git）
├── .env.example                    # 模板（无真实key）
├── pytest.ini
├── init_db.py                      # 建库+默认3用户
└── requirements.txt
```

### 3.2 前端目录结构（新增 会话侧栏/反馈/用户/绩效图）

```
frontend/
├── src/
│   ├── pages/
│   │   ├── Login.jsx / Chat.jsx         # ★ Chat.jsx: POST SSE + fetch + ReadableStream + AbortController
│   │   ├── Worklogs.jsx / Employees.jsx / Tasks.jsx
│   │   ├── Performance.jsx              # ★ 4个ECharts图 + 部门筛选 + 导出Excel
│   │   ├── Feedback.jsx                 # ★ M4-02 反馈管理后台（admin/employee不同视图）
│   │   └── Users.jsx                    # ★ M2-09 用户管理（admin-only，7列表格+3弹窗）
│   ├── components/
│   │   ├── Layout.jsx                   # 侧边栏布局（双栏：左导航7入口 + 右内容）
│   │   ├── ConversationSidebar.jsx      # ★ 会话历史列表（折叠在「智能对话」下）
│   │   └── charts/                      # 4个 Performance ECharts
│   ├── context/AuthContext.jsx          # JWT 存 localStorage + 路由守卫 PrivateRoute
│   ├── utils/api.js                     # REST 请求封装（buildQueryString）
│   ├── App.jsx  main.jsx  index.css
├── vite.config.js                       # ★ proxy target:127.0.0.1:8000；dev server Cache-Control:no-store；build文件名contenthash
├── package.json + package-lock.json     # 锁版本；package-lock.json 必须拷到Windows
├── tailwind.config.js  postcss.config.js  index.html
```

### 3.3 ReAct执行 + SSE事件流（✅ 当前真实实现）

```
用户输入（POST JSON body，token 在 Authorization:Bearer）
    │
    ▼
chat.py POST /stream
  ├─ 外层先 await request.body() 预读缓存（ASGI死锁必做！）
  ├─ 先 yield stream_start（保证SSE首字节不卡TCP层）
  ├─ 手动从 request headers 抽 raw_token → _get_user_from_token（不Depends，避免生成器作用域Depends被当字符串）
  ├─ 校验 body → ChatRequest(...)
  └─ event_generator：
        conversation_id 事件 ↓★（前端拿到存localStorage，后面的轮次带回来就进同一个会话）
        thinking → thought → tool_call（SSE流式逐步吐）
              ↓ tool 执行（白名单+admin限权 + 3护栏）
        tool_result（可能含 file_content_base64 → 前端渲染下载卡）
        ... 最多10轮，到顶则兜底收敛 ...
        thought_final → content（流式逐字符）→ done
        或 error{error_type:"auth|param|internal", message:"..."}
```

9+1 种事件：`conversation_id / stream_start / thinking / thought / tool_call / tool_result / thought_final / content / done` + `error`（带 error_type）

### 3.4 绩效Excel导出结构（v0.3，没变）

```
A=序号 B=姓名 C=部门 D=任务基数 E=难度系数 F=完成度系数
G=基础任务分(=100*E*F*0.8)  H=额外任务分  I=任务分(=(G+H)*0.7)
J=季度日均工时  K=工时分(=MAX(0,(J-8)*3+15))  L=总分(=I+K)  M=评级  N=评价
排序：默认 dept_grade（部门升序 + 评级S→D 同一评级总分降序）
高亮：部门首行C列单元格黄色
冻结：前两行（表头）
公式：G I K L 四列 Excel 公式字符串，以 = 开头（不是算好的数值！）
```

---

## 四、已知问题与注意事项（✅ 更新版：已解决条目划掉，新增待解决条目）

### 4.1 数据现状
- 当前模拟数据中，工时记录部分月份为 0 / 数据稀疏（演示效果差）→ **对应 M3-07 / M4-04 Faker 脚本，P1 未开始**
- 人员 40 人，5 二级部门（前端/后端/算法/系统架构/质量保障），一级部门 = 研发事业群
- 任务 JIRA 724 条，CSV 缺少"负责人"字段 → 部门主管视角任务看板无法按本部门过滤（M2-08 T4 的老问题）
- 绩效 2025Q1 全公司 40 人，分布 **A:8 B:16 C:12 D:4**（强制分布正确）

### 4.2 LLM 代理 & Shell 环境变量（✅ 已解决 + 防御性处理写进start.sh）
- ~~旧：DeepSeek 必须 trust_env=False 避系统代理~~ → **现在**：llm_provider.py 全部恢复 trust_env=True（允许系统代理生效），旧 Shell 里冲突的 LLM_PROVIDER/custom 等 4 个变量已在 ~/.zshrc 注释；且 **start.sh 启动前显式 export LLM_* 四个**（Shell同名变量优先级最高，但显式写覆盖就不会污染）

### 4.3 SSE通信（✅ 已从 EventSource GET 全面升级为 POST）
- ~~旧：EventSource(GET)+ token 放 query 参数~~ → **现在**：前端 fetch(POST) + ReadableStream，token 走 Authorization:Bearer Header。GET/query.token 只作兼容保留（会打告警日志，3个月后下线）。Vite 代理 POST SSE 实测没问题（早期担心的坑实际上是 target 配错成 8080 的锅）。

### 4.4 ASGI SSE 首字节死锁（✅ 已解决）
- StreamingResponse 生成器开始 yield 之后，再 await request.json() / request.body() 会卡死（ASGI receive 和 send 顺序）。解决：chat.py POST /stream 路由外层 **先 `await request.body()` 读完再开流式响应**。

### 4.5 前端缓存命中旧代码导致"明明改了还没生效"（✅ 已防）
- vite.config.js dev server 加 5 条反缓存头（Cache-Control/Pragma/Expires/Surrogate-Control: no-store）；生产 build 产物文件名加 contenthash。
- 仍然遇到时：**Shift + 刷新按钮（硬刷新）**，或 DevTools 勾选 Disable cache。

### 4.6 Tool Call 格式（DeepSeek 要求 arguments 必须 JSON 字符串，不是对象）
- 已在 context_manager.add_assistant_message 正确格式化。

### 4.7 系统提示词时间变量（13种：当前日、昨天、本周、本月、上月、Q1-Q4、今年、去年 等）
- react_executor._inject_time_variables 做替换。

### 4.8 前端下载机制（双入口）
- export_excel 返回 file_content_base64 → Chat.jsx 检测 step.result.file_content_base64 → 渲染绿色下载卡 + CoT面板工具详情下载按钮。
- 具体：atob → Uint8Array → Blob(type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") → URL.createObjectURL → <a download> 触发。

### 4.9 Layer2 评测真实情况
- 基线 dry-run 100%；真实 LLM 约 82.50%；EXP-010 弱"导出"意图缺参数时走追问是预期行为，不是错。

### 4.10 ⚠️ 未解决（迁移后 P0/P1 推进）
- **P0-1 pytest E2E 烟雾**：登录→POST SSE拿conversation_id→3条错误分级断言（auth/param/param）→ 无
- **P0-2 输入框"发送中"禁用态 + 取消发送**：AbortController 已挂在 Chat.jsx abortRef.current，差 UI（发送中灰按钮+输入框disabled + 显示红字"取消发送"点击abort）
- **P0-3 日志分级+Rolling**：uvicorn.log 现在覆盖写、无级别，RotatingFileHandler + INFO/ERROR 分流没做
- **P1 会话内存→DB/Redis**：_conversations 现在还在内存（虽然会话持久化表已写，API也有，但运行时热数据仍先落内存dict，LRU 100），重启老会话在表中但热字典没有 → 需换成启动时从 DB load
- **P1 移动端适配**：当前纯桌面端，响应式未做；企业移动端场景占 40%
- **P1 M4-04 Faker seed**：工时/任务数据稀疏，演示效果差
- **P2 反馈闭环（提示词优化）**：点赞/点踩 API 已跑通，前端也接了 UI，但还没导出失败 case → 做 Prompt 优化的闭环

---

## 五、最近迭代记录（倒序）

### 🔸 2026-08-05~06 稳定性 & 防回归 & 迁移准备（非正式Tag，代码版本等价 v0.2.1-pre）

本次补丁解决了 **macOS 本地演示链路不通 → 完全跑通 → 可跨平台迁移** 的所有遗留问题（约 12 个点），是项目从"功能可用"进入"稳定可交付可迁移"状态的关键迭代。

**第1组：LLM/Shell 环境变量污染根治**
- ~/.zshrc L63-70 旧的 `export LLM_PROVIDER=custom` / LLM_MODEL=custom / LLM_BASE_URL 等 4 行 **已注释**（备份为 .zshrc.bak_20260403）。这是"明明 backend/.env 写对了，结果 /health 还是 llm_provider=custom"的根本原因（Shell 变量优先级高于 .env）。
- start.sh 启动前**显式 export LLM_PROVIDER/BASE_URL/MODEL/API_KEY** 四个（读自 backend/.env），作为最后一道防线防脏变量。

**第2组：Vite 代理 + 端口历史遗留（8080→8000）**
- vite.config.js 的 proxy.target 从 `http://localhost:8080` → **`http://127.0.0.1:8000`**；server.host = `127.0.0.1`（避免 IPv6 [::1] 默认回环和后端 IPv4 错配）。
- Chat.jsx 原来硬编码 `const API_BASE = 'http://localhost:8080'` → `const API_BASE = ''`（空串，走相对路径经 Vite 代理）。这是"登录通了但聊天时一直连接断开"的根因（SSE请求直接打到无服务的 8080）。
- vite.config.js dev server 加反缓存头（Cache-Control/Pragma/Expires/Surrogate-Control = no-store 一套）+ build.rollupOptions output 文件名 contenthash。

**第3组：SSE 安全升级（EventSource GET → fetch POST）**
- chat.py 新增 **POST /api/chat/stream**（推荐）：
  - token 从 `Authorization: Bearer` Header 取，不再出现在 URL
  - error 事件统一加 `error_type` 字段（auth/param/internal）
  - 路由外层先 `await request.body()` 预读缓存 → **ASGI 首字节死锁必做**
  - 鉴权改为手动 `_extract_raw_token(request)` → `await _get_user_from_token(raw_tok, db)`（避免在 StreamingResponse 生成器内部 Depends(get_current_user) 被当成字符串 rsplit 出错）
  - 兼容保留 GET /stream?token=xxx（读取 query.token，不推荐，会打告警，3个月后下线）
- Chat.jsx：EventSource 全部删除 → 换 fetch(method:'POST') + ReadableStream + getReader() + TextDecoder 逐行解析 SSE。abortRef.current = new AbortController() 已接入（取消发送功能 UI 上还差一步）。
- 错误分级前端逻辑：
  - response.status == 401 或 error.error_type=="auth" → localStorage.clear("token/user") + navigate('/login')
  - 4xx + error_type=="param" → 消息气泡下方红色"请求错误：{message}"
  - 5xx 或 error_type=="internal" → 展开后端 detail（堆栈）方便排
  - fetch throw（不是 HTTP response）→ "连接断开，请重试" + 指数退避重试

**第4组：一键启停 + 自检**
- start.sh（项目根）：
  0) 调用 stop.sh 清 3000/8000 端口残留
  1) 显式 export 4 个 LLM_*（读 backend/.env）
  2) 启 uvicorn 8000（--host 127.0.0.1 --reload-dir app，存 pidfile .runtime_backend.pid，写 uvicorn.log）
  3) 启 Vite 3000（-- --host 127.0.0.1 --port 3000，存 pidfile，写 vite.log）
  4) 自检 × 最多 3 次：① health（llm_provider 必须 deepseek）② login 取 token ③ SSE POST + Bearer 5s 内收 conversation_id ④ Vite proxy 3000→8000（POST /api/auth/login）
  全过打印"完成 🚀"+ PID / 日志路径；失败 tail 40 行两份 log 退出码非0。
- stop.sh：先按端口（lsof -nP -iTCP:PORT -sTCP:LISTEN -t → kill 子进程）杀，再按进程名片段兜底杀（pgrep -f "node.*vite"/"uvicorn.*app.main"/"python main.py" → pkill）。
- **Windows 对应版本**（项目根不放脚本文件，避免和 bash 同名冲突）：WINDOWS_COMPAT_GUIDE.md §3.2 stop.ps1 / §3.3 start.ps1，直接 Copy & Paste 存成文件即可（内容和 bash 版行为等价，端口清理 2 重兜底、自检 4 步一致、日志路径一致）。

**第5组：query_worklogs 预参数抽取（LLM 不可用时防追问死循环）**
- react_executor.py 新增 `_match_worklogs_query(user_input)` → 正则匹配 13 种时间表达（本月/上月/Q1/2025Q1/昨天/近7天/2025-03/2025-03-01~2025-03-31 等）+ 部门名（5个去重枚举）+ 人名（从 employees.csv Name 列取，先全名再去前缀）+ 视图类型（汇总/明细）。
- ReActExecutor 启动推理前如果 route 命中 query_worklogs 且 LLM 不可用（health 说 llm_provider==mock 或超时降级），直接用预抽取的参数构造一次工具调用返回结果，不会反复追问"请告诉我查询的时间范围/部门/人员"。

**第6组（2026-08-06）：跨平台迁移三件套文档**
- `PROJECT_MIGRATION_CHECKLIST.md`：打包清单（什么必须拷 / 11类绝对不能拷：venv node_modules *.db __pycache__ *.log .runtime_*.pid frontend/dist Trae memory目录等）/ 机密单独传（backend/.env 必须密码箱/邮件单独走，别进压缩包别进Git）/ 3种搬运方式（Git私有仓库⭐⭐⭐⭐⭐最稳 / 压缩包 / rsync）/ §3 拷贝完整性 PowerShell 一键检查 / §4 已完成&未完成任务速览 / §5 Go/No-Go 5项判定。
- `WINDOWS_COMPAT_GUIDE.md`：Git for Windows + Python 3.11/3.12 + Node.js 20 LTS 三件套安装顺序（装完一个关所有终端PATH才生效）+ Python 千万别选 Microsoft Store 版（PATH 坑多）/ 路线A：Git Bash 直接 `bash start.sh`（推荐，只需一次性加 ~/.bashrc lsof/pgrep/pkill/python3 alias）/ 路线B：PowerShell 党用 start.ps1 / stop.ps1。§4 Windows 90%+ 会踩的 5 大坑：① venv 没激活（最常见）② backend\\.env 存成 .env.txt ③ Vite 3000 被占→自动跳3001 ④ PowerShell curl == Invoke-WebRequest 别名坑 ⑤ Defender 防火墙弹框点了取消→ python/node 被拦。§5 手动自检 4 条 curl.exe 命令（独立于启动脚本，排错时直接逐条跑）。§6 固定排查顺序：后端看 backend\uvicorn.log → 前端 vite.log → 401 查 error_type=auth → 5xx 复制 detail。
- `NEW_TRAE_SESSION_ONBOARDING.md`：**新开 Trae 会话 最 重 要 的 一 份 文 档**。使用方法：Windows 验证完 4 步自检 + 浏览器手动聊一句"你好"没问题 → 打开新 Trae → 把项目文件夹设为工作目录 → 把 §2 "开场白 Prompt"（--- 之间整段）复制粘贴发给新 Agent → 它汇报承接完用 §3 6 道验证题考它（后端端口？SSE方式？/health字段？ASGI死锁修法？error_type？Windows启动命令？）→ **6 题全对才意味着 Trae 真的承接上了，没读 SESSION_MEMORY 的旧配置。** 错 ≥ 2 条 → 把 §2 的 7 条过时标记逐条高亮重发。§4 列出了代码里 6 处"新人最容易误改回去"的防御性注释和精确行号（chat.py POST预读body / stream_start首字节 / 手动鉴权不走Depends / Chat.jsx API_BASE空串 / fetch POST / vite.config.js proxy:127.0.0.1:8000+no-cache），迁移后一眼核对代码版本对不对。

---

### 🔸 v0.2.0（2026-08-04，正式 Tag）
> 历史版本，详见下面 §v0.2.0 本轮新增 5 大项（绩效考核 / export_excel 增强 / 前端下载卡 / 路由优化3轮 / 基础设施）。下面内容和项目 Tag v0.2.0 一致，不再重复改。

**1. 绩效考核全模块**
- 后端 services/performance/ 6个文件（calc/grading/agg/exporter/schema/service）
- query_performance_report 工具（第6个工具，13列 + ABCD强制分布 + 权限过滤）
- 绩效 API + Models + Schemas
- 前端 Performance.jsx 看板页 + 4 个 ECharts 图表
- 5 个测试文件（calc/service/tool/gs/api）
- 新增数据：monthly_attendances.csv, performance_review_forms.csv

**2. export_excel 大增强**
- 单功能（工时）→ 4 data_type: worklogs/employees/tasks/performance
- 绩效导出：C列部门 + 按部门+评级排序（默认dept_grade）+ 部门首行高亮 + 冻结表头
- sort_by 参数（dept_grade / total）
- 公式列全部保留（G/I/K/L 四列都是=开头）
- 向后兼容 report_type=hours_report

**3. 前端下载按钮**
- Chat.jsx 对话气泡下方绿色下载卡片（文件名+大小+条数+下载按钮）
- CoT 面板工具详情内下载按钮
- 5 个浏览器BUG修复（工时快捷按钮/任务status映射/任务筛选项目/绩效看板部门筛选/人员快捷按钮）

**4. 路由优化（3轮）**
- Round 1: react_executor.py _match_export_query / _match_sql_query
- Round 2: system_prompt.md 「黄金法则」最高优先级
- Round 3: PERF-CONF 混合意图解析（任务完成率→task；评级分布→绩效）
- Layer2 准确率 63.75% → 82.50%

**5. 基础设施**
- evaluate_routing_with_llm.py get_llm_provider() 修复
- .gitignore 完善
- Tag v0.2.0

### 🔸 v0.1.0 基线（之前完成）
ReAct 架构 + 5基础工具 + 3护栏 + Prompt F1 + 2层评测 / CoT折叠 / 10步兜底 / 多轮会话 / Markdown渲染 等。

---

## 六、工具路由两层评测体系速查（无变化）

```
用户输入 → [Layer1 规则分类器 routing_heuristic.classify_detail()]
              ├─ KEYWORD_SETS（6工具关键词集）
              ├─ PRIORITY_ORDER：export > perf > tasks > employees > worklogs > sql
              └─ 仅作为 Pre-flight Hint 注入 system addition，不决定实际调用
                    ↓
         [ReAct 循环（最多10轮，SafeReActExecutor）]
                    ↓
         [Layer2 evaluate_routing_with_llm.py 离线评测（80条基准集）]
              ├─ 参数：--dry-run / --sample N / --only-ids / --threshold 0.95 / --out-dir
              ├─ 产物：summary.json + confusion_DATE.csv + failed_cases_DATE.md
              └─ exit 0(通过) / 1(低于阈值) / 2(运行异常)
```
- 0容忍：PERF-CONF-001 / 002 → pytest.fail（绝对不能路由到 query_worklogs）
- 5处一致：system_prompt.md 工具名 / Few-Shot / 工具类 name / ToolRegistry 注册名 / KEYWORD_SETS 枚举

---

## 七、后续可优化方向（✅ 真实待办，已对齐 PROJECT_TRACKER.md 56项需求表 §3.0）

### P0（高价值/阻塞稳定性，最先做）
1. **pytest 烟雾 E2E**：登录 → POST SSE 5s 拿到 conversation_id → 断言 error_type 3 条（无token→auth / 空body→param / 非法JSON→param）。对应 M7-01。
2. **输入框发送中禁用态 + "取消发送" UI**：Chat.jsx AbortController 已接，只差 UI。对应 M1-08 / M2-04 延伸。
3. **日志分级 + RotatingFileHandler**：现在 uvicorn.log 覆盖写、无级别、无轮转。对应 M7-02/M6。
4. **SSE 重连 + conversation_id 续传**：断网后前端根据 lastEventId / conversation_id 续历史，不要重新建会话。对应 M1-08。

### P1（本月做，ROI高）
5. **会话热字典换成从 SQLite 启动时加载**（现在运行时还先看内存 dict，重启就没热缓存，虽然持久化表已经存了 API 也能查）。对应 M1-09 / M4-01。
6. **query_worklogs 预参数抽取 → 也给 query_performance_report / query_employees 加同款**（现在只有工时工具做了）。
7. **错误分级 UI 颜色区分**：401=蓝（请重新登录）、4xx param=黄（请求错误）、5xx internal=红（后端异常）、网络断=灰（连接断开）。对应 M2-11 UI 体验补全。
8. **M4-04 seed_demo_data.py**：Faker生成 12 个月×40人满工时 + JIRA任务补负责人字段 + 员工加联系方式/入职日期。对应 M3-07 / M4-04。
9. **M2-11 移动端响应式**（Tailwind 断点 sm/md/lg + 侧栏汉堡菜单 + 输入框固定键盘上方）。
10. **M2-12 图表可视化**（工时页部门柱状图+月度趋势折线 / 人员页职级饼图+部门分布 / 任务页项目柱+状态堆叠；绩效现在已经有4图，其他页面还空着）。
11. **M2-14 登录体验**（记住用户名 / 回车直接登录 / 密码明/暗文切换 / 失败友好提示）。

### P2（下季度做）
12. **反馈闭环接入Prompt优化工作流**：负面反馈 Semantic 聚类 → TOP 自动生成 Bug单 / Prompt优化建议。
13. **M1-10 企业工具扩展**：飞书日程 / 审批 / 邮件 / 组织架构树。
14. **M4-05 SQLite → PostgreSQL 迁移**（>20 用户必做，SQLite 并发写差 + JSON字段才好用）。
15. **M6-01/02/03 生产化**：Docker Compose + Nginx + HTTPS + supervisor/pm2 进程守护。
16. **M3-09 Text-to-SQL 预览 + 只读 + 行数上限**（当前 admin 一说就直接执行，没给用户看一眼 SQL 再点确认的机会，必须补）。
17. **GET /stream 兼容下线**：打 3 个月告警日志 → 删路由。
18. **移动端 PWA**：添加到桌面 + Service Worker 离线缓存基础页面。

### P3（长期有空做）
19. **RAG 知识库**（HR政策/员工手册向量化 → Top-K 注入 → 引用溯源）。
20. **工作流画布编排**（LangGraph/LangFlow 风格：多步自动化 + 人工确认节点）。
21. **M5 Refresh Token 双 Token + SSO / OAuth2**。

---

## 八、快速重启命令（✅ 当前真实版，别用 §八 原来的8080！）

### macOS / Linux / Git Bash on Windows
```bash
cd /path/to/enterprise-agent-platform
bash start.sh          # 推荐；自动清端口+显式LLM变量+自检×4
# bash stop.sh         # 要停就跑这个

# 想手动看日志
tail -n 80 backend/uvicorn.log
tail -n 80 frontend/vite.log
```

### Windows PowerShell
```powershell
cd D:\code\enterprise-agent-platform
.\.venv\Scripts\Activate.ps1
.\start.ps1            # 先调 stop.ps1 清端口 → 启动 → 自检
# .\stop.ps1

# 手动看日志
Get-Content backend\uvicorn.log -Tail 80
Get-Content frontend\vite.log -Tail 80
```

### 手动自检 4 条（排错必备，跨平台通用，都用 curl.exe 避别名）
```powershell
# ① health 看 LLM provider 对不对
curl.exe --noproxy "*" -sS http://127.0.0.1:8000/health | ConvertFrom-Json | Format-List
#   status=ok 且 llm_provider=deepseek（绝对不能是 mock/custom！）

# ② 登录拿 token
$token = (curl.exe --noproxy "*" -sS -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"admin123"}' | ConvertFrom-Json).access_token
$token.Substring(0,20)

# ③ POST SSE + Bearer（读5s，必须收到 conversation_id）
curl.exe --noproxy "*" -N --max-time 5 -X POST http://127.0.0.1:8000/api/chat/stream -H "Content-Type: application/json" -H "Accept: text/event-stream" -H "Authorization: Bearer $token" -d '{"message":"hi"}'

# ④ Vite proxy 3000→8000
curl.exe --noproxy "*" -sS -X POST http://127.0.0.1:3000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"admin123"}' | ConvertFrom-Json
#   access_token 有值 = 代理链路通
```

### pytest / Layer2 评测
```bash
cd backend
python -m pytest -q                         # macOS/Windows 一样，.venv 激活后
python scripts/evaluate_routing_with_llm.py --dry-run
```

访问：
- 前端：**http://127.0.0.1:3000**（别用 localhost，避免 IPv6 坑）
- 后端健康：**http://127.0.0.1:8000/health**
- 登录：admin / admin123

---

## 九、Git 版本信息（✅ 补了2026-08稳定性补丁）

| Tag | 日期 | 说明 |
|-----|------|------|
| v0.1.0-base | - | 基线：5工具 + 路由评测体系 |
| **v0.2.0** | 2026-08-04 | 绩效考核全模块 + export_excel v0.2 + 前端下载卡 + 路由3轮 + 5个浏览器Bug |
| **(无Tag) v0.2.1-pre稳定性补丁集** | 2026-08-05 | SSE POST+Bearer+错误分级 / ASGI死锁修复 / Vite 8080→8000+反缓存头 / Shell变量污染根治 / 一键启停start.sh+stop.sh+4步自检 / query_worklogs预参数抽取 / Chat.jsx API_BASE空串+fetch POST |
| **(无Tag) 迁移准备** | 2026-08-06 | PROJECT_MIGRATION_CHECKLIST + WINDOWS_COMPAT_GUIDE + NEW_TRAE_SESSION_ONBOARDING 三份文档 |

> 💡 建议：迁移到 Windows 前，在 macOS 上打一个 `git tag v0.2.1-migration-ready`，把稳定性补丁+迁移文档一起标进去，后面Windows上回退/对照更清晰。

```bash
# 打迁移Tag（建议）
git add -A
git commit -m "v0.2.1-pre: 稳定性补丁 + Windows迁移准备三件套文档"
git tag v0.2.1-migration-ready
```

---

## 十、迁移到新电脑 / 新开 Trae 会话的"一句话行动清单"

> 每次迁移、每次开新 Trae 会话，按顺序核对一遍（比读全文快 10 倍）。

1. **移文件** → 按 `PROJECT_MIGRATION_CHECKLIST.md` §0/1/2 做（别拷 venv/node_modules/.db；backend/.env 单独传）；§3 PowerShell 跑完整性检查 → §5 Go/No-Go 5 项全过。
2. **装环境** → `WINDOWS_COMPAT_GUIDE.md` §0 三件套（Git/Python/Node）+ §1 venv + npm install + init_db.py。
3. **启服务** → 路线A Git Bash `bash start.sh` 或 路线B PowerShell `.\start.ps1` → 等打印"完成 🚀"（4步自检）。
4. **手动聊一句** → 127.0.0.1:3000 → admin/admin123 → 输入"你好" → 流式 markdown 回复 + 不点规则模式/不断开。
5. **新开 Trae** → 把项目文件夹设为工作目录 → 复制 `NEW_TRAE_SESSION_ONBOARDING.md` §2 整段开场白发给 Agent → §3 6 道验证题 **全对** → 才能让它动手干活。
6. **核对代码防御性注释** → §4 6 处精确行号（chat.py / Chat.jsx / vite.config.js）都在 → 版本就对了，再推进 P0 三件套（pytest烟雾 / 取消发送 / 日志Rolling）。

---

*本文档由会话自动整理 + 2026-08-06 手工同步所有稳定性/迁移变更。新建会话时建议优先让 Agent 先读「NEW_TRAE_SESSION_ONBOARDING.md §2」作为真实配置入口，再读本文件作为背景。*
