# LLM 集成模块

<cite>
**本文引用的文件**
- [client.py](file://backend/app/llm/client.py)
- [parser.py](file://backend/app/llm/parser.py)
- [prompts.py](file://backend/app/llm/prompts.py)
- [time_parser.py](file://backend/app/llm/time_parser.py)
- [query.py](file://backend/app/api/query.py)
- [config.py](file://backend/app/config.py)
- [schema.py](file://backend/app/database/schema.py)
- [loader.py](file://backend/app/knowledge/loader.py)
- [data_dictionary.yaml](file://backend/app/knowledge/data_dictionary.yaml)
- [few_shot_library.csv](file://backend/app/knowledge/few_shot_library.csv)
- [router.py](file://backend/app/visualization/router.py)
- [charts.py](file://backend/app/visualization/charts.py)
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
本文件面向 AskBI 的 LLM 集成模块，系统性阐述 LLM 客户端设计、OpenAI API 集成、错误与重试机制、提示词工程最佳实践（Schema 提示、Few-shot 示例、业务定义提示）、SQL 响应解析器工作原理（SQL 提取、解释文本解析、错误检测）、时间范围解析器（自然语言时间表达式处理）、LLM 配置参数说明、性能优化建议与故障排除指南，并提供实际提示词示例与 LLM 交互代码片段路径，帮助开发者快速理解与扩展该模块。

## 项目结构
AskBI 后端采用分层架构，LLM 集成位于应用层的 llm 子模块，围绕“知识库（Schema、Few-shot、业务定义）—提示词模板—LLM 客户端—响应解析—SQL 执行—可视化推荐”的完整链路组织。关键文件如下：
- LLM 客户端与解析：client.py、parser.py、prompts.py、time_parser.py
- 知识库加载：loader.py、data_dictionary.yaml、few_shot_library.csv
- 查询处理流程：api/query.py
- 数据库 Schema 获取：database/schema.py
- 可视化推荐：visualization/router.py、visualization/charts.py
- 全局配置：config.py

```mermaid
graph TB
subgraph "应用层"
Q["查询处理<br/>api/query.py"]
V["可视化推荐<br/>visualization/router.py"]
end
subgraph "LLM 集成"
C["LLM 客户端<br/>llm/client.py"]
P["提示词模板<br/>llm/prompts.py"]
R["响应解析器<br/>llm/parser.py"]
T["时间解析器<br/>llm/time_parser.py"]
end
subgraph "知识库"
L["知识加载器<br/>knowledge/loader.py"]
D["指标字典<br/>knowledge/data_dictionary.yaml"]
F["示例库<br/>knowledge/few_shot_library.csv"]
end
subgraph "数据库"
S["Schema 获取<br/>database/schema.py"]
end
subgraph "配置"
CFG["设置<br/>config.py"]
end
Q --> T
Q --> L
Q --> C
Q --> S
C --> P
C --> R
L --> D
L --> F
Q --> V
C --> CFG
```

**图示来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [schema.py:69-91](file://backend/app/database/schema.py#L69-L91)
- [config.py:8-47](file://backend/app/config.py#L8-L47)
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)

**章节来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [schema.py:69-91](file://backend/app/database/schema.py#L69-L91)
- [config.py:8-47](file://backend/app/config.py#L8-L47)
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)

## 核心组件
- LLM 客户端：封装 OpenAI API 调用、温度与模型配置、消息构造、错误与重试处理。
- 提示词模板：系统提示（含两步思维链、约束与输出格式）、用户提示（时间范围说明与问题）。
- 响应解析器：从 LLM 输出中提取 SQL、解释文本与错误；校验 SQL 安全性与类型。
- 时间解析器：识别自然语言时间表达式，生成起止日期占位符并替换到 SQL。
- 知识库加载器：从 YAML/CSV 加载指标定义与 Few-shot 示例，支持相似度匹配。
- 查询处理流程：串联时间解析、知识检索、LLM 生成、SQL 解析、执行与可视化推荐。
- 可视化推荐：根据数据类型自动选择折线、柱状、饼图或散点图。

**章节来源**
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)

## 架构总览
下图展示从用户查询到最终结果返回的关键调用序列，包括时间解析、知识检索、LLM 生成、SQL 解析与执行、可视化推荐。

```mermaid
sequenceDiagram
participant U as "用户"
participant API as "查询接口<br/>api/query.py"
participant TP as "时间解析器<br/>llm/time_parser.py"
participant KL as "知识加载器<br/>knowledge/loader.py"
participant CL as "LLM 客户端<br/>llm/client.py"
participant PR as "提示词模板<br/>llm/prompts.py"
participant PA as "响应解析器<br/>llm/parser.py"
participant DB as "数据库执行<br/>database/executor.py"
participant VR as "可视化推荐<br/>visualization/router.py"
U->>API : "提交查询请求"
API->>TP : "解析自然语言时间"
TP-->>API : "返回时间范围"
API->>KL : "检索 Few-shot 与业务定义"
KL-->>API : "返回知识文本"
API->>CL : "generate_sql(用户问题, Schema, Few-shot, 定义, 时间描述)"
CL->>PR : "构建系统/用户提示"
PR-->>CL : "返回消息列表"
CL-->>API : "返回原始 SQL 文本"
API->>PA : "parse_llm_response(原始文本)"
PA-->>API : "返回 SQL/解释/错误"
API->>DB : "执行 SQL带时间范围"
DB-->>API : "返回数据集"
API->>VR : "推荐图表类型与配置"
VR-->>API : "返回图表 JSON"
API-->>U : "返回结果数据+图表"
```

**图示来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:54-89](file://backend/app/knowledge/loader.py#L54-L89)
- [client.py:48-62](file://backend/app/llm/client.py#L48-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)

## 详细组件分析

### LLM 客户端（OpenAI 集成、错误与重试）
- 设计要点
  - 使用配置类注入 OpenAI 客户端，支持自定义 base_url 与 API Key。
  - 通过 generate 方法统一处理调用与日志记录，支持最多两次重试。
  - 错误处理覆盖速率限制与通用 API 错误，必要时抛出 LLMException。
  - generate_sql 将 Schema、Few-shot、业务定义与时间描述拼装为系统/用户消息，交由 OpenAI 生成文本。
- 重试机制
  - 对速率限制与 API 错误进行最多一次重试；若仍失败则抛出异常。
- 日志与可观测性
  - 记录模型名、尝试次数、消息长度与响应前缀，便于调试与审计。

```mermaid
classDiagram
class LLMClient {
-_model : str
-_temperature : float
-_client : OpenAI
+generate(messages) str
+generate_sql(user_query, schema_text, few_shot_text, definitions_text, time_desc) str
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

**图示来源**
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

**章节来源**
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

### 提示词工程（Schema 提示、Few-shot、业务定义）
- 系统提示（System Prompt）
  - 两步思维链：先分析数据粒度与 JOIN 关系，再输出 SQL。
  - 约束严格：字段名与枚举值必须来自 Schema；日期必须使用占位符 {start_date}/{end_date}，禁止自行推算。
  - 输出格式：分析块与 SQL 块分别以特定代码块包裹。
- 用户提示（User Prompt）
  - 若存在时间范围，明确告知已解析且禁止重算，直接使用占位符。
  - 用户问题作为最后输入。
- Few-shot 与业务定义
  - 通过知识加载器从 CSV 与 YAML 中检索相似问题与指标定义，拼接到系统提示中，提升生成准确性与一致性。

```mermaid
flowchart TD
Start(["开始"]) --> BuildSys["构建系统提示<br/>加入 Schema/约束/格式要求"]
BuildSys --> AddFew["可选：拼接 Few-shot 示例"]
AddFew --> AddDefs["可选：拼接业务定义"]
AddDefs --> BuildUser["构建用户提示<br/>时间范围说明 + 用户问题"]
BuildUser --> Messages["组装消息列表"]
Messages --> End(["结束"])
```

**图示来源**
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [loader.py:54-89](file://backend/app/knowledge/loader.py#L54-L89)

**章节来源**
- [prompts.py:1-105](file://backend/app/llm/prompts.py#L1-L105)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)

### SQL 响应解析器（提取、解释与错误检测）
- 解析流程
  - 优先检测 ERROR 前缀，若命中直接返回错误。
  - 去除思考块与注释，按顺序尝试：
    - 三引号 SQL 代码块
    - 普通三引号代码块
    - 以 SQL 标签开头的纯文本
    - 整体文本作为 SQL
  - 去除末尾分号与注释，保留最后一段文本作为解释。
- 安全与合法性校验
  - 空 SQL 或非 SELECT/ WITH 开头的语句视为非法。
  - 黑名单关键字（DROP/INSERT/UPDATE/DELETE/ALTER/TRUNCATE/EXEC/CREATE/REPLACE）禁止。
- 结果对象
  - 返回包含 SQL、解释、错误与原始文本的对象，便于后续处理与回传。

```mermaid
flowchart TD
In(["原始 LLM 文本"]) --> CheckErr{"包含 ERROR 前缀?"}
CheckErr --> |是| RetErr["返回错误"]
CheckErr --> |否| StripThink["去除思考块"]
StripThink --> TryFence{"找到三引号 SQL 代码块?"}
TryFence --> |是| PickFirst["取第一个 SQL 块<br/>解释为最后一个文本块"]
TryFence --> |否| TryPlain{"找到普通三引号代码块?"}
TryPlain --> |是| PickPlain["取第一个代码块<br/>解释为最后一个文本块"]
TryPlain --> |否| TryLabel{"以 SQL 标签开头?"}
TryLabel --> |是| UseLabel["使用标签后的文本为 SQL<br/>无解释"]
TryLabel --> |否| UseAll["将整体文本作为 SQL<br/>无解释"]
PickFirst --> Clean["去注释/去分号/去空白"]
PickPlain --> Clean
UseLabel --> Clean
UseAll --> Clean
Clean --> Validate{"合法 SELECT/ WITH ?"}
Validate --> |否| RetErr
Validate --> |是| RetOK["返回 SQL/解释/原始文本"]
```

**图示来源**
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)

**章节来源**
- [parser.py:1-99](file://backend/app/llm/parser.py#L1-L99)

### 时间范围解析器（自然语言时间表达式）
- 能力范围
  - 支持“最近 N 天/周/月”、“上月/本月/下周/今年/去年/前年”、“去年同期”、“某年某月/某季度”等常见表达。
  - 自动计算起止日期并生成描述字符串。
- 实现要点
  - 使用正则模式匹配与命名捕获，映射到计算函数。
  - 多个时间短语合并时，取最小起始与最大结束，描述串去重拼接。
  - 提供 strip_time_phrases 用于从用户问题中剔除已解析的时间短语，避免 LLM 再次推算。
  - 提供 replace_date_placeholders 将占位符替换为实际日期。

```mermaid
flowchart TD
Q["用户查询"] --> Match["遍历正则模式匹配"]
Match --> Compute["按名称调用计算函数<br/>得到多个时间范围"]
Compute --> Merge{"匹配到多个时间?"}
Merge --> |否| RetOne["返回单一时间范围"]
Merge --> |是| MinMax["取最小起始/最大结束<br/>去重拼接描述"]
MinMax --> RetMerge["返回合并时间范围"]
```

**图示来源**
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)

**章节来源**
- [time_parser.py:1-273](file://backend/app/llm/time_parser.py#L1-L273)

### 查询处理流程（端到端）
- 关键步骤
  - 输入安全检查：拒绝危险 SQL 关键词。
  - 获取数据库 Schema 文本。
  - 解析时间范围并清洗问题文本。
  - 检索 Few-shot 与业务定义。
  - LLM 生成 SQL，解析响应，剥离占位符条件。
  - 执行 SQL，推荐图表，构建响应对象。
- 重试策略
  - 在首次执行失败时，再次生成 SQL 并执行，提升鲁棒性。

```mermaid
sequenceDiagram
participant API as "查询接口"
participant SEC as "输入安全检查"
participant SCH as "Schema 获取"
participant TP as "时间解析"
participant KL as "知识检索"
participant CL as "LLM 生成"
participant PA as "响应解析"
participant EX as "SQL 执行"
participant VR as "图表推荐"
API->>SEC : "检查输入"
SEC-->>API : "通过/拒绝"
API->>SCH : "获取 Schema 文本"
API->>TP : "解析时间范围"
API->>KL : "检索 Few-shot/定义"
API->>CL : "生成 SQL"
CL-->>API : "原始文本"
API->>PA : "解析响应"
PA-->>API : "SQL/解释/错误"
API->>EX : "执行 SQL"
EX-->>API : "数据集"
API->>VR : "推荐图表"
VR-->>API : "图表配置"
```

**图示来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)

**章节来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)

### 可视化推荐（图表类型选择）
- 类型判定
  - 若存在日期列与数值列：折线图（趋势）。
  - 分类列与数值列：类别少于阈值用饼图，否则用柱状图。
  - 至少两个数值列：散点图。
  - 仅有数值列：默认柱状图。
  - 否则返回表格。
- 数据类型处理
  - 自动尝试将字符串转换为日期或数值，提升图表兼容性。

**章节来源**
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)
- [charts.py:1-99](file://backend/app/visualization/charts.py#L1-L99)

## 依赖关系分析
- 组件耦合
  - 查询接口依赖时间解析器、知识加载器、LLM 客户端、响应解析器与数据库执行器。
  - LLM 客户端依赖配置与提示词模板。
  - 知识加载器依赖 YAML/CSV 文件与分词/相似度算法。
  - 可视化推荐依赖 pandas 与 Plotly。
- 外部依赖
  - OpenAI SDK（chat.completions.create）
  - Pydantic Settings（环境变量读取）
  - SQLAlchemy（Schema 获取）
  - Pandas/Plotly（可视化）

```mermaid
graph LR
Q["api/query.py"] --> TP["llm/time_parser.py"]
Q --> KL["knowledge/loader.py"]
Q --> CL["llm/client.py"]
Q --> PA["llm/parser.py"]
Q --> DB["database/executor.py"]
Q --> VR["visualization/router.py"]
CL --> CFG["config.py"]
CL --> PR["llm/prompts.py"]
KL --> D["knowledge/data_dictionary.yaml"]
KL --> F["knowledge/few_shot_library.csv"]
VR --> CH["visualization/charts.py"]
```

**图示来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)
- [charts.py:1-99](file://backend/app/visualization/charts.py#L1-L99)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

**章节来源**
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)
- [client.py:15-62](file://backend/app/llm/client.py#L15-L62)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [time_parser.py:231-273](file://backend/app/llm/time_parser.py#L231-L273)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [router.py:48-92](file://backend/app/visualization/router.py#L48-L92)
- [config.py:8-47](file://backend/app/config.py#L8-L47)

## 性能考量
- LLM 调用
  - 控制温度与模型，减少不必要的随机性；合理设置 base_url 与超时。
  - 重试策略仅在速率限制与 API 错误时启用，避免无效重试。
- 响应解析
  - 正则匹配与字符串处理开销较小，但需确保输入规模可控。
- SQL 安全
  - 严格限制 SQL 类型与黑名单关键字，避免执行风险操作。
- 数据库执行
  - 设置最大行数与超时，防止长时间运行查询阻塞。
- 可视化
  - 自动类型判定与数据类型转换可能带来额外开销，建议在前端做数据裁剪。

[本节为通用指导，无需特定文件来源]

## 故障排除指南
- LLM 调用失败
  - 检查 API Key 与 base_url 是否正确；确认网络连通性。
  - 速率限制：等待冷却后重试；必要时降低并发。
  - 日志定位：查看 LLM 客户端日志与异常栈。
- SQL 为空或非法
  - 检查提示词模板是否包含 Schema、Few-shot 与业务定义。
  - 确认时间范围解析是否正确，占位符是否被替换。
  - 查看解析器返回的错误信息与原始文本。
- 执行失败
  - 检查数据库连接与权限；确认 SQL 不包含黑名单关键字。
  - 查看执行器返回的错误信息与行数。
- 可视化异常
  - 确认数据类型转换与列名是否存在；检查图表类型判定逻辑。

**章节来源**
- [client.py:25-62](file://backend/app/llm/client.py#L25-L62)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [query.py:88-182](file://backend/app/api/query.py#L88-L182)

## 结论
AskBI 的 LLM 集成模块通过严谨的提示词工程、可靠的时间解析与 SQL 安全校验、完善的错误与重试机制，以及自动化的可视化推荐，实现了从自然语言到结构化 SQL 的稳健转换。模块设计清晰、职责分离明确，便于扩展与维护。建议在生产环境中结合监控与日志体系，持续优化提示词与配置参数，以获得更稳定的性能表现。

[本节为总结性内容，无需特定文件来源]

## 附录

### LLM 配置参数说明
- llm_provider：LLM 提供商标识（默认 openai）
- llm_api_key：LLM API 密钥
- llm_api_base：LLM API 基础地址（默认 OpenAI）
- llm_model：模型名称（默认 gpt-4o）
- llm_temperature：采样温度（默认 0.1）
- db_host/db_port/db_user/db_password/db_database：数据库连接参数
- sql_max_rows/sql_read_only/sql_timeout_seconds：SQL 执行安全与性能限制
- backend_host/backend_port：后端服务监听地址与端口
- ui_language：界面语言（默认 zh）

**章节来源**
- [config.py:8-47](file://backend/app/config.py#L8-L47)

### 实际提示词示例与交互代码片段路径
- 系统提示模板与输出格式
  - [系统提示模板:1-64](file://backend/app/llm/prompts.py#L1-L64)
  - [构建系统提示:75-93](file://backend/app/llm/prompts.py#L75-L93)
- 用户提示与时间范围说明
  - [构建用户提示:96-105](file://backend/app/llm/prompts.py#L96-L105)
- LLM 生成 SQL 的调用链
  - [生成消息列表:56-62](file://backend/app/llm/client.py#L56-L62)
  - [调用 OpenAI 接口:29-38](file://backend/app/llm/client.py#L29-L38)
- SQL 响应解析
  - [解析响应:44-81](file://backend/app/llm/parser.py#L44-L81)
  - [语法校验:91-99](file://backend/app/llm/parser.py#L91-L99)
- 时间范围解析
  - [解析时间范围:231-254](file://backend/app/llm/time_parser.py#L231-L254)
  - [剔除时间短语:257-264](file://backend/app/llm/time_parser.py#L257-L264)
  - [替换占位符:267-273](file://backend/app/llm/time_parser.py#L267-L273)
- 端到端查询处理
  - [主流程:88-182](file://backend/app/api/query.py#L88-L182)
  - [重试流程:185-283](file://backend/app/api/query.py#L185-L283)
- Schema 获取
  - [获取 Schema 文本:69-91](file://backend/app/database/schema.py#L69-L91)
- 知识库加载
  - [指标定义检索:54-66](file://backend/app/knowledge/loader.py#L54-L66)
  - [Few-shot 检索:68-89](file://backend/app/knowledge/loader.py#L68-L89)