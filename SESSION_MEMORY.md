# 项目会话记忆 - 企业内部Agent平台

> 整理时间：2026-07-30
> 目标位置：`/Users/yangyang/AI/AI-project/enterprise-agent-platform`
> 当前位置：`/Users/yangyang/AI/AI- workspace/enterprise-agent-platform`
> 移动方式：手动将整个 `enterprise-agent-platform` 文件夹拖到 `/Users/yangyang/AI/AI-project/` 目录下

---

## 一、项目概述

**项目名称**：企业内部Agent平台（Enterprise Agent Platform）
**技术栈**：FastAPI（后端） + React + Vite + TailwindCSS（前端） + SQLite（数据库） + DeepSeek LLM
**核心能力**：基于 ReAct 架构的企业人力数据分析 Agent，支持自然语言查询工时、人员、任务数据

### 1.1 已完成功能清单

| 模块 | 功能 | 状态 |
|------|------|------|
| **认证体系** | JWT登录、用户/角色表、权限控制 | ✅ 完成 |
| **数据层** | CSV数据加载、权限过滤（部门/角色） | ✅ 完成 |
| **分析引擎** | 工时分析、人员分析、核心引擎 | ✅ 完成 |
| **Excel导出** | 报表导出引擎 | ✅ 完成 |
| **LLM Provider** | DeepSeek / Qwen / Mock 三种Provider | ✅ 完成 |
| **工具系统** | ToolRegistry + 5个内置工具 | ✅ 完成 |
| **三层护栏** | 输入侧/执行侧/输出侧安全护栏 | ✅ 完成 |
| **ReAct执行器** | SafeReActExecutor + ContextManager | ✅ 完成 |
| **后端API** | 工时/人员/任务/对话SSE/导出/反馈/通知 | ✅ 完成 |
| **前端页面** | 登录/对话/工时/人员/任务 5个页面 | ✅ 完成 |
| **CoT展示** | 时间线样式、默认折叠、进度条 | ✅ 完成 |
| **Markdown渲染** | 表格/标题/列表/代码等完整支持 | ✅ 完成 |
| **多轮对话** | 会话管理、上下文记忆 | ✅ 完成 |
| **时间注入** | 系统提示词自动注入当前时间 | ✅ 完成 |

### 1.2 5个内置工具

1. **query_worklogs**（工时查询）- 按部门/时间/视图类型查询工时数据
2. **query_employees**（人员查询）- 查询人员信息、统计、分布
3. **query_tasks**（任务查询）- 查询JIRA任务数据
4. **export_excel**（Excel导出）- 导出报表文件
5. **text_to_sql**（Text-to-SQL）- 自然语言转SQL查询（仅admin可用）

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

### 2.2 后端启动

```bash
cd /Users/yangyang/AI/AI-project/enterprise-agent-platform/backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

或使用系统Python：
```bash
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

---

## 三、项目架构

### 3.1 后端目录结构

```
backend/
├── app/
│   ├── agent/                    # Agent核心层
│   │   ├── llm_provider.py       # LLM Provider抽象（DeepSeek/Qwen/Mock）
│   │   ├── tool_registry.py      # 工具注册中心
│   │   ├── context_manager.py    # 对话上下文管理
│   │   ├── react_executor.py     # SafeReActExecutor（ReAct循环）
│   │   ├── guardrails/           # 三层护栏
│   │   │   ├── input_guard.py
│   │   │   ├── execution_guard.py
│   │   │   └── output_guard.py
│   │   ├── tools/                # 5个内置工具
│   │   │   ├── base.py
│   │   │   ├── query_worklogs.py
│   │   │   ├── query_employees.py
│   │   │   ├── query_tasks.py
│   │   │   ├── export_excel.py
│   │   │   └── text_to_sql.py
│   │   ├── prompts/
│   │   │   └── system_prompt.md  # 系统提示词（含时间变量注入）
│   │   └── tests/
│   ├── api/                      # API层
│   │   ├── auth.py
│   │   ├── chat.py               # 对话SSE + 会话管理
│   │   ├── employees.py
│   │   ├── tasks.py
│   │   ├── worklogs.py
│   │   └── export.py
│   ├── core/                     # 分析引擎核心
│   ├── data/                     # 数据加载 + 权限过滤
│   ├── models/                   # SQLAlchemy模型
│   ├── schemas/                  # Pydantic schema
│   ├── services/                 # 业务服务
│   ├── config.py
│   ├── database.py
│   ├── dependencies.py
│   └── main.py
├── data/                         # CSV数据源
│   ├── employees.csv
│   ├── worklogs.csv
│   └── jira_tasks.csv
├── .env                          # 环境变量（LLM配置）
├── init_db.py                    # 数据库初始化脚本
└── requirements.txt
```

### 3.2 前端目录结构

```
frontend/
├── src/
│   ├── pages/
│   │   ├── Login.jsx             # 登录页
│   │   ├── Chat.jsx              # 智能对话页（核心）
│   │   ├── Worklogs.jsx          # 工时分析页
│   │   ├── Employees.jsx         # 人员管理页
│   │   └── Tasks.jsx             # 任务看板页
│   ├── components/
│   │   └── Layout.jsx            # 侧边栏布局
│   ├── context/
│   │   └── AuthContext.jsx       # 认证上下文
│   ├── utils/
│   │   └── api.js                # API封装（含buildQueryString）
│   ├── App.jsx
│   ├── main.jsx
│   └── index.css
├── tailwind.config.js            # 含@tailwindcss/typography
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
- `tool_result` - 工具结果
- `thought_final` - 最终思考（即将生成回答）
- `content` - 最终回答内容（逐字符）
- `done` - 完成
- `error` - 错误

---

## 四、已知问题与注意事项

### 4.1 数据现状
- 当前模拟数据中，工时记录数据较少或部分月份为0
- 人员数据：40人，5个部门（前端/后端/算法/测试/产品）
- 任务数据：有JIRA任务数据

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

---

## 五、最近迭代记录

### 最近修复的问题（按时间倒序）

1. **CoT默认折叠 + 进度条样式**
   - 新增 CotPanel 组件，默认折叠只显示进度条
   - 点击展开显示完整时间线详情
   - 节点+连线的微型进度条可视化

2. **最大步数兜底机制**
   - max_iterations 从 5 增至 10
   - 达到最大步数时，追加 system 消息强制 LLM 基于已有数据生成最终回答
   - 不再报错"超出最大思考轮次"

3. **多轮对话上下文**
   - 后端新增会话管理（内存存储，最多100个会话）
   - conversation_id 通过 SSE 首条事件传递
   - 前端保存并在后续请求中携带
   - 新增"新对话"按钮

4. **Markdown渲染**
   - 使用 react-markdown + remark-gfm
   - 自定义13种元素样式（表格、标题、列表、代码等）
   - 安装 @tailwindcss/typography（实际用自定义样式）

5. **思考状态修复**
   - 新增 thought_final 事件，标记最后一轮思考完成
   - 解决"有结果了但思考中图标还在转"的问题

6. **时间注入**
   - 系统提示词注入当前日期、本月/上月/昨天等时间变量
   - 解决LLM不知道"本月"是几月的问题

7. **SSE连接修复**
   - 从 fetch+POST 改为 EventSource+GET
   - 添加 streamEndedRef 防止正常结束误报错误

8. **工具调用格式修复**
   - ContextManager 中 tool_calls 格式适配 DeepSeek API
   - arguments 必须是 JSON 字符串而非对象

---

## 六、后续可优化方向

1. **持久化会话**：当前会话存在内存中，重启丢失。可接入数据库或Redis
2. **流式思考**：当前思考内容一次性返回，可改为流式输出
3. **更多工具**：增加日程查询、邮件发送、审批查询等企业工具
4. **工具选择优化**：复杂问题可能多次无效调用，可优化提示词
5. **数据填充**：当前工时数据较少，可补充更多模拟数据用于演示
6. **移动端适配**：当前界面以桌面端为主
7. **对话历史**：左侧增加会话列表，支持切换历史对话
8. **反馈机制**：用户对回答点赞/点踩，用于优化

---

## 七、快速重启命令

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
```

---

*本文档由会话自动整理，用于新建会话时快速回忆上下文。*
