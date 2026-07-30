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
- ReAct 循环推理架构
- 5个内置工具（工时查询、人员查询、任务查询、Excel导出、Text-to-SQL）
- SSE流式响应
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
uvicorn app.main:app --reload
```

后端运行在 http://localhost:8000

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
| admin | admin123 | 管理员 | 可查看所有数据，可使用Text-to-SQL |
| leader1 | leader123 | 部门负责人 | 只能查看本部门（后端开发部）数据 |
| employee1 | employee123 | 普通员工 | 只能查看自己的数据 |

## 运行测试

```bash
cd backend
pytest tests/ app/data/tests/ app/core/tests/ app/agent/tests/ -v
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

共 50 个单元测试，覆盖：
- 数据加载与权限过滤 (6)
- 分析引擎核心 (8)
- Excel导出 (2)
- LLM Provider (3)
- 工具注册与执行 (4)
- 核心工具 (12)
- 三层护栏 (6)
- 上下文管理 (4)
- ReAct执行器 (3)

## 后续规划

- [ ] 对话历史持久化
- [ ] 反馈系统（点赞/点踩）
- [ ] Agent评估体系
- [ ] 更多工具接入
- [ ] 工作流编排
- [ ] 知识库检索增强 (RAG)
- [ ] 多轮对话优化
- [ ] 生产环境部署配置
