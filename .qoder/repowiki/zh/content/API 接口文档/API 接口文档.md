# API 接口文档

<cite>
**本文引用的文件**
- [backend/app/main.py](file://backend/app/main.py)
- [backend/app/api/router.py](file://backend/app/api/router.py)
- [backend/app/api/query.py](file://backend/app/api/query.py)
- [backend/app/api/schemas.py](file://backend/app/api/schemas.py)
- [backend/app/config.py](file://backend/app/config.py)
- [backend/app/database/engine.py](file://backend/app/database/engine.py)
- [backend/app/database/schema.py](file://backend/app/database/schema.py)
- [backend/app/database/executor.py](file://backend/app/database/executor.py)
- [backend/app/llm/client.py](file://backend/app/llm/client.py)
- [backend/app/visualization/router.py](file://backend/app/visualization/router.py)
- [backend/app/knowledge/loader.py](file://backend/app/knowledge/loader.py)
- [backend/app/knowledge/data_dictionary.yaml](file://backend/app/knowledge/data_dictionary.yaml)
- [backend/app/knowledge/few_shot_library.csv](file://backend/app/knowledge/few_shot_library.csv)
- [frontend/src/api/client.ts](file://frontend/src/api/client.ts)
- [frontend/src/api/query.ts](file://frontend/src/api/query.ts)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能与安全考虑](#性能与安全考虑)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件为 AskBI 系统的完整 API 接口文档，覆盖以下接口类型：
- 查询接口：自然语言 → SQL → 数据 → 图表
- 配置管理接口：动态更新数据库与 LLM 配置
- 数据库模式接口：Schema 获取与刷新
- SQL 验证接口：对 SQL 语法进行快速校验

文档提供每个端点的 HTTP 方法、URL 模式、请求参数、响应格式、请求示例、响应示例、错误码说明、认证与请求头要求、数据格式规范、最佳实践、常见错误处理以及版本管理策略与向后兼容性说明。

## 项目结构
后端基于 FastAPI 构建，采用模块化设计：
- 应用入口与中间件：应用启动、CORS 配置、路由挂载
- API 层：统一前缀 /api 的路由集合
- 数据层：数据库引擎、Schema 抽取与缓存、SQL 执行器
- 知识库：指标定义与示例 SQL 加载
- LLM 层：OpenAI 客户端封装与提示词构建
- 可视化层：根据结果自动推荐图表类型并生成 Plotly JSON

```mermaid
graph TB
subgraph "前端"
FE_Client["Axios 客户端<br/>基础 URL/拦截器"]
FE_Query["查询/Schema/验证/设置调用"]
end
subgraph "后端"
Main["FastAPI 应用<br/>CORS/路由挂载"]
Router["API 路由<br/>/api 前缀"]
QueryHandler["查询处理器<br/>query.py"]
DBEngine["数据库引擎<br/>engine.py"]
SchemaMgr["Schema 管理<br/>schema.py"]
Executor["SQL 执行器<br/>executor.py"]
LLM["LLM 客户端<br/>client.py"]
Viz["图表推荐<br/>visualization/router.py"]
Know["知识库加载<br/>knowledge/loader.py"]
end
FE_Client --> Main
FE_Query --> FE_Client
Main --> Router
Router --> QueryHandler
QueryHandler --> LLM
QueryHandler --> SchemaMgr
QueryHandler --> Executor
QueryHandler --> Viz
SchemaMgr --> DBEngine
Executor --> DBEngine
Know --> QueryHandler
```

图示来源
- [backend/app/main.py:15-29](file://backend/app/main.py#L15-L29)
- [backend/app/api/router.py:20](file://backend/app/api/router.py#L20)
- [backend/app/api/query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [backend/app/database/engine.py:11-24](file://backend/app/database/engine.py#L11-L24)
- [backend/app/database/schema.py:21-66](file://backend/app/database/schema.py#L21-L66)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [backend/app/visualization/router.py:48-92](file://backend/app/visualization/router.py#L48-L92)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)

章节来源
- [backend/app/main.py:15-29](file://backend/app/main.py#L15-L29)
- [backend/app/api/router.py:20](file://backend/app/api/router.py#L20)

## 核心组件
- 应用与路由
  - 应用名称、版本、描述在应用初始化时定义
  - 允许跨域访问（开发环境）
  - 统一挂载 /api 前缀的路由
- 查询处理链路
  - 输入安全检查（黑名单关键词）
  - Schema 获取与缓存
  - 时间范围解析与占位符清理
  - 知识库检索（指标定义、示例 SQL）
  - LLM 生成 SQL
  - 解析 LLM 输出
  - 执行 SQL（只读、上限注入、超时控制）
  - 自动图表推荐与渲染数据清洗
- 数据库与执行
  - 单例引擎、连接池配置
  - Schema 抽取与缓存
  - SQL 执行器：只读模式、黑名单过滤、LIMIT 注入、超时控制
- LLM 客户端
  - OpenAI SDK 封装，支持重试与速率限制处理
- 可视化
  - 基于数据类型的图表推荐（折线、饼图、柱状、散点、表格）

章节来源
- [backend/app/main.py:15-29](file://backend/app/main.py#L15-L29)
- [backend/app/api/query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [backend/app/database/engine.py:11-24](file://backend/app/database/engine.py#L11-L24)
- [backend/app/database/schema.py:21-66](file://backend/app/database/schema.py#L21-L66)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [backend/app/visualization/router.py:48-92](file://backend/app/visualization/router.py#L48-L92)

## 架构总览
下图展示一次典型查询请求从前端到数据库的完整流程：

```mermaid
sequenceDiagram
participant FE as "前端"
participant API as "API 路由"
participant Q as "查询处理器"
participant K as "知识库"
participant L as "LLM 客户端"
participant S as "Schema 管理"
participant E as "SQL 执行器"
participant DB as "数据库"
FE->>API : POST /api/query
API->>Q : handle_query(request)
Q->>S : 获取 Schema 文本
Q->>K : 查找指标定义/示例 SQL
Q->>L : 生成 SQL
L-->>Q : 返回原始 SQL
Q->>Q : 解析 LLM 输出/清理占位符
Q->>E : 执行 SQL只读/注入 LIMIT/超时
E->>DB : 执行查询
DB-->>E : 结果集
E-->>Q : QueryResult
Q->>Q : 推荐图表/清洗 Plotly JSON
Q-->>API : QueryResponse
API-->>FE : JSON 响应
```

图示来源
- [backend/app/api/router.py:23-29](file://backend/app/api/router.py#L23-L29)
- [backend/app/api/query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [backend/app/database/schema.py:69-91](file://backend/app/database/schema.py#L69-L91)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/llm/client.py:48-62](file://backend/app/llm/client.py#L48-L62)

## 详细组件分析

### 查询接口
- 端点
  - POST /api/query
  - POST /api/query/retry
- 请求体
  - query: 用户自然语言问题（必填）
  - session_id: 会话 ID（可选，用于多轮对话）
- 响应体
  - success: 是否成功
  - sql: LLM 生成的 SQL（可能为 null）
  - explanation: LLM 对生成 SQL 的解释（可能为 null）
  - data: 数据结果（列名、行数组、总行数）
  - chart: 图表信息（类型、X/Y 列、标题、Plotly JSON）
  - elapsed_ms: 处理耗时（毫秒）
  - error: 错误信息（失败时）
- 请求示例
  - POST /api/query
  - 请求体
    - query: "查询每天的活跃用户数"
    - session_id: ""
- 响应示例
  - 成功
    - {
        "success": true,
        "sql": "SELECT ...",
        "explanation": "根据时间维度聚合...",
        "data": {"columns": [...], "rows": [...], "total_rows": 30},
        "chart": {"chart_type": "line", "x_col": "day", "y_col": "dau", "title": "活跃用户趋势", "plotly_json": {...}},
        "elapsed_ms": 1234,
        "error": null
      }
  - 失败
    - {
        "success": false,
        "sql": null,
        "explanation": null,
        "data": null,
        "chart": null,
        "elapsed_ms": 0,
        "error": "LLM 返回内容为空"
      }
- 错误码与说明
  - 400: 请求参数缺失或不合法
  - 500: 服务器内部错误
  - LLM 相关：API 调用失败、频率超限、返回内容为空
  - SQL 执行：只读限制、包含禁用关键字、超时、语法错误
- 认证与请求头
  - 无认证要求；Content-Type: application/json
- 最佳实践
  - 在调用 /api/query/retry 之前先尝试普通查询，仅在失败时使用重试
  - 合理设置 session_id 以支持多轮对话场景
  - 对返回的 chart.plotly_json 进行前端安全渲染
- 常见错误处理
  - LLM 返回空内容：检查 LLM 配置与网络
  - SQL 不是 SELECT：确认只读模式配置
  - 超时：调整 sql_timeout_seconds 或减少查询复杂度
  - 无 Schema：先调用 /api/schema/refresh 刷新 Schema

章节来源
- [backend/app/api/router.py:23-34](file://backend/app/api/router.py#L23-L34)
- [backend/app/api/router.py:32-34](file://backend/app/api/router.py#L32-L34)
- [backend/app/api/schemas.py:4-38](file://backend/app/api/schemas.py#L4-L38)
- [backend/app/api/query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/llm/client.py:11-12](file://backend/app/llm/client.py#L11-L12)

### 配置管理接口
- 端点
  - POST /api/settings/update
- 请求体
  - 支持字段（均可选）
    - db_host, db_port, db_user, db_password, db_database
    - llm_api_key, llm_api_base, llm_model
    - sql_max_rows, sql_timeout_seconds
- 响应体
  - success: 是否成功
  - updated: 实际更新的字段列表
- 请求示例
  - POST /api/settings/update
  - 请求体
    - db_host: "127.0.0.1"
    - db_port: 3306
    - llm_api_key: "sk-..."
    - sql_max_rows: 1000
- 响应示例
  - {
      "success": true,
      "updated": ["db_host", "db_port", "llm_api_key"]
    }
- 错误码与说明
  - 400: 参数不合法
  - 500: 服务器内部错误
- 认证与请求头
  - 无认证要求；Content-Type: application/json
- 最佳实践
  - 更新数据库配置后，建议触发 /api/schema/refresh 以使 Schema 生效
  - 分批更新配置项，便于回滚
- 常见错误处理
  - 数据库连接失败：检查凭据与网络连通性
  - LLM 配置无效：确认 API Key 与 Base URL 正确

章节来源
- [backend/app/api/router.py:61-66](file://backend/app/api/router.py#L61-L66)
- [backend/app/api/schemas.py:55-66](file://backend/app/api/schemas.py#L55-L66)
- [backend/app/config.py:42-46](file://backend/app/config.py#L42-L46)

### 数据库模式接口
- 端点
  - GET /api/schema
  - POST /api/schema/refresh
- 请求体
  - GET /api/schema：无
  - POST /api/schema/refresh：无
- 响应体
  - success: 是否成功
  - schema_text: Schema 文本（可能为 null）
  - error: 错误信息（失败时）
- 请求示例
  - GET /api/schema
- 响应示例
  - 成功
    - {
        "success": true,
        "schema_text": "## 表 user_login\n- user_id (int, 主键)\n- login_time (datetime)\n...",
        "error": null
      }
  - 失败
    - {
        "success": false,
        "schema_text": null,
        "error": "无法连接数据库"
      }
- 错误码与说明
  - 500: 服务器内部错误
- 认证与请求头
  - 无认证要求；Content-Type: application/json
- 最佳实践
  - 在首次部署或数据库结构变更后调用 /api/schema/refresh
  - 将 schema_text 缓存至前端，减少重复请求
- 常见错误处理
  - 数据库不可达：检查连接串与网络
  - 权限不足：确保数据库用户具备元数据查询权限

章节来源
- [backend/app/api/router.py:37-53](file://backend/app/api/router.py#L37-L53)
- [backend/app/api/schemas.py:40-44](file://backend/app/api/schemas.py#L40-L44)
- [backend/app/database/schema.py:69-91](file://backend/app/database/schema.py#L69-L91)
- [backend/app/database/schema.py:103-105](file://backend/app/database/schema.py#L103-L105)

### SQL 验证接口
- 端点
  - POST /api/validate-sql
- 请求体
  - sql: 待校验的 SQL 语句（必填）
- 响应体
  - valid: 是否通过校验
  - error: 错误信息（未通过时）
- 请求示例
  - POST /api/validate-sql
  - 请求体
    - sql: "SELECT COUNT(*) FROM orders"
- 响应示例
  - 成功
    - {
        "valid": true,
        "error": null
      }
  - 失败
    - {
        "valid": false,
        "error": "SQL 语法校验未通过"
      }
- 错误码与说明
  - 400: 请求参数缺失
  - 500: 服务器内部错误
- 认证与请求头
  - 无认证要求；Content-Type: application/json
- 最佳实践
  - 在提交最终查询前，先调用该接口进行快速语法检查
- 常见错误处理
  - 语法错误：修正 SQL 后重试

章节来源
- [backend/app/api/router.py:55-58](file://backend/app/api/router.py#L55-L58)
- [backend/app/api/schemas.py:46-53](file://backend/app/api/schemas.py#L46-L53)

### 前端集成指南
- 基础客户端
  - Axios 实例，支持基础 URL、超时、统一 JSON 头
  - 响应拦截器统一处理网络/超时/HTTP 错误
- 查询调用
  - 发送 /api/query：携带 query 与 session_id
  - 获取 /api/schema：若失败抛出异常
  - 提交 /api/validate-sql：传入 sql
  - 更新 /api/settings/update：传入配置对象
- 示例路径
  - [前端客户端:3-7](file://frontend/src/api/client.ts#L3-L7)
  - [查询/Schema/验证/设置:4-34](file://frontend/src/api/query.ts#L4-L34)

章节来源
- [frontend/src/api/client.ts:3-7](file://frontend/src/api/client.ts#L3-L7)
- [frontend/src/api/query.ts:4-34](file://frontend/src/api/query.ts#L4-L34)

## 依赖关系分析

```mermaid
classDiagram
class Settings {
+llm_provider : string
+llm_api_key : string
+llm_api_base : string
+llm_model : string
+db_host : string
+db_port : int
+db_user : string
+db_password : string
+db_database : string
+sql_max_rows : int
+sql_read_only : bool
+sql_timeout_seconds : int
+db_url() string
}
class LLMClient {
+generate(messages) string
+generate_sql(user_query, schema_text, few_shot_text, definitions_text, time_desc) string
}
class KnowledgeLoader {
+reload() void
+find_definitions(query) string
+find_few_shots(query, top_k) string
}
class SchemaManager {
+get_schema(force_refresh) list
+get_schema_text(force_refresh) string
+refresh_schema() string
}
class QueryExecutor {
+execute_sql(sql, time_range, config) QueryResult
}
class QueryHandler {
+handle_query(request) QueryResponse
+handle_query_with_retry(request) QueryResponse
}
Settings <.. LLMClient : "读取配置"
Settings <.. QueryExecutor : "读取超时/行数限制"
Settings <.. QueryHandler : "读取模型/温度"
KnowledgeLoader <.. QueryHandler : "指标定义/示例"
SchemaManager <.. QueryHandler : "Schema 文本"
LLMClient <.. QueryHandler : "生成 SQL"
QueryExecutor <.. QueryHandler : "执行 SQL"
```

图示来源
- [backend/app/config.py:8-46](file://backend/app/config.py#L8-L46)
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)
- [backend/app/database/schema.py:21-66](file://backend/app/database/schema.py#L21-L66)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/api/query.py:88-182](file://backend/app/api/query.py#L88-L182)

章节来源
- [backend/app/config.py:8-46](file://backend/app/config.py#L8-L46)
- [backend/app/api/query.py:88-182](file://backend/app/api/query.py#L88-L182)

## 性能与安全考虑
- 性能
  - 连接池：数据库引擎使用固定池大小与预检测，降低连接开销
  - 超时控制：SQL 执行器内置超时，防止长查询阻塞
  - 行数限制：自动注入 LIMIT，避免大结果集
  - 缓存：Schema 抽取结果带缓存时间戳，减少重复扫描
- 安全
  - 只读模式：强制只允许 SELECT 查询
  - 黑名单过滤：禁止 DROP/INSERT/UPDATE/DELETE/ALTER/TRUNCATE/EXEC 等高危关键字
  - 输入检查：拒绝包含危险关键词的自然语言输入
  - CORS：开发环境允许任意来源，生产需收紧
- 可靠性
  - LLM 客户端重试：在速率限制等瞬时错误时自动重试
  - 查询重试：第一次失败时自动二次生成 SQL 并执行

章节来源
- [backend/app/database/engine.py:11-24](file://backend/app/database/engine.py#L11-L24)
- [backend/app/database/executor.py:56-64](file://backend/app/database/executor.py#L56-L64)
- [backend/app/database/executor.py:95-97](file://backend/app/database/executor.py#L95-L97)
- [backend/app/database/schema.py:94-100](file://backend/app/database/schema.py#L94-L100)
- [backend/app/api/query.py:76-86](file://backend/app/api/query.py#L76-L86)
- [backend/app/llm/client.py:25-47](file://backend/app/llm/client.py#L25-L47)

## 故障排查指南
- 通用错误
  - 404/405：端点不存在或方法不匹配
  - 500：服务器内部错误，查看后端日志
- LLM 相关
  - 频率超限：等待后重试或调整配额
  - API 调用失败：检查 API Key 与 Base URL
  - 返回内容为空：确认模型与提示词构造
- SQL 执行
  - 只读限制：确保 SQL 以 SELECT 开头
  - 关键字过滤：移除 INSERT/UPDATE/DELETE/ALTER 等
  - 超时：缩短查询范围或增加超时阈值
  - 语法错误：使用 /api/validate-sql 快速定位
- Schema 获取
  - 无法连接数据库：检查凭据与网络
  - 无权限：赋予元数据查询权限
  - 缓存陈旧：调用 /api/schema/refresh 刷新

章节来源
- [backend/app/llm/client.py:39-46](file://backend/app/llm/client.py#L39-L46)
- [backend/app/database/executor.py:102-121](file://backend/app/database/executor.py#L102-L121)
- [backend/app/api/router.py:37-53](file://backend/app/api/router.py#L37-L53)

## 结论
本 API 文档覆盖了 AskBI 的核心能力：从自然语言到 SQL、数据与图表的完整链路，并提供了配置管理、Schema 管理与 SQL 校验能力。通过只读模式、黑名单过滤、超时与行数限制等安全与性能措施，保障系统稳定运行。建议在生产环境中收紧 CORS、启用鉴权，并结合监控与日志持续优化体验。

## 附录

### API 版本管理与兼容性
- 版本号
  - 应用版本在初始化时声明，当前版本为 0.1.0
- 兼容性策略
  - 新增字段：保持向后兼容，旧客户端可忽略新增字段
  - 删除字段：避免直接删除，改为标记为废弃并在后续版本移除
  - 修改语义：通过新增端点或版本化路径实现平滑过渡
- 建议
  - 前端在升级时保留对旧字段的支持窗口
  - 后端在变更 Schema 或行为时，先提供兼容路径再逐步淘汰

章节来源
- [backend/app/main.py:16-18](file://backend/app/main.py#L16-L18)

### 数据模型与字段说明
- QueryRequest
  - query: 用户自然语言问题
  - session_id: 会话标识
- QueryResponse
  - success: 是否成功
  - sql: 生成的 SQL
  - explanation: 解释文本
  - data: DataPayload
  - chart: ChartPayload
  - elapsed_ms: 耗时（毫秒）
  - error: 错误信息
- DataPayload
  - columns: 列名数组
  - rows: 行数组（字典形式）
  - total_rows: 总行数
- ChartPayload
  - chart_type: 图表类型
  - x_col: X 轴列名
  - y_col: Y 轴列名
  - title: 图表标题
  - plotly_json: Plotly JSON（可选）
- SchemaResponse
  - success: 是否成功
  - schema_text: Schema 文本
  - error: 错误信息
- ValidateSqlRequest
  - sql: 待校验 SQL
- ValidateSqlResponse
  - valid: 是否通过
  - error: 错误信息
- SettingsUpdateRequest
  - 支持字段：数据库与 LLM 相关配置项

章节来源
- [backend/app/api/schemas.py:4-66](file://backend/app/api/schemas.py#L4-L66)

### 知识库与示例
- 指标定义
  - YAML 文件包含指标名称、关键词、定义、计算逻辑与条件
- 示例 SQL
  - CSV 文件包含问答与对应 SQL 的示例，用于 LLM 提示词增强
- 加载流程
  - 初始化时读取 YAML 与 CSV，提供相似度匹配与关键词检索

章节来源
- [backend/app/knowledge/data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)
- [backend/app/knowledge/few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)