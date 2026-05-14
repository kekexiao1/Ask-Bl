# AskBI

自然语言提问 → LLM 生成 SQL → 查询数据库 → 自动可视化图表

## 核心流程

```
用户输入 → LLM 生成 SQL → 安全校验 → 查询 MySQL → 自动图表 + 表格
```

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | React 18 + TypeScript + Vite + Ant Design 5 + react-plotly.js + zustand |
| 后端 | FastAPI + SQLAlchemy 2.0 + PyMySQL + OpenAI SDK + sqlglot(AST) + Plotly + Pandas |
| 语义层 | Qdrant 向量检索 + SentenceTransformer + Entity Resolution |

## 功能特性

- **自然语言 → SQL** — 输入中文问题，LLM 自动生成 MySQL 查询语句
- **智能图表推荐** — 根据数据特征自动选择柱状图/折线图/饼图/散点图
- **流式响应** — 后端逐步推送进度，前端实时显示处理状态
- **SQL 安全** — 基于 sqlglot AST 解析的只读校验（非正则），拦截 DDL/DML/多语句
- **语义层** — 数据字典 + Few-Shot 示例库 + Entity Resolution（部门名称→ID 映射）
- **向量检索** — Few-Shot 相似度召回（Qdrant + SentenceTransformer，含 Jaccard 回退）
- **流式/非流式双接口** — 可选同步或流式查询
- **配置持久化** — 前端 UI 修改配置后自动写入 `.env` 文件
- **多轮对话** — 携带完整会话上下文追问/修正，支持"改成饼图""北京地区呢"等自然后续问题
- **结果摘要** — 自动生成 ≤200 字符的结果摘要注入 Prompt，让 LLM 理解上一轮结果并正确回应追问
- **会话管理** — 内存会话存储，30 分钟 TTL 自动清理，线程安全
- **限流保护** — 内存滑动窗口限流（20 req/60s per IP）

## 快速开始

### 前置依赖

- Python >= 3.11
- Node.js >= 18
- pnpm
- MySQL 数据库
- LLM API（兼容 OpenAI 协议即可，如 MiniMax、DeepSeek 等）

### 1. 后端

```bash
# 克隆后进入项目
cd AskBI/backend

# 安装依赖
pip install -r requirements.txt

# 或者以可编辑模式安装（推荐）
pip install -e .

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入 LLM_API_KEY、DB_HOST/DB_PASSWORD/DB_DATABASE 等

# 启动
uvicorn app.main:app --reload --port 8000
```

### 2. 前端

```bash
cd AskBI/frontend

pnpm install

pnpm run dev
```

浏览器访问 `http://localhost:5173`

### 3. 初始化数据库

```bash
# 项目附带了示例建表脚本
mysql -u root -p < init_database_large.sql

# 如需生成更多测试数据
python generate_large_data.py
```

## 配置文件

通过 `backend/.env` 配置（编辑后无需重启，前端 UI 修改也会写入此文件）：

```ini
# LLM
LLM_PROVIDER=openai
LLM_API_KEY=sk-xxx
LLM_API_BASE=https://api.openai.com/v1
LLM_MODEL=gpt-4o
LLM_TEMPERATURE=0.1

# MySQL
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your-password
DB_DATABASE=your-database

# SQL 安全
SQL_MAX_ROWS=1000          # 查询最大返回行数
SQL_READ_ONLY=true         # 强制只读模式
SQL_TIMEOUT_SECONDS=30     # 查询超时

# 向量检索（Embedding）
EMBEDDING_MODEL_PATH=BAAI/bge-base-zh-v1.5   # SentenceTransformer 模型路径或 HuggingFace 模型名
EMBEDDING_DIMENSION=768                       # 向量维度（需与模型匹配）
QDRANT_STORAGE_PATH=data/qdrant_storage       # Qdrant 本地存储路径（留空使用默认）
```

## 项目结构

```
AskBI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # pydantic-settings 配置（从 .env 加载）
│   │   ├── api/
│   │   ├── conversation/
│   │   │   └── store.py         # 多轮对话会话存储（内存 + TTL）
│   │   │   ├── query.py         # 核心查询编排（非流式 + 流式 + 多轮）
│   │   │   ├── router.py        # 路由注册
│   │   │   └── schemas.py       # Pydantic 请求/响应模型
│   │   ├── llm/
│   │   │   ├── client.py        # LLM 调用封装（OpenAI 协议）
│   │   │   ├── prompts.py       # Prompt 模板（含字段名/日期约束）
│   │   │   ├── parser.py        # LLM 响应解析（提取 SQL）
│   │   │   └── time_parser.py   # Python 规则日期解析
│   │   ├── database/
│   │   │   ├── engine.py        # SQLAlchemy 引擎管理
│   │   │   ├── executor.py      # SQL 执行 + AST 安全校验
│   │   │   └── schema.py        # 数据库 Schema 反射与缓存
│   │   ├── knowledge/
│   │   │   ├── loader.py        # 数据字典 + Few-Shot + Entity Resolution
│   │   │   ├── embedding_index.py  # Qdrant 向量检索
│   │   │   ├── data_dictionary.yaml  # 业务指标定义
│   │   │   └── few_shot_library.csv  # 示例 SQL 库
│   │   └── visualization/
│   │       ├── charts.py        # Plotly 图表生成
│   │       └── router.py        # 图表类型推荐
│   ├── tests/                   # 6 个测试文件，~90 个测试用例
│   ├── pyproject.toml           # PEP 621 项目元数据
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # axios 客户端 + API 封装
│   │   ├── components/          # ChatView, ChartCard, DataTable, SqlBlock 等
│   │   ├── hooks/               # zustand store（useHistory, useSettings, useQuery）
│   │   ├── layouts/             # MainLayout (Ant Design ProLayout)
│   │   ├── pages/               # SettingsPage
│   │   └── types/               # TypeScript 类型定义
│   ├── package.json
│   └── vite.config.ts
├── init_database_large.sql      # 示例数据建表脚本
├── generate_large_data.py       # 测试数据生成
├── design.md                    # 完整架构设计文档
├── task.md                      # 实施任务清单
└── README.md
```

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/query` | 非流式查询 |
| POST | `/api/query/stream` | 流式查询（NDJSON） |
| POST | `/api/query/retry` | 带自动重试的查询 |
| GET | `/api/schema` | 获取数据库 Schema |
| POST | `/api/validate-sql` | SQL 语法校验 |
| POST | `/api/settings/update` | 更新运行配置 |
| GET | `/api/health/db` | 数据库连接健康检查 |

## 运行测试

```bash
cd backend
pytest tests/ -v
```

## 安全设计

- **sqlglot AST 解析** — 非正则方法校验 SQL，递归遍历整棵语法树确保只读
- **只读模式** — 禁止 DDL/DML（INSERT/UPDATE/DELETE/DROP/CREATE/ALTER/TRUNCATE 等）
- **多语句拦截** — 一次性提交多条 SQL 自动拒绝
- **LIMIT 智能注入** — 无 LIMIT 自动追加，超过阈值自动截断，防止拉取全部数据
- **查询超时** — 可配置的超时保护
- **输入关键词过滤** — 第一道防线
- **限流保护** — 按 IP 限流

## License

[MIT License](LICENSE)



