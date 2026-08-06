# 新 Trae 会话承接模板 & 首次验证清单

> 配套文档：`PROJECT_MIGRATION_CHECKLIST.md`（打包清单，必须先确认全部通过）
> 配套文档：`WINDOWS_COMPAT_GUIDE.md`（Windows 环境安装 + 启动脚本替代方案，必须已经跑通 start 自检）

这份文档的目的：**你把项目拷到 Windows，打开一个全新的 Trae 会话（没有任何之前的上下文），只要把第 2 节 "开场白 Prompt" 整段复制粘贴发给新 Agent，它就能无缝承接当前所有进展，不会重复踩坑、不会改过时的配置、不会误以为还在 8080 端口。**

---

## 1. 迁移到 Windows 后，新开 Trae 会话前你必须先做的事（开 Agent 之前！）

1. 已按 `PROJECT_MIGRATION_CHECKLIST.md` 第 3 节跑过"拷贝完整性"检查，Go/No-Go 判定是 **Go**。
2. 已按 `WINDOWS_COMPAT_GUIDE.md` 装好 Git / Python 3.11+ / Node.js 20 LTS。
3. 已在项目根：建 `.venv` → 激活 → `pip install -r backend\requirements.txt`；`frontend\npm install`；`python backend\init_db.py`。
4. **已跑过一次启动脚本，4 步自检全过**（路线 A：Git Bash `bash start.sh` / 路线 B：PowerShell `.\start.ps1`，最后都打印了 "完成 🚀"）。
5. 浏览器手动打开 `http://127.0.0.1:3000/` 用 `admin / admin123` 登录，发 "你好"，收到了流式 markdown 回复（不是规则模式、不是连接断开）。

> ⚠️ 如果上面 1-5 任何一步还没跑通，**先别开新 Trae 会话改代码**，先按 WINDOWS_COMPAT_GUIDE.md 把自检跑通。因为新 Agent 一上来如果发现服务状态不对，会花大量时间重新排查，等于你把迁移的成本又转嫁了一次。

---

## 2. 新 Trae 会话的"开场白 Prompt"（直接整段复制粘贴，别改）

> 用法：在 Windows 上打开新 Trae → 把项目文件夹设为工作目录 → 第一句就是把下面这段发给它。
> 建议复制 "---" 之间的全部内容。

---

你现在承接的是一个**企业内部人力数据分析 Agent** 项目的 Windows 开发环境，当前版本是 **v0.2.0 + 稳定性&防回归补丁**。请先完整阅读以下上下文，再根据我后续的具体问题工作，不要一上来就改代码，不要读 SESSION_MEMORY.md 和 README.md 里的过时配置就直接动手改。

【项目技术栈】
- 后端：FastAPI + Uvicorn + SQLAlchemy + SQLite + JWT
- Agent 层：ReAct 架构（SafeReActExecutor + ContextManager + 三层护栏）+ ToolRegistry + 6 个内置工具
- LLM：DeepSeek V4 Flash（不是 chat），通过 httpx 调 OpenAI 兼容接口
- 前端：React 18 + Vite 5 + TailwindCSS + React Router 6 + ECharts 6
- 前后端通信：REST API + SSE（Server-Sent Events）

【⚠️ 必须优先知道的 7 个"当前真实状态"，SESSION_MEMORY.md / README.md 写的是**过时信息**，不要按它们改代码】
1. 后端真实监听端口：`127.0.0.1:8000`（不是 README 里的 8080！），前端 dev 端口：`127.0.0.1:3000`。
2. Vite 代理：`frontend/vite.config.js` 的 proxy.target 已经是 `http://127.0.0.1:8000`，不要改回 8080。
3. SSE 前端请求：**不是 EventSource(GET /api/chat/stream?token=...) 了**！`frontend/src/pages/Chat.jsx` 已经改成 `fetch(POST /api/chat/stream) + ReadableStream`，token 只通过 `Authorization: Bearer <token>` Header 传输，不在 URL 明文。对应后端的 `backend/app/api/chat.py` 已经有 `POST /api/chat/stream`（推荐）和兼容保留的 `GET /api/chat/stream`（不推荐，仅留兼容）。
4. LLM provider 中 `httpx.AsyncClient(timeout=60.0, trust_env=False)` 的 `trust_env=False` **已经去掉**（现在是默认 True，允许读取系统代理）。V4 Flash 模型的 reasoning_content 字段拼接已经在 DeepSeekProvider.chat() 里做了。
5. backend/.env 的真实模型：`LLM_MODEL=deepseek-v4-flash`，不是 deepseek-chat。base_url 必须是 `https://api.deepseek.com/v1`，不是少了 /v1。
6. SSE 错误分级已经落地：后端 error 事件一定有 `error_type` 字段，取值 `auth / param / internal`。前端 Chat.jsx 已经按 status+error_type 分流：401/error_type=auth → 清 token 跳登录；4xx 参数错 → 消息卡片显示 request error；5xx/internal → 显示后端异常详情；只有纯网络断开才显示"连接断开，请重试"+ 指数退避重试。
7. POST /stream 有一个非常隐蔽的 ASGI 死锁已经修了：**在进入 StreamingResponse 的生成器、在任何 yield 之前**，外层路由函数先 `await request.body()` 把请求体预缓存，否则 StreamingResponse 开始写 send 后再 read ASGI receive 会死锁。这个修复现在在 chat.py 里，不要删掉。

【项目文件结构与关键文件说明（按优先级排序，出现问题先读这些）】
1. 代码类（按问题定位顺序）：
   - 启动/服务异常：先读 `backend/app/main.py`（/health 接口会返回 `status/llm_provider/llm_model/llm_base_url/llm_api_key_last4`，判定 LLM 配置是否正确的第一道防线）
   - 登录/401/权限：`backend/app/api/auth.py`、`backend/app/dependencies.py`
   - SSE/对话/连接断开/错误分级：`backend/app/api/chat.py`（**核心**）+ `frontend/src/pages/Chat.jsx`（**前端核心**）
   - LLM 调用/SSL/代理/超时：`backend/app/agent/llm_provider.py`
   - Vite 代理/缓存/端口：`frontend/vite.config.js`
   - 工具路由/绩效工具/导出：`backend/app/agent/tools/query_performance.py` + `export_excel.py` + `routing_heuristic.py`
2. 运维/启动类（启动 / 停止 / 自检）：
   - macOS/Linux：项目根 `start.sh` / `stop.sh`
   - Windows（你现在的环境）：项目根 `WINDOWS_COMPAT_GUIDE.md` 里给出的路线 A（Git Bash 跑 bash start.sh）或路线 B（PowerShell 的 start.ps1 / stop.ps1）
3. 迁移&新会话承接文档（三份放在项目根，你随时可以读）：
   - PROJECT_MIGRATION_CHECKLIST.md：打包清单 / 什么不能拷 / 已完成和未完成任务总览
   - WINDOWS_COMPAT_GUIDE.md：Windows 环境 + 两套启动脚本 + 5 个常见坑
   - NEW_TRAE_SESSION_ONBOARDING.md：就是你现在读的这份

【已完成 / 不需要你再做的事（避免重造轮子）】
✅ 全栈开发：登录/注册 / JWT / 6 个工具 / 绩效全模块 / 导出 Excel / ECharts 4 图 / 前端下载卡片
✅ LLM 联通性：DeepSeek V4 Flash 配置 + reasoning_content 拼接 + Shell 环境变量污染修复
✅ 启动基础设施：macOS 下 start.sh / stop.sh（含端口清理、显式 LLM 覆盖、4 步自检）
✅ SSE 安全：EventSource → POST fetch + Authorization Header
✅ SSE 错误分级：auth / param / internal 三类，前端 Chat.jsx 已按分类处理
✅ SSE 首字节死锁修复：chat.py 外层预读 request.body()
✅ 前端缓存防坑：vite.config.js dev server 响应头 Cache-Control: no-store；build 文件名 contenthash
✅ Vite 代理 target 修正：8080 → 8000（现在是对的，别再改回去）
✅ 80 条工具路由两层评测体系：Layer1 pytest 100% 通过；Layer2 evaluate_routing_with_llm.py dry-run 100%
✅ 80 条数据评测集 + 5 主工具 × (10正 + 5混淆) + 5 条 SQL
✅ 5 个浏览器 BUG 修复：工时快捷按钮、任务 status 映射、任务筛选项目、绩效看板部门、人员快捷按钮

【当前未完成 & 后续可选方向（按 ROI 排序，等我明确下达指令后再推进，不要现在启动）】
P0 高价值：
1. pytest 烟雾测试：登录 → POST SSE 5s 内拿到 conversation_id → 3 条错误分级（无 token=auth / 空 message=param / 格式错 JSON=param）的 E2E 断言
2. 前端输入框 "发送中" 禁用态 + "取消发送" 按钮（AbortController 已经有了，只差 UI 接）
3. 可观测性：后端日志分级 + RotatingFileHandler（现在 uvicorn.log 是覆盖写）
P1 中价值：
4. 错误分级 UI：401 蓝 / 4xx 黄 / 5xx 红 / 网络断灰，不同颜色+文案
5. 会话持久化：现在 _conversations / _conversation_users 是内存 dict，重启丢，换成 sqlite 表或 redis
6. 反馈闭环：feedback API 已经有，前端接点赞/点踩 UI → 导出失败 case 做路由优化
7. GET /stream 的 query.token 兼容告警日志 + 3 个月后下线
P2 低价值：
8. 前端移动端适配
9. 绩效更多维度（半年/年度/跨部门）
10. 更多企业工具（飞书日程/审批/邮件）

【启动 & 自检 & 查日志的"标准命令"（Windows 环境），如果服务没跑，直接用下面的，不要自己乱编命令】
路线 A（推荐，Git Bash）：
  - 启动：cd 项目根 → `bash start.sh`
  - 停止：`bash stop.sh`
  - 后端日志：`tail -n 80 backend/uvicorn.log`
  - 前端日志：`tail -n 80 frontend/vite.log`
路线 B（PowerShell）：
  - 启动：先 `.\.venv\Scripts\Activate.ps1` → `.\start.ps1`
  - 停止：`.\stop.ps1`
  - 后端日志：`Get-Content backend\uvicorn.log -Tail 80`
  - 前端日志：`Get-Content frontend\vite.log -Tail 80`

【3 个账号（演示用）】
- admin / admin123 → 管理员（全权限 + Text-to-SQL + query_performance_report 全公司）
- zhangsan / zs123456 → 部门主管（本部门：后端开发部）
- lisi / ls123456 → 普通员工（只能看自己的数据，绩效查询只返回本人 1 行）

【现在你要做的第一件事（在我下任何具体指令之前）】
1. 快速读取并确认以下文件存在且路径正确：backend/app/api/chat.py、frontend/src/pages/Chat.jsx、frontend/vite.config.js、backend/app/agent/llm_provider.py、backend/app/main.py、WINDOWS_COMPAT_GUIDE.md、PROJECT_MIGRATION_CHECKLIST.md。
2. 只汇报："承接完成，已确认 7 个真实状态 + 核心文件路径，等待你下具体指令。当前服务状态：(a) 已跑通自检4步 / (b)还未启动，请先确认 (a)/(b)。"
3. 不要在这个阶段做任何代码修改，也不要重复启动服务；如果发现服务没跑，直接向我确认是否需要启动。

---

## 3. 承接后新 Trae 会话的"第一小时标准作业"（验证你有没有正确把上下文传过去的最好方法）

> 开完新 Trae 会话，粘贴完第 2 节后，你可以让它做以下 6 件小事来验证它确实承接了当前进展，而不是读了老文档就乱改。
> 如果任何一条它回答错了 → 回到第 2 节，重新让它读一遍（可能它没认真看过时标记）。

### 验证题 1：后端端口是多少？
**期望回答：127.0.0.1:8000**。（任何回答 8080 的都是没看上面的过时标记）

### 验证题 2：Chat.jsx 请求 SSE 的方法是 GET 还是 POST？token 放哪？
**期望回答：POST /api/chat/stream，token 在 Authorization: Bearer Header，不在 URL 参数里。保留 GET 版本仅作兼容。**

### 验证题 3：/health 返回里应该出现什么字段用来判断 LLM 读对了？
**期望回答：`llm_provider / llm_model / llm_base_url / llm_api_key_last4`，且必须 `llm_provider == deepseek`。**

### 验证题 4：POST /stream 之前做了什么 ASGI 死锁修复？
**期望回答：外层路由函数先 `await request.body()` 预缓存，再返回 StreamingResponse。**

### 验证题 5：SSE error_type 有哪几类？前端怎么处理？
**期望回答：auth / param / internal。401/auth → 清 token 跳登录；param 类 → 显示请求错误；internal/5xx → 显示后端异常详情；只有 fetch 层网络失败才显示"连接断开请重试"+指数退避重试。**

### 验证题 6：现在 Windows 上怎么启动服务（两条路线任选说清一条就行）？
**期望回答：Git Bash `bash start.sh`（推荐）或者 PowerShell 先 `.\.venv\Scripts\Activate.ps1` → `.\start.ps1`。不要让它自己瞎编别的命令。**

---

6 条全对 → 说明新会话已经完整承接当前进展，你可以正式下达后续任务（之前选的"pytest 烟雾测试 + 输入框取消按钮 + 日志分级"等任何方向）。
错 ≥ 2 条 → 把第 2 节"过时标记"的 7 项逐条高亮重新发一遍，让它再汇报一次。

---

## 4. 附：当前代码里"最容易被误改回去"的 6 处防御性注释（帮你一眼确认代码没倒退）

你可以直接打开这些文件看一眼，只要这 6 处都在，就说明 Windows 拷贝过来的代码是最新的：

| # | 文件 | 关键行 | 你会看到什么标记 |
|---|------|--------|----------------|
| 1 | [backend/app/api/chat.py](file:///Users/yangyang/AI/AI-project/enterprise-agent-platform/backend/app/api/chat.py#L279-L285) | `POST /stream` 函数开头 | 注释 `# ⚠️ 必须在任何 yield 之前把 body 读出来并缓存到 request，否则 StreamingResponse 开始写 chunk 后再 await request.json() 会卡死（ASGI receive/http.request 和 send 顺序问题）。` + 实际 `await request.body()` |
| 2 | [backend/app/api/chat.py](file:///Users/yangyang/AI/AI-project/enterprise-agent-platform/backend/app/api/chat.py#L289-L298) | event_generator 开头 | 先 `yield _sse_payload({"type": "stream_start"})`，保证 SSE 首字节不卡 TCP |
| 3 | [backend/app/api/chat.py](file:///Users/yangyang/AI/AI-project/enterprise-agent-platform/backend/app/api/chat.py#L301-L316) | 鉴权逻辑 | 直接 `raw_tok = _extract_raw_token(request)` → `await _get_user_from_token(raw_tok, db)`，不是旧的 Depends 版（Depends 在 StreamingResponse 生成器作用域里被当成字符串 rsplit 错） |
| 4 | [frontend/src/pages/Chat.jsx](file:///Users/yangyang/AI/AI-project/enterprise-agent-platform/frontend/src/pages/Chat.jsx#L268-L282) | handleSubmit 开头 | `const API_BASE = ''` 不是 `http://localhost:8080` |
| 5 | [frontend/src/pages/Chat.jsx](file:///Users/yangyang/AI/AI-project/enterprise-agent-platform/frontend/src/pages/Chat.jsx#L304-L340) | SSE 请求方式 | `const response = await fetch(url, {method:'POST', headers:{Authorization: Bearer...}, body: JSON.stringify(...)})`，不是 EventSource |
| 6 | [frontend/vite.config.js](file:///Users/yangyang/AI/AI-project/enterprise-agent-platform/frontend/vite.config.js#L6-L17) | proxy + 反缓存头 | `target: 'http://127.0.0.1:8000'`；dev server 有 `Cache-Control: no-store` 一套 5 条头 |

6 处都存在 → 代码版本 = 当前最新。少任何一处 → 拷贝漏了 / 旧版本覆盖了，回到 PROJECT_MIGRATION_CHECKLIST.md 重新拷。
