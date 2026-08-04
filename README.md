# 企业内部Agent平台 MVP

企业级内部智能助手平台，提供工时数据分析、人员管理、任务查询等功能，基于 ReAct 架构的 Agent 系统。

## 项目结构

```
enterprise-agent-platform/
├── backend/                 # 后端 (FastAPI + Python)
│   ├── app/
│   │   ├── agent/           # Agent核心层
│   │   │   ├── tools/       # 工具集
│   │   │   ├── guardrails/  # 三层护栏
│   │   │   ├── prompts/     # 提示词
│   │   │   └── tests/       # Agent测试
│   │   ├── core/            # 业务核心层
│   │   ├── data/            # 数据层
│   │   ├── api/             # API层
│   │   ├── models/          # 数据模型
│   │   ├── services/        # 服务层
│   │   └── schemas/         # Pydantic Schema
│   ├── data/                # 演示数据 (CSV)
│   └── tests/               # 集成测试
└── frontend/                # 前端 (React + Vite)
    └── src/
        ├── pages/           # 页面组件
        ├── components/      # 通用组件
        ├── context/         # React Context
        └── utils/           # 工具函数
```

## 技术栈

### 后端
- **框架**: FastAPI
- **数据库**: SQLite (MVP) / PostgreSQL (生产)
- **ORM**: SQLAlchemy
- **认证**: JWT
- **Agent架构**: ReAct (Reasoning + Acting)
- **LLM**: 通义千问 / DeepSeek (OpenAI兼容格式)
- **Excel导出**: openpyxl

### 前端
- **框架**: React 18 + Vite
- **样式**: TailwindCSS
- **路由**: React Router
- **图标**: Lucide React
- **实时通信**: SSE (Server-Sent Events)

## 核心功能

### 1. Agent智能对话
- ReAct 循环推理架构（已去除硬编码强制路径，LLM 自主决策工具选择）
- 6个内置工具：query_worklogs / query_employees / query_tasks / query_performance_report / export_excel / text_to_sql
- Pre-flight Hint：启发式规则结果作为会话级 system 消息注入，不跳过 ReAct 循环
- 工具路由两层评测体系：Layer 1 规则分类器 80 条基准 → 100%；Layer 2 LLM 离线评测脚本（dry-run 100%，真实 LLM 可配 --sample 控制烧 token）
- SSE流式响应（9 种事件：conversation_id / thinking / thought / tool_call / tool_result / thought_final / content / done / error）
- 三层安全护栏（输入/执行/输出）
- 上下文滑动窗口管理

### 2. 工时分析
- 按部门/人员/项目维度分析
- 工时分布、利用率统计
- 支持多时间范围筛选
- Excel报表导出（4个Sheet）

### 3. 人员管理
- 人员信息查询
- 按部门/职级/类型筛选
- 人员统计视图

### 4. 任务看板
- JIRA任务数据展示
- 按状态/项目统计
- 任务列表查看

### 5. 权限体系
- 三级角色：管理员 / 部门负责人 / 普通员工
- 数据层权限过滤
- 工具级权限控制

## 快速开始

### 启动后端

```bash
cd backend
python3 -m pip install -r requirements.txt
python3 init_db.py          # 初始化数据库和默认用户
# LLM 配置：编辑 backend/.env，默认已配置 DeepSeek（详见"LLM API 配置"）
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

后端运行在 http://localhost:8080

### 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端运行在 http://localhost:3000

### 默认账号

| 用户名 | 密码 | 角色 | 说明 |
|--------|------|------|------|
| admin | admin123 | 管理员 | 可查看所有数据，可使用 Text-to-SQL / query_performance_report |
| zhangsan | zs123456 | 部门负责人 | 只能查看本部门（后端开发部）数据 |
| lisi | ls123456 | 普通员工 | 只能查看自己的数据，query_performance_report 仅返回本人 1 行 |

### LLM API 配置（backend/.env）

```dotenv
# （1）DeepSeek（默认已配，含已填 API Key）
LLM_PROVIDER=deepseek
LLM_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx        # 填你的 DeepSeek key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat

# （2）通义千问（Qwen）
# LLM_PROVIDER=qwen
# LLM_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx      # dashscope key
# LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
# LLM_MODEL=qwen-max

# （3）Mock（完全离线，不调真实 API，适合跑路由单测 + 前端联调 CoT）
# LLM_PROVIDER=mock
# LLM_MODEL=mock
```

切换步骤：
1. 修改 `backend/.env`
2. 重启后端（uvicorn --reload 会自动生效）
3. 可选：跑 Layer 2 评测验证新模型路由能力
   ```bash
   cd backend
   # dry-run（零成本验证流水线，伪LLM）
   python scripts/evaluate_routing_with_llm.py --dry-run --sample 80
   # 真实LLM评测（先 --sample 20 防烧 token）
   python scripts/evaluate_routing_with_llm.py --sample 20
   ```

## 运行测试

```bash
cd backend
pytest tests/ app/data/tests/ app/core/tests/ app/agent/tests/ tests/benchmark_tool_routing.py -v
```

工具路由评测（Layer 1，零 token 成本）：
```bash
cd backend
pytest tests/benchmark_tool_routing.py -v
# 产物：backend/tests/outputs/tool_routing_confusion_matrix_{date}.csv
# 标准：accuracy ≥ 0.95（80/80），PERF-CONF-001/002 两条 0 容忍
```

## Agent工程能力

### 工具设计 (ACI原则)
- 明确的使用场景描述
- 结构化输入输出
- 参数校验
- 错误处理

### 三层护栏
1. **输入侧**: 提示注入检测、高风险操作识别
2. **执行侧**: 工具白名单、参数校验、权限注入
3. **输出侧**: 敏感信息过滤、数据脱敏

### 可靠性机制
- 最大轮次限制（防死循环）
- 工具执行自动重试
- 异常捕获与降级
- 上下文滑动窗口

## 测试覆盖

共 50+23=73 个单元测试，覆盖：
- 数据加载与权限过滤 (6)
- 分析引擎核心 (8)
- Excel导出 (2)
- LLM Provider (3)
- 工具注册与执行 (4)
- 核心工具 (12，含 query_performance_report)
- 三层护栏 (6)
- 上下文管理 (4，含 add_system_addition + truncate 场景)
- ReAct执行器 (3)
- **工具路由基准测试 (23)**：Layer 1 规则分类器 × 80条评测集 + 混淆矩阵 CSV + 0容忍断言

## 后续规划

- [ ] **真实 LLM Layer 2 评测跑通**：`evaluate_routing_with_llm.py --sample 80` 全量，拿到准确率 + 失败案例分析报告
- [ ] **前端端到端路由验证**：对话页验证工具名、参数、调用顺序是否符合预期（截图对比 GS-11/12/13）
- [x] 对话历史持久化
- [x] 反馈系统（点赞/点踩）
- [x] Agent评估体系（两层评测框架已落地）
- [ ] 更多工具接入（飞书日程/审批/邮件）
- [ ] 工作流编排
- [ ] 知识库检索增强 (RAG)
- [ ] 多轮对话优化
- [ ] 生产环境部署配置
- [ ] **工具路由混淆 case 扩充**：从 80→150 条，补充跨工具边界 query（如 "把任务分低于60的人导出"）
- [ ] **前端工具结果体感增强**：表格 → 柱/饼图、导出按钮、复制 Markdown、重新生成
- [ ] **可观测性**：每次 tool_call 记审计表，对话级 token 成本，路由准确率看板
