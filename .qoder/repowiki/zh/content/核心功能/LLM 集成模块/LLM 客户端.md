# LLM 客户端

<cite>
**本文引用的文件**
- [client.py](file://backend/app/llm/client.py)
- [prompts.py](file://backend/app/llm/prompts.py)
- [parser.py](file://backend/app/llm/parser.py)
- [config.py](file://backend/app/config.py)
- [query.py](file://backend/app/api/query.py)
- [schemas.py](file://backend/app/api/schemas.py)
- [time_parser.py](file://backend/app/llm/time_parser.py)
- [loader.py](file://backend/app/knowledge/loader.py)
- [data_dictionary.yaml](file://backend/app/knowledge/data_dictionary.yaml)
- [few_shot_library.csv](file://backend/app/knowledge/few_shot_library.csv)
- [QueryPage.tsx](file://frontend/src/pages/QueryPage.tsx)
- [query.ts](file://frontend/src/api/query.ts)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考量](#性能考量)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件为 LLM 客户端的技术文档，聚焦于 LLMClient 类的设计与实现，涵盖 OpenAI API 客户端初始化、配置参数管理（模型选择、温度参数、API 密钥与基础 URL）、generate 方法的消息格式化与调用流程、错误处理机制（速率限制、API 错误、空响应），以及 generate_sql 方法如何组织系统提示与用户提示并完成 SQL 生成的完整流程。同时提供配置示例、使用方法与故障排除建议，帮助开发者快速集成与稳定运行。

## 项目结构
后端采用模块化设计，LLM 客户端位于 backend/app/llm 目录，配合知识库（data dictionary 与 few-shot 示例）、时间解析器、API 层与前端交互层共同完成“自然语言 → SQL → 数据 → 可视化”的闭环。

```mermaid
graph TB
subgraph "后端"
CFG["配置(Settings)<br/>config.py"]
QRY["查询处理(handle_query)<br/>api/query.py"]
LLM["LLM 客户端(LLMClient)<br/>llm/client.py"]
PROMPT["提示词构建(build_system_prompt, build_user_prompt)<br/>llm/prompts.py"]
PARSE["响应解析(parse_llm_response)<br/>llm/parser.py"]
TIME["时间解析(parse_time_range, strip_time_phrases)<br/>llm/time_parser.py"]
KNOW["知识加载(KnowledgeLoader)<br/>knowledge/loader.py"]
SCHEMA["数据库 Schema 获取<br/>database/schema.py"]
EXEC["SQL 执行(execute_sql)<br/>database/executor.py"]
RESP["响应模型(QueryResponse)<br/>api/schemas.py"]
end
subgraph "前端"
UI["查询页面(QueryPage)<br/>frontend/src/pages/QueryPage.tsx"]
API["API 客户端(query.ts)<br/>frontend/src/api/query.ts"]
end
UI --> API
API --> QRY
QRY --> LLM
LLM --> PROMPT
LLM --> PARSE
QRY --> TIME
QRY --> KNOW
QRY --> SCHEMA
QRY --> EXEC
QRY --> RESP
```

图示来源
- [config.py:1-47](file://backend/app/config.py#L1-L47)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [QueryPage.tsx:17-65](file://frontend/src/pages/QueryPage.tsx#L17-L65)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)

章节来源
- [config.py:1-47](file://backend/app/config.py#L1-L47)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)

## 核心组件
- LLMClient：封装 OpenAI 客户端初始化与调用，负责消息格式化、调用与错误处理。
- 提示词构建：build_system_prompt 与 build_user_prompt 将 schema、few-shot、定义与用户问题组合为系统与用户消息。
- 响应解析：parse_llm_response 提取 SQL、解释与错误，validate_sql 校验语法与安全。
- 时间解析：parse_time_range 识别自然语言中的时间范围，strip_time_phrases 清理问题中的时间短语。
- 知识加载：KnowledgeLoader 加载指标定义与 few-shot 示例，用于增强提示词。
- API 层：handle_query 组织完整流程，包含输入安全检查、Schema 获取、LLM 调用、解析与执行 SQL。
- 配置：Settings 提供 LLM 与数据库、安全与服务端口等配置项。

章节来源
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

## 架构总览
LLM 客户端在整体流程中的位置如下：

```mermaid
sequenceDiagram
participant FE as "前端"
participant API as "FastAPI 接口(api/query.py)"
participant LLM as "LLMClient(client.py)"
participant OA as "OpenAI API"
participant DB as "数据库执行"
FE->>API : 发送自然语言查询
API->>API : 输入安全检查/获取 Schema
API->>API : 解析时间范围/加载知识
API->>LLM : generate_sql(系统提示+用户提示)
LLM->>OA : chat.completions.create(model, messages, temperature)
OA-->>LLM : 返回响应
LLM-->>API : 原始 SQL 文本
API->>API : 解析响应/校验 SQL
API->>DB : 执行 SQL
DB-->>API : 结果集
API-->>FE : 返回数据、图表与耗时
```

图示来源
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [client.py:25-62](file://backend/app/llm/client.py#L25-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)

## 详细组件分析

### LLMClient 类设计与实现
- 初始化
  - 从 Settings 读取 llm_provider、llm_api_key、llm_api_base、llm_model、llm_temperature。
  - 使用 OpenAI SDK 创建客户端实例。
- generate 方法
  - 组装消息列表（system/user），调用 chat.completions.create。
  - 重试策略：对速率限制与 API 错误最多重试一次；若仍失败抛出 LLMException。
  - 内容校验：若返回内容为空，抛出 LLMException。
- generate_sql 方法
  - 通过 build_system_prompt 与 build_user_prompt 组合系统与用户消息。
  - 调用 generate 返回原始文本，交由上层解析与执行。

```mermaid
classDiagram
class LLMClient {
-_model : str
-_temperature : float
-_client : OpenAI
+__init__(config : Settings)
+generate(messages : list[dict]) str
+generate_sql(user_query : str, schema_text : str, few_shot_text : str, definitions_text : str, time_desc : str|None) str
}
class Settings {
+llm_provider : str
+llm_api_key : str
+llm_api_base : str
+llm_model : str
+llm_temperature : float
}
LLMClient --> Settings : "读取配置"
```

图示来源
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

章节来源
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

### 提示词构建与 SQL 生成流程
- 系统提示构建
  - build_system_prompt 接收 schema_text、few_shot_text、definitions_text，拼接模板与可选部分。
  - 模板强制两步思维链：先分析数据粒度与 JOIN 关系，再输出 SQL。
  - 明确约束：仅使用 schema 中字段与枚举值；严格使用 {start_date}/{end_date} 占位符。
- 用户提示构建
  - build_user_prompt 在存在时间描述时，强调直接使用占位符，禁止二次推算。
  - 追加用户问题。
- generate_sql 流程
  - 组装 messages 并调用 generate。
  - 上层解析器负责提取 SQL、解释与错误判断。

```mermaid
flowchart TD
Start(["开始"]) --> BuildSys["构建系统提示<br/>build_system_prompt"]
BuildSys --> BuildUser["构建用户提示<br/>build_user_prompt"]
BuildUser --> ComposeMsg["组装消息列表<br/>system + user"]
ComposeMsg --> CallLLM["调用 generate<br/>chat.completions.create"]
CallLLM --> ParseResp["解析响应<br/>parse_llm_response"]
ParseResp --> Validate["校验 SQL<br/>validate_sql"]
Validate --> Exec["执行 SQL"]
Exec --> End(["结束"])
```

图示来源
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-62](file://backend/app/llm/client.py#L48-L62)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)

章节来源
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-62](file://backend/app/llm/client.py#L48-L62)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)

### 错误处理机制
- 速率限制与 API 错误
  - 捕获 RateLimitError 与 APIError，最多重试一次；第二次仍失败抛出 LLMException。
- 空响应处理
  - 若 choices[0].message.content 为空，抛出 LLMException。
- 上层统一异常
  - handle_query 捕获 LLMException 并返回 QueryResponse.error。
- 响应解析错误
  - parse_llm_response 返回 LLMResponse.error 或提取 SQL 与解释；validate_sql 校验非空、以 SELECT/ WITH 开头且不含黑名单关键字。

```mermaid
flowchart TD
Enter(["进入 generate"]) --> TryCall["尝试调用 OpenAI API"]
TryCall --> RespOK{"返回内容非空？"}
RespOK -- 否 --> RaiseEmpty["抛出 LLMException(空响应)"]
RespOK -- 是 --> Done["返回内容"]
TryCall --> CatchRate{"捕获速率限制？"}
CatchRate -- 是 --> Retry{"是否已重试过？"}
Retry -- 否 --> TryCall
Retry -- 是 --> RaiseRate["抛出 LLMException(频率超限)"]
TryCall --> CatchAPI{"捕获 API 错误？"}
CatchAPI -- 是 --> RetryAPI{"是否已重试过？"}
RetryAPI -- 否 --> TryCall
RetryAPI -- 是 --> RaiseAPI["抛出 LLMException(API 错误)"]
```

图示来源
- [client.py:25-47](file://backend/app/llm/client.py#L25-L47)

章节来源
- [client.py:25-47](file://backend/app/llm/client.py#L25-L47)
- [query.py:136-145](file://backend/app/api/query.py#L136-L145)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)

### 配置参数管理
- LLM 参数
  - llm_provider：供应商标识（默认 openai）。
  - llm_api_key：API 密钥。
  - llm_api_base：基础 URL（默认 OpenAI 公共接口）。
  - llm_model：模型名称（默认 gpt-4o）。
  - llm_temperature：采样温度（默认 0.1）。
- 数据库与安全
  - db_host/port/user/password/database：MySQL 连接信息。
  - sql_max_rows/sql_read_only/sql_timeout_seconds：SQL 安全与超时控制。
- 服务端口
  - backend_host/backend_port：后端服务监听地址与端口。
- UI 语言
  - ui_language：界面语言（默认 zh）。

章节来源
- [config.py:8-47](file://backend/app/config.py#L8-L47)

### 使用方法与集成要点
- 前端调用
  - QueryPage.tsx 通过 sendQuery 发送查询，接收 QueryResult 并渲染数据、图表与日志。
  - query.ts 封装 /api/query 请求，传入 query 与 session_id。
- 后端处理
  - handle_query 组织流程：输入安全检查、Schema 获取、时间解析、知识加载、LLM 生成、解析与执行 SQL，并返回 QueryResponse。
- LLM 客户端
  - 通过 LLMClient.generate_sql 传入 schema_text、few_shot_text、definitions_text、time_desc，获得原始 SQL 文本。
  - 上层 parse_llm_response 与 validate_sql 确保输出安全与正确。

章节来源
- [QueryPage.tsx:17-65](file://frontend/src/pages/QueryPage.tsx#L17-L65)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [client.py:48-62](file://backend/app/llm/client.py#L48-L62)

## 依赖关系分析

```mermaid
graph LR
CFG["Settings(config.py)"] --> LLM["LLMClient(client.py)"]
PROMPT["prompts.py"] --> LLM
LLM --> OA["OpenAI SDK"]
LLM --> PARSE["parser.py"]
QRY["api/query.py"] --> LLM
QRY --> TIME["time_parser.py"]
QRY --> KNOW["knowledge/loader.py"]
QRY --> RESP["api/schemas.py"]
FE_UI["frontend QueryPage.tsx"] --> FE_API["frontend query.ts"]
FE_API --> QRY
```

图示来源
- [config.py:8-47](file://backend/app/config.py#L8-L47)
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [schemas.py:4-67](file://backend/app/api/schemas.py#L4-L67)
- [QueryPage.tsx:17-65](file://frontend/src/pages/QueryPage.tsx#L17-L65)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)

章节来源
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)

## 性能考量
- 重试策略：generate 对速率限制与 API 错误进行一次性重试，减少瞬时波动影响。
- 日志记录：generate 记录模型、尝试次数与响应长度，便于监控与排障。
- 解析与校验：parse_llm_response 与 validate_sql 在返回前进行内容与语法校验，避免无效 SQL 影响数据库。
- 前端渲染：QueryPage.tsx 使用骨架屏与条件渲染优化用户体验。

章节来源
- [client.py:25-47](file://backend/app/llm/client.py#L25-L47)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [QueryPage.tsx:67-110](file://frontend/src/pages/QueryPage.tsx#L67-L110)

## 故障排除指南
- 速率限制
  - 现象：出现速率限制错误，generate 会在第一次捕获后重试，第二次仍失败会抛出 LLMException。
  - 处理：降低并发、调整温度或更换模型；检查上游配额。
- API 错误
  - 现象：OpenAI API 返回错误，generate 重试一次后仍失败会抛出 LLMException。
  - 处理：确认 API 密钥与基础 URL 正确；检查网络连通性。
- 空响应
  - 现象：choices[0].message.content 为空，抛出 LLMException。
  - 处理：检查模型可用性与提示词完整性；适当增加 few-shot 与定义。
- SQL 解析失败
  - 现象：parse_llm_response 返回 error 或 validate_sql 返回 False。
  - 处理：检查提示词模板与时间占位符；确保输出包含 ```sql 代码块或明确的 SQL 标记。
- 输入安全拦截
  - 现象：_check_input_safe 拦截包含危险关键字的输入。
  - 处理：仅允许查询类 SQL，避免 DDL/DML/DDL 关键字。
- 时间解析不一致
  - 现象：time_parser 未匹配到时间或匹配冲突。
  - 处理：确保问题中包含明确时间短语；strip_time_phrases 已清理重复短语。

章节来源
- [client.py:25-47](file://backend/app/llm/client.py#L25-L47)
- [query.py:101-104](file://backend/app/api/query.py#L101-L104)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)

## 结论
LLMClient 通过清晰的初始化与调用流程、完善的错误处理与重试策略，结合系统化的提示词构建与响应解析，实现了从自然语言到安全 SQL 的稳健转换。配合知识库与时间解析能力，能够稳定地支持 BI 场景下的复杂查询需求。建议在生产环境中关注速率限制与配额管理，合理设置温度与模型，并持续优化提示词模板与 few-shot 示例以提升输出质量。

## 附录

### 配置示例（Settings）
- LLM
  - llm_provider: openai
  - llm_api_key: sk-...
  - llm_api_base: https://api.openai.com/v1
  - llm_model: gpt-4o
  - llm_temperature: 0.1
- 数据库与安全
  - db_host: 127.0.0.1
  - db_port: 3306
  - db_user: root
  - db_password: ...
  - db_database: ...
  - sql_max_rows: 1000
  - sql_read_only: True
  - sql_timeout_seconds: 30
- 服务端口
  - backend_host: 0.0.0.0
  - backend_port: 8000
- UI
  - ui_language: zh

章节来源
- [config.py:8-47](file://backend/app/config.py#L8-L47)

### 前端调用示例
- QueryPage.tsx
  - 通过 sendQuery 发送 query 与 session_id，接收 QueryResult 并渲染数据、图表与日志。
- query.ts
  - /api/query 的封装，支持发送查询与获取 Schema、验证 SQL、更新设置。

章节来源
- [QueryPage.tsx:17-65](file://frontend/src/pages/QueryPage.tsx#L17-L65)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)