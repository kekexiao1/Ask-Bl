# SQL 解析器

<cite>
**本文引用的文件**
- [backend/app/llm/parser.py](file://backend/app/llm/parser.py)
- [backend/app/llm/client.py](file://backend/app/llm/client.py)
- [backend/app/api/query.py](file://backend/app/api/query.py)
- [backend/app/database/executor.py](file://backend/app/database/executor.py)
- [backend/app/config.py](file://backend/app/config.py)
- [backend/app/llm/prompts.py](file://backend/app/llm/prompts.py)
- [backend/app/database/schema.py](file://backend/app/database/schema.py)
- [backend/app/knowledge/loader.py](file://backend/app/knowledge/loader.py)
- [backend/app/knowledge/data_dictionary.yaml](file://backend/app/knowledge/data_dictionary.yaml)
- [backend/app/knowledge/few_shot_library.csv](file://backend/app/knowledge/few_shot_library.csv)
- [increase.sql](file://increase.sql)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件面向 SQL 解析器的技术文档，聚焦于从大语言模型（LLM）响应中提取与校验 SQL 的完整流程。文档涵盖以下要点：
- SQL 代码提取：支持 Markdown 代码块、带标签的 SQL 文本以及纯文本场景
- 解释文本解析：从 LLM 响应中分离“思考过程”与“SQL”
- 错误检测与修复：从响应中识别错误提示、过滤注释、限定只读与黑名单关键字
- 安全与执行：在执行前进行占位符替换、注入 LIMIT、只读与黑名单校验
- 配置与扩展：通过配置项控制 LLM 与数据库行为，便于横向扩展

## 项目结构
后端采用分层设计，SQL 解析器位于 LLM 层与数据库执行层之间，负责将 LLM 的自然语言响应转换为安全、可执行的 SQL，并返回解释文本与结果。

```mermaid
graph TB
subgraph "API 层"
Q["query.py<br/>请求处理与流程编排"]
end
subgraph "LLM 层"
C["client.py<br/>LLM 客户端"]
P["parser.py<br/>响应解析与校验"]
PR["prompts.py<br/>系统与用户提示词"]
K["knowledge/loader.py<br/>知识库加载"]
end
subgraph "数据库层"
E["executor.py<br/>SQL 执行与安全校验"]
S["schema.py<br/>Schema 采集与缓存"]
end
CFG["config.py<br/>全局配置"]
Q --> C
Q --> P
Q --> K
C --> PR
Q --> E
Q --> S
Q --> CFG
```

图表来源
- [backend/app/api/query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [backend/app/llm/parser.py:44-98](file://backend/app/llm/parser.py#L44-L98)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/database/schema.py:69-91](file://backend/app/database/schema.py#L69-L91)
- [backend/app/llm/prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)
- [backend/app/config.py:8-47](file://backend/app/config.py#L8-L47)

章节来源
- [backend/app/api/query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [backend/app/llm/parser.py:44-98](file://backend/app/llm/parser.py#L44-L98)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/config.py:8-47](file://backend/app/config.py#L8-L47)

## 核心组件
- LLM 响应解析器：从原始文本中提取 SQL 与解释，过滤注释与错误提示，确保只读与白名单
- LLM 客户端：封装 OpenAI 接口调用，支持重试与异常处理
- 数据库执行器：占位符替换、注入 LIMIT、只读与黑名单校验、超时控制
- 提示词构建：引导 LLM 生成结构化分析与 SQL，并强制使用占位符
- 知识库加载：提供指标定义与示例，增强 LLM 的上下文
- 配置中心：统一管理 LLM 与数据库参数

章节来源
- [backend/app/llm/parser.py:11-98](file://backend/app/llm/parser.py#L11-L98)
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [backend/app/database/executor.py:23-122](file://backend/app/database/executor.py#L23-L122)
- [backend/app/llm/prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)
- [backend/app/config.py:8-47](file://backend/app/config.py#L8-L47)

## 架构总览
下图展示从用户查询到 SQL 执行的关键路径，以及解析器在其中的位置与职责。

```mermaid
sequenceDiagram
participant U as "用户"
participant API as "query.py"
participant LLM as "client.py"
participant PARSE as "parser.py"
participant DB as "executor.py"
U->>API : "提交查询"
API->>LLM : "构建提示词并调用 LLM"
LLM-->>API : "返回原始响应"
API->>PARSE : "parse_llm_response(raw)"
PARSE-->>API : "LLMResponse(sql, explanation, error)"
API->>DB : "execute_sql(sql)"
DB-->>API : "QueryResult(success, rows, columns, error)"
API-->>U : "返回结果与可视化"
```

图表来源
- [backend/app/api/query.py:126-183](file://backend/app/api/query.py#L126-L183)
- [backend/app/llm/client.py:25-62](file://backend/app/llm/client.py#L25-L62)
- [backend/app/llm/parser.py:44-81](file://backend/app/llm/parser.py#L44-L81)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)

## 详细组件分析

### LLM 响应解析器（SQL 提取与校验）
- 功能目标
  - 从 LLM 响应中提取 SQL 代码块（支持带 sql 标记与纯代码块）
  - 分离解释文本（如 think 块、代码块前后文本）
  - 过滤注释（单行与多行）
  - 识别错误提示（ERROR 前缀）
  - 校验 SQL 类型（仅 SELECT/WITH）与黑名单关键字
- 关键实现点
  - 使用正则匹配 Markdown 代码块与标签，优先选择第一个 SQL 代码块
  - 去除 think 块与尾部解释文本
  - 去除 SQL 注释并去除末尾分号
  - 校验以 SELECT 或 WITH 开头，且不包含 DROP/INSERT/UPDATE/DELETE/ALTER/TRUNCATE/EXEC/CREATE/REPLACE 等关键字
- 错误处理
  - 若响应包含 ERROR 前缀，直接返回错误
  - 若提取不到 SQL，返回“无法提取 SQL”的错误
  - 若非 SELECT/WITH，返回“不是 SELECT 查询”的错误
  - 若 SQL 为空或仅剩注释，返回“不是 SELECT 查询”的错误

```mermaid
flowchart TD
Start(["开始"]) --> CheckErr["检查是否存在错误提示"]
CheckErr --> |存在| ReturnErr["返回错误"]
CheckErr --> |不存在| StripThink["移除 think 块"]
StripThink --> TrySQLFence["尝试提取带 sql 标记的代码块"]
TrySQLFence --> |找到| PickFirst["取第一个 SQL 代码块"]
TrySQLFence --> |未找到| TryPlainFence["尝试提取纯代码块"]
TryPlainFence --> |找到| PickFirst
TryPlainFence --> |未找到| TryLabel["尝试匹配 SQL 标签"]
TryLabel --> |匹配| UseLabel["使用标签后的文本作为 SQL"]
TryLabel --> |未匹配| UseRaw["使用原始文本作为 SQL"]
PickFirst --> CleanSQL["清理注释与多余空白"]
UseLabel --> CleanSQL
UseRaw --> CleanSQL
CleanSQL --> HasSQL{"SQL 是否为空?"}
HasSQL --> |是| ErrEmpty["返回空 SQL 错误"]
HasSQL --> |否| CheckType["检查是否以 SELECT 或 WITH 开头"]
CheckType --> |否| ErrNotSelect["返回非 SELECT 错误"]
CheckType --> |是| CheckBlacklist["检查黑名单关键字"]
CheckBlacklist --> |命中| ErrBlacklist["返回黑名单错误"]
CheckBlacklist --> |未命中| Done(["返回 LLMResponse"])
```

图表来源
- [backend/app/llm/parser.py:44-98](file://backend/app/llm/parser.py#L44-L98)

章节来源
- [backend/app/llm/parser.py:11-98](file://backend/app/llm/parser.py#L11-L98)

### LLM 客户端（调用与重试）
- 功能目标
  - 封装 OpenAI Chat Completions 调用
  - 支持温度与模型配置
  - 处理速率限制与 API 错误，必要时抛出业务异常
- 关键实现点
  - 生成系统提示词与用户提示词
  - 发送消息并返回内容
  - 对空内容、速率限制与 API 错误进行分类处理

```mermaid
classDiagram
class LLMClient {
-_model : str
-_temperature : float
-_client : OpenAI
+generate(messages) str
+generate_sql(user_query, schema_text, few_shot_text, definitions_text, time_desc) str
}
class LLMException {
}
```

图表来源
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)

章节来源
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)

### 数据库执行器（占位符、安全与超时）
- 功能目标
  - 替换时间占位符、注入 LIMIT、只读与黑名单校验
  - 超时控制与并发执行
  - 统一错误类型与耗时统计
- 关键实现点
  - 占位符替换：若缺少时间范围但 SQL 包含占位符则报错
  - 注入 LIMIT：无论原 SQL 是否含 LIMIT，均强制替换为系统限制
  - 只读校验：仅允许 SELECT/WITH 开头
  - 黑名单校验：禁止 DDL/DML/EXEC 等关键字
  - 超时：线程池执行，超时返回统一错误

```mermaid
flowchart TD
Enter(["进入 execute_sql"]) --> Replace["替换占位符"]
Replace --> InjectLimit["注入 LIMIT"]
InjectLimit --> ReadOnly{"是否只读?"}
ReadOnly --> |否| PermErr["权限错误：非只读"]
ReadOnly --> |是| Blacklist{"是否包含黑名单关键字?"}
Blacklist --> |是| PermErr
Blacklist --> |否| Run["线程池执行查询"]
Run --> Timeout{"是否超时?"}
Timeout --> |是| ToErr["超时错误"]
Timeout --> |否| Success["成功返回 QueryResult"]
```

图表来源
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)

章节来源
- [backend/app/database/executor.py:23-122](file://backend/app/database/executor.py#L23-L122)

### 提示词与知识库（增强上下文）
- 提示词模板
  - 强制两步思维链：先分析数据粒度，再输出 SQL
  - 严格约束字段名、枚举值与时间占位符使用
  - 输出格式要求：分析块与 SQL 块
- 知识库
  - 指标定义：帮助 LLM 理解业务口径
  - 示例问答：提供 few-shot，提升生成质量

章节来源
- [backend/app/llm/prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)
- [backend/app/knowledge/data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)
- [backend/app/knowledge/few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)

### 配置中心（可调参数）
- LLM 配置：模型、温度、基础地址、API Key
- 数据库配置：主机、端口、账号、数据库名
- SQL 安全与执行：最大行数、只读开关、超时秒数
- 服务端配置：主机与端口、UI 语言

章节来源
- [backend/app/config.py:8-47](file://backend/app/config.py#L8-L47)

## 依赖关系分析
- 解析器依赖正则表达式与数据类，耦合度低，职责清晰
- API 层编排 LLM 客户端、解析器与执行器，形成闭环
- 执行器依赖配置中心与数据库引擎，具备强约束的安全策略
- 知识库与提示词共同提升 LLM 的准确性与一致性

```mermaid
graph LR
API["query.py"] --> CLIENT["client.py"]
API --> PARSER["parser.py"]
API --> EXEC["executor.py"]
API --> SCHEMA["schema.py"]
API --> CFG["config.py"]
CLIENT --> PROMPTS["prompts.py"]
API --> KNOW["knowledge/loader.py"]
KNOW --> DICT["data_dictionary.yaml"]
KNOW --> FEWSHOT["few_shot_library.csv"]
```

图表来源
- [backend/app/api/query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [backend/app/llm/client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [backend/app/llm/parser.py:44-98](file://backend/app/llm/parser.py#L44-L98)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/database/schema.py:69-91](file://backend/app/database/schema.py#L69-L91)
- [backend/app/llm/prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)
- [backend/app/knowledge/data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)
- [backend/app/knowledge/few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [backend/app/config.py:8-47](file://backend/app/config.py#L8-L47)

## 性能考虑
- 正则匹配与字符串处理
  - 解析器使用多个正则进行匹配与替换，建议在高频场景下：
    - 缓存解析结果（若业务允许）
    - 控制响应长度，减少不必要的解释文本
- 执行器并发与超时
  - 使用线程池执行查询，合理设置超时时间，避免阻塞
  - 通过注入 LIMIT 控制返回行数，降低数据库压力
- 提示词与知识库
  - 减少示例与定义的冗余，提高 LLM 生成效率
  - 保持 Schema 缓存有效，避免重复扫描数据库元数据

## 故障排查指南
- 常见错误与定位
  - “无法提取 SQL”：检查 LLM 输出是否包含 SQL 代码块或标签；确认 think 块已被正确移除
  - “不是 SELECT 查询”：确认 SQL 以 SELECT 或 WITH 开头；检查是否被注释或空白截断
  - “包含不允许的关键词”：检查是否包含 DDL/DML/EXEC 等关键字
  - “查询超时”：调整超时配置；减少返回行数；优化 SQL
  - “LLM 返回内容为空”：检查 API Key、基础地址与网络连通性
- 调试技巧
  - 打开日志，观察 LLM 响应长度与前缀内容
  - 在解析器入口打印原始响应，逐步验证正则匹配分支
  - 使用最小化示例复现问题，逐步加入复杂度
- 修复建议
  - 对于多行代码块与注释：确保解析器已移除注释并正确提取首个 SQL 代码块
  - 对于非 SELECT 语句：在提示词中再次强调只读与输出格式
  - 对于占位符缺失：在执行前检查时间范围解析与占位符替换逻辑

章节来源
- [backend/app/llm/parser.py:44-98](file://backend/app/llm/parser.py#L44-L98)
- [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- [backend/app/api/query.py:126-183](file://backend/app/api/query.py#L126-L183)

## 结论
该 SQL 解析器通过严格的响应提取、注释清理与只读/黑名单校验，确保从 LLM 到数据库执行的路径安全可靠。结合提示词工程与知识库增强，能够稳定地生成高质量的 SQL。在生产环境中，建议配合合理的配置与监控，持续优化解析与执行性能。

## 附录

### 实际解析示例（路径指引）
- 带标签的 SQL 输出示例（提示词模板）
  - [backend/app/llm/prompts.py:50-63](file://backend/app/llm/prompts.py#L50-L63)
- 纯代码块示例（few-shot）
  - [backend/app/knowledge/few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- 数据库粒度声明（辅助 LLM 理解）
  - [increase.sql:1-47](file://increase.sql#L1-L47)

### 错误处理与修复策略（路径指引）
- 解析器错误分支
  - [backend/app/llm/parser.py:44-98](file://backend/app/llm/parser.py#L44-L98)
- 执行器安全与超时处理
  - [backend/app/database/executor.py:77-122](file://backend/app/database/executor.py#L77-L122)
- API 层重试与错误回传
  - [backend/app/api/query.py:186-286](file://backend/app/api/query.py#L186-L286)

### 配置选项（路径指引）
- 全局配置项
  - [backend/app/config.py:8-47](file://backend/app/config.py#L8-L47)
- 提示词构建
  - [backend/app/llm/prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- 知识库加载
  - [backend/app/knowledge/loader.py:33-89](file://backend/app/knowledge/loader.py#L33-L89)