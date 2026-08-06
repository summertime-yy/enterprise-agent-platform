# 项目迁移打包清单 (Project Migration Checklist)

> 生成时间：2026-08-05
> 适用版本：v0.2.0 + 稳定性&防回归补丁（SSE POST / 错误分级 / 启动脚本）
> 用途：把整个项目从 macOS 拷贝到 **Windows** 另一台电脑后，保证能继续无缝开发 + 新开 TRAE 会话能承接所有进展。
> 配套文档：`WINDOWS_COMPAT_GUIDE.md` / `NEW_TRAE_SESSION_ONBOARDING.md`

---

## 0. 先声明：哪些东西**一定不能直接拷贝**（会炸）

> 这些东西不是"体积大"，是**跨平台绝对不兼容 / 含本地绝对路径 / 含临时缓存**。拷过去 100% 出怪问题，**宁可重建也别拷**。

| 🚫 不要拷 | 为什么不拷 | Windows 上怎么重建 |
|----------|----------|-----------------|
| `backend/venv/` / `backend/.venv/` / `backend/env/`（如果存在） | venv 是平台绑定的，macOS 的二进制到 Windows 跑不了，而且里面的路径都是本机绝对路径 | 在 Windows 项目根 `py -3 -m venv .venv` 然后 `.\.venv\Scripts\Activate.ps1`，`pip install -r backend\requirements.txt` |
| `frontend/node_modules/` | npm 安装的 node 原生模块是平台绑定的（esbuild / vite 都有），拷过去直接报 "Invalid ELF header" 之类错 | Windows 下 `cd frontend` → `npm install`，用 `package-lock.json` 锁版本（**package-lock.json 必须拷**） |
| `backend/app.db` / `*.sqlite` / `*.sqlite3` / `test_auth.db` 等数据库文件（如果存在） | SQLite 文件本身跨平台可读，但路径 / 权限 / 正在写入的 journal 可能有脏状态；另外里面保存了会话/反馈等"当前机器的对话状态"，迁移通常不希望带走这些。 | 迁移后在 Windows 执行 `py backend\init_db.py`（或 `python backend\init_db.py`）重建干净数据库，默认用户 admin/zhangsan/lisi 自动生成。**如果你确实需要带走当前对话/反馈记录，则把这几个 .db 单独打包再拷。** |
| `__pycache__/`、`*.pyc`、`.pytest_cache/`、`backend/.coverage` | Python 字节码和测试缓存，跨版本/跨平台都可能错 | 别拷，Windows 上第一次运行自动重新生成 |
| `backend/uvicorn.log`、`frontend/vite.log`、任何 `*.log`、`logs/` | 日志里都是老机器的路径和 PID，拷过去只会误导排查 | 不拷 |
| `.runtime_backend.pid` / `.runtime_frontend.pid` | 存的是老机器的进程 PID，Windows 上毫无意义 | 不拷，start 脚本会重新生成 |
| `frontend/dist/` | Vite build 产物，含绝对路径 hash，想在 Windows 上看演示时重新 build 就行 | 不拷；如果想跑生产模式用 `npm run build` 重新生成 |
| `agent_workspace/`、`backend/data/generated_reports/`、`tmp/`、`temp/` | 临时生成文件，迁移不需要 | 不拷 |
| `.DS_Store`、`.idea/`、`.vscode/`、`*.swp` | macOS/IDE 私有文件，和项目运行无关 | 别拷；Windows 的 VSCode 会重新生成自己的 `.vscode` |
| `backend/data/generated_reports/`（如果你手动画了这个目录） | 运行中导出的 Excel，演示产物 | 不拷 |
| macOS Trae memory 目录 `/Users/xxx/.trae-cn/memory/...` | Trae 的会话记忆是本机私有存储，拷到 Windows 也不会被新 Trae 识别，且路径不兼容 | **用本清单 + NEW_TRAE_SESSION_ONBOARDING.md 作为"人工注入记忆"替代**，这才是保证跨机承接的唯一可靠方式 |

> 💡 **一句话原则**：凡是 `.gitignore` 里被忽略的内容，一律不拷。`.gitignore` 白名单之外的源码/配置/CSV/文档，全部拷。

---

## 1. 必须拷贝的目录 & 文件（按体积 & 重要性排序）

> 如果你打算用 U 盘 / 网盘 / 压缩包直接搬运，下面这些就是完整的最小集合。
> 如果打算用 Git 仓库同步（推荐），直接 `git push` 到一个私有 remote 再 clone，下面 ✅ 列表里除了单独标注"Git 不包含需手动传"的之外，clone 后都在。

### 1.1 顶层目录
```
enterprise-agent-platform/
├── .gitignore                 ✅ 必须（Windows 上也能正确忽略）
├── README.md                  ✅ 基础启动说明（**注意里面的端口 8080 已经过时，以本清单 + WINDOWS_COMPAT_GUIDE.md 为准**）
├── SESSION_MEMORY.md          ✅ 会话记忆 v0.2.0 基线（**注意里面第 2.1 LLM trust_env=False / 2.2 后端 8080 / 4.3 EventSource 等条目已经过时，仅作为功能清单背景资料阅读**）
├── start.sh                   ✅ macOS/Linux 一键启动脚本（Windows 上不能直接双击，看配套文档用 WSL 或 PowerShell 脚本替代）
└── stop.sh                    ✅ macOS/Linux 一键停止脚本（同上）
```

### 1.2 后端 backend/（全拷除了上面「不拷清单」）
```
backend/
├── requirements.txt           ✅ Python 依赖清单（Windows 重建 venv 必用）
├── .env.example               ✅ 环境变量模板（**不包含真实 key**）
├── pytest.ini                 ✅ pytest 默认配置（跑测试必用）
├── init_db.py                 ✅ 建数据库和默认用户
├── .env                       ✅ ✅ ✅ **Git 不包含，必须手动单独传！** 这里面有真实的 LLM_API_KEY，不拷的话 Windows 上 LLM 无法联通。见下一节 1.5。
├── app/                       ✅ 后端所有源码（FastAPI + Agent + 工具 + 三层护栏 + 6个工具）
│   ├── main.py                ✅ 入口，含 /health 的 LLM 自检字段
│   ├── config.py / database.py / dependencies.py  ✅
│   ├── api/                   ✅ chat.py 已改 POST SSE + Authorization Header + 错误分级
│   ├── agent/                 ✅ llm_provider.py（trust_env 已改 True，允许系统代理）
│   ├── core/  data/  models/  schemas/  services/  ✅ 业务核心
│   └── ...tests 相关          ✅
├── data/                      ✅ ✅ ✅ **演示数据 CSVs，丢了就没数据了**
│   ├── employees.csv          ✅ 40 个员工
│   ├── worklogs.csv           ✅ 工时记录
│   ├── jira_tasks.csv         ✅ JIRA 任务
│   ├── monthly_attendances.csv ✅ 月度考勤（绩效计算用）
│   └── performance_review_forms.csv ✅ 季度绩效打分表
├── scripts/                   ✅ evaluate_routing_with_llm.py（Layer2 评测脚本）
└── tests/                     ✅ 73 个单测 + 80 条路由评测集
```

### 1.3 前端 frontend/（全拷除了 node_modules / dist）
```
frontend/
├── package.json               ✅ 脚本 + 依赖声明（dev/build/preview）
├── package-lock.json          ✅ ✅ **版本锁文件必须拷**，不然 npm install 可能拉到更新的不兼容版本
├── vite.config.js             ✅ ✅ 重要：代理 target 已经改成 127.0.0.1:8000 + dev 反缓存头 + build contenthash
├── tailwind.config.js         ✅
├── postcss.config.js          ✅
├── index.html                 ✅
└── src/                       ✅ 前端所有源码
    ├── main.jsx  App.jsx  index.css
    ├── context/AuthContext.jsx
    ├── utils/api.js
    ├── pages/                 ✅ Chat.jsx 已改 POST SSE + ReadableStream + Authorization Header + 错误分级
    └── components/            ✅ Layout + ECharts 4 个图表
```

### 1.4 本次迁移专门新增的 3 份文档（就是你现在正在看的这些，它们必须一起搬）
```
enterprise-agent-platform/
├── PROJECT_MIGRATION_CHECKLIST.md    ✅ 本文件
├── WINDOWS_COMPAT_GUIDE.md           ✅ Windows 兼容 & 启动 / 端口清理 & 自检
└── NEW_TRAE_SESSION_ONBOARDING.md    ✅ **新 Trae 会话开启后第一句话复制粘贴用**，最关键的记忆
```

### 1.5 单独机密清单（别和代码一起打包，用密码箱 / 微信 / 邮件单独发 1 份）

> 以下内容全部属于 "Git 不包含 + 启动必需"，漏了任何一项启动都会"自检 4 步过不了"。

| 机密项 | 当前来源 | Windows 上放哪里 |
|------|--------|----------------|
| `backend/.env` 整个文件（**里面有 LLM_API_KEY=sk-...**） | macOS 本项目 `backend/.env` | 原样复制到 Windows 的 `backend\.env`，文件名必须是 `.env`（Windows 上用另存为时别存成 `.env.txt`） |
| `backend/.env` 内容摘录（怕拷文件丢了）：`LLM_PROVIDER=deepseek` / `LLM_API_KEY=sk-3e8c...77c3` / `LLM_BASE_URL=https://api.deepseek.com/v1` / `LLM_MODEL=deepseek-v4-flash` | 直接从 macOS `cat backend/.env` 抄 | 如果 `.env` 文件没传成功，就在 Windows 新建 `backend\.env` 把 4 行粘进去 |
| 登录默认账号（非机密但启动要测）：admin / admin123；zhangsan / zs123456；lisi / ls123456 | README.md 也写了 | 不需要拷，记着就行 |

> ⚠️ **重要提醒**：`backend/.env` 是 **LLM 能跑起来的唯一钥匙**。如果你漏传了，Windows 上启动自检第一步 `/health` 返回 `llm_provider=mock` 或报错 `缺少 LLM_API_KEY`。遇到这个先看 `.env`。

---

## 2. 推荐的 3 种搬运方式（按推荐度排序）

### 方式 A：Git 私有仓库（⭐⭐⭐⭐⭐ 最稳，能天然防止上面"不能拷"的东西混进来）

在 macOS 上：
```bash
cd /Users/yangyang/AI/AI-project/enterprise-agent-platform
# （如果已经是 git 仓库就跳过 git init）
git init
git add -A
git commit -m "v0.2.0 + 稳定性补丁 + 迁移清单 3 份文档"
git tag v0.2.0-stable-migration
# 推到私有仓库（GitHub 私有 / Gitee 私有 / 公司 GitLab 都可以）
git remote add origin <你的私有git地址>
git push -u origin main
# ⚠️ 把 backend/.env 单独走别的通道发给 Windows 机器（别 commit 到 git！）
```

在 Windows 上：
```powershell
# 找个目录，比如 D:\code\
git clone <你的私有git地址> enterprise-agent-platform
cd enterprise-agent-platform
# 再把单独传的 backend\.env 拷贝进去，确认是 4 行
type backend\.env
```

### 方式 B：压缩包（zip / 7z）+ 网盘 / U 盘（⭐⭐⭐ 快，但记得手工排除不能拷的东西）

在 macOS 上打包前**先删**：
```
rm -rf backend/venv backend/.venv backend/env
rm -rf frontend/node_modules frontend/dist
rm -f backend/*.db backend/*.sqlite backend/*.sqlite3 backend/app.db
rm -f backend/uvicorn.log frontend/vite.log *.log
rm -rf __pycache__ backend/__pycache__ backend/**/__pycache__
rm -f .runtime_backend.pid .runtime_frontend.pid backend/.coverage
```
然后 `zip -r enterprise-agent-platform.zip enterprise-agent-platform/` ，再单独备份 `backend/.env`。

Windows 上解压 → 把 `backend/.env` 放到对应位置。

### 方式 C：rsync / scp（⭐⭐ 直接网络传，但更适合两台都有 ssh 的情况）

```bash
# macOS: 排除不能拷的东西，直接传到 Windows（前提是 Windows 装了 ssh 服务）
rsync -avz --exclude={'**/__pycache__','**/node_modules','**/venv','**/.venv','**/*.db','**/*.log','**/.pytest_cache','**/dist','**/.coverage','**/.runtime_*.pid'} /Users/yangyang/AI/AI-project/enterprise-agent-platform/ yangyang@<win-ip>:D:/code/enterprise-agent-platform/
# 再单独 scp backend/.env
scp backend/.env yangyang@<win-ip>:D:/code/enterprise-agent-platform/backend/.env
```

---

## 3. 验证拷贝完整性（Windows 上第一次解压 / clone 完一定要跑）

> 在 Windows PowerShell 里 `cd` 到项目根 `enterprise-agent-platform/`，执行下面检查。**不要跳过**，这是"没少文件"的唯一保障。

```powershell
# 1) 关键文件是否都在
Get-ChildItem -Name
# 期望应看到：backend  frontend  README.md  SESSION_MEMORY.md  start.sh  stop.sh  .gitignore
#    以及本次新增 3 份文档：PROJECT_MIGRATION_CHECKLIST.md  WINDOWS_COMPAT_GUIDE.md  NEW_TRAE_SESSION_ONBOARDING.md

# 2) backend 关键文件
Test-Path backend\requirements.txt ; Test-Path backend\.env.example ; Test-Path backend\init_db.py
Test-Path backend\app\main.py ; Test-Path backend\app\api\chat.py ; Test-Path backend\app\agent\llm_provider.py
# 上面 5 条都应该返回 True

# 3) backend/data 5 份 CSV 缺一不可
Get-ChildItem backend\data\*.csv | Select-Object Name
# 期望：employees.csv  jira_tasks.csv  monthly_attendances.csv  performance_review_forms.csv  worklogs.csv

# 4) frontend 关键文件
Test-Path frontend\package.json ; Test-Path frontend\package-lock.json ; Test-Path frontend\vite.config.js
Test-Path frontend\src\pages\Chat.jsx
# 都应返回 True

# 5) （最重要）.env 是否被成功放进 backend，而且 4 行齐全
type backend\.env
# 期望输出：
# LLM_PROVIDER=deepseek
# LLM_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
# LLM_BASE_URL=https://api.deepseek.com/v1
# LLM_MODEL=deepseek-v4-flash
```

如果上面有任何一条不符合，**先回去补文件再继续下一份文档（WINDOWS_COMPAT_GUIDE.md）**。缺任何文件都会让后面的启动 / 自检失败。

---

## 4. 已完成任务 & 尚未完成（后续）任务总览（供迁移后的自己一眼知道现在在哪）

### 4.1 已完成（v0.2.0 + 稳定性补丁）

| 大类 | 具体项 | 关键文件 |
|------|--------|--------|
| LLM 联通性 | DeepSeek V4 Flash 配置（base_url /v1 + reasoning_content 拼接） | backend/.env、llm_provider.py |
| Shell 环境变量污染 | 清理 zshrc LLM_PROVIDER=custom 旧导出；start.sh 显式 export LLM_* 覆盖 Shell | start.sh、~/.zshrc（macOS端，不用拷） |
| 登录失败修复 | Vite proxy target 从 8080 → 8000 | vite.config.js |
| 连接断开修复 | Chat.jsx 的 `API_BASE='http://localhost:8080'` → 空串走代理；清 8000 残留 | Chat.jsx、stop.sh |
| SSE 安全升级 | EventSource(GET+token on URL) → fetch POST + ReadableStream + `Authorization: Bearer` | chat.py、Chat.jsx |
| SSE 错误分级 | error 事件带 error_type（auth/param/internal）；前端按 status/error_type 分流：401 跳登录 5xx 显示详情 网络错才连接断开 | chat.py、Chat.jsx |
| SSE 首字节死锁修复 | POST /stream 路由外层先 `await request.body()`，再开 StreamingResponse | chat.py |
| 前端缓存防坑 | vite.config.js dev server 加 Cache-Control: no-store ；build 文件名加 contenthash | vite.config.js |
| 一键启停脚本 | start.sh 清端口 → 显式 LLM_* → 起 uvicorn/Vite → 4 步自检；stop.sh 端口清理 | start.sh / stop.sh |
| 登录/账号 | JWT + 默认三用户 + 数据权限 | auth.py / init_db.py |
| 六大工具 + 绩效全模块 | query_worklogs/employees/tasks/performance_report + export_excel + text_to_sql；services/performance/ 6 文件 + Performance.jsx + 4 个 ECharts | tools/*.py、services/performance/*、pages/Performance.jsx |
| 80 条评测 & 两层体系 | Layer1 pytest 100%（benchmark_tool_routing.py）；Layer2 evaluate_routing_with_llm.py（dry-run / real-LLM） | tests/benchmark_tool_routing.py、scripts/evaluate_routing_with_llm.py |
| 三层护栏 | input/execution/output guardrails | agent/guardrails/* |
| 前端下载卡片 | export_excel 的 file_content_base64 → 绿色下载卡片 + CoT 面板双入口 | Chat.jsx、export_excel.py |

### 4.2 未完成（迁移后你拍板要推进的方向，当前都挂起中）

| P0 高价值 | P1 中价值 | P2 低价值 |
|---------|---------|---------|
| 1) pytest 烟雾测试（登录→POST SSE拿conversation_id→错误分级 auth/param 三条 E2E 断言） | 4) 更多企业工具（飞书日程/邮件/审批查询） | 8) 工时/任务模拟数据量扩充（当前部分月份为 0） |
| 2) 输入框"发送中"禁用态 + 取消发送按钮（AbortController 已经有，只差 UI） | 5) SSE 流式思考（当前 thought_final 一次吐，不是逐字符） | 9) 移动端适配（当前桌面端） |
| 3) 可观测性日志 + RotatingFileHandler（现在 uvicorn.log 覆盖写 + 没分级） | 6) 反馈系统闭环（点赞/点踩现在有 API，前端没接 + 没用于优化提示词） | 10) 绩效更多维度：半年/年度、跨部门对比 |
|  | 7) backend 会话内存→DB/Redis（现在重启丢会话） |  |
|  | 11) 错误分级 UI 颜色/图标区分（现在统一红色） |  |
|  | 12) 安全改造：GET /stream 的 query.token 兼容留 3 个月，加告警日志，最后下线 |  |

> 以上未完成项在 `NEW_TRAE_SESSION_ONBOARDING.md` 里会原样呈现给新 Trae 会话，保证迁移后的新 Agent 一上来就知道"哪些坑已经踩过、下一步要做什么"。

---

## 5. 迁移完成的 **Go/No-Go 判定**

当且仅当下面 5 项全部通过，才算"迁移无遗漏、可丝滑切换"：

1. ✅ Windows 机器项目根目录下 `PROJECT_MIGRATION_CHECKLIST.md` / `WINDOWS_COMPAT_GUIDE.md` / `NEW_TRAE_SESSION_ONBOARDING.md` 三份文档齐全；
2. ✅ `backend\.env` 四行齐全（`LLM_MODEL=deepseek-v4-flash` + key 不为空）；
3. ✅ `backend\data\` 下 5 份 CSV 齐全；
4. ✅ `frontend\package-lock.json` 在（不是只有 package.json）；
5. ✅ "不能拷贝清单"里的那些文件夹在 Windows 项目里**不存在**（这说明你没错误地把 venv / node_modules 拷过来，后面重建不会被旧文件污染）。

Go → 打开 **WINDOWS_COMPAT_GUIDE.md** 开始装环境 / 重建 venv / 自检。
No-Go → 哪项缺补哪项，别急着启动。
