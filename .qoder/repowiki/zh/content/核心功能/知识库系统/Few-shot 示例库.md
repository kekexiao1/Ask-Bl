# Few-shot 示例库

<cite>
**本文引用的文件**
- [few_shot_library.csv](file://backend/app/knowledge/few_shot_library.csv)
- [loader.py](file://backend/app/knowledge/loader.py)
- [prompts.py](file://backend/app/llm/prompts.py)
- [parser.py](file://backend/app/llm/parser.py)
- [client.py](file://backend/app/llm/client.py)
- [query.py](file://backend/app/api/query.py)
- [router.py](file://backend/app/api/router.py)
- [data_dictionary.yaml](file://backend/app/knowledge/data_dictionary.yaml)
- [config.py](file://backend/app/config.py)
- [main.py](file://backend/app/main.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能与可扩展性](#性能与可扩展性)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件面向 AskBI 的 Few-shot 示例库，系统化阐述 CSV 格式示例 SQL 库的结构、示例匹配算法、加载与缓存策略、编写最佳实践以及维护与扩展方法。读者无需深入技术背景即可理解如何构建高质量的示例 SQL 库，并确保其与 LLM 工作流顺畅集成。

## 项目结构
Few-shot 示例库位于后端知识模块下，主要文件如下：
- 示例库 CSV：backend/app/knowledge/few_shot_library.csv
- 知识加载器：backend/app/knowledge/loader.py
- 提示模板与拼装：backend/app/llm/prompts.py
- LLM 响应解析：backend/app/llm/parser.py
- LLM 客户端：backend/app/llm/client.py
- API 查询流程：backend/app/api/query.py
- API 路由：backend/app/api/router.py
- 指标词典（辅助匹配）：backend/app/knowledge/data_dictionary.yaml
- 全局配置：backend/app/config.py
- 应用入口：backend/app/main.py

```mermaid
graph TB
subgraph "知识库"
CSV["few_shot_library.csv"]
Dict["data_dictionary.yaml"]
Loader["KnowledgeLoader(loader.py)"]
end
subgraph "提示与LLM"
Prompts["prompts.py"]
Parser["parser.py"]
Client["client.py"]
end
subgraph "API层"
Router["router.py"]
Query["query.py"]
end
CSV --> Loader
Dict --> Loader
Loader --> Query
Query --> Prompts
Prompts --> Client
Client --> Parser
Parser --> Query
Router --> Query
```

图表来源
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [router.py:23-35](file://backend/app/api/router.py#L23-L35)

章节来源
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [router.py:23-35](file://backend/app/api/router.py#L23-L35)

## 核心组件
- CSV 示例 SQL 库：以 CSV 文件形式存放“问题描述”“SQL 语句”“标签”三列，用于提供 Few-shot 示例。
- 知识加载器：负责加载 CSV 与指标词典，提供“示例匹配”和“指标定义检索”能力。
- 提示模板：将示例与指标定义拼接到系统提示中，指导 LLM 生成符合约束的 SQL。
- LLM 客户端与解析器：调用模型生成文本，解析出 SQL 与解释，进行安全与格式校验。
- API 查询流程：串联时间解析、示例检索、LLM 生成、SQL 执行与可视化推荐。

章节来源
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)

## 架构总览
Few-shot 示例库在整体工作流中的位置如下：
- 用户请求经 API 路由进入查询处理流程。
- 查询处理流程先获取数据库 Schema，再解析时间范围，随后通过知识加载器检索示例与指标定义。
- 将示例与定义拼入系统提示，交由 LLM 生成 SQL，解析器提取 SQL 并做安全校验。
- 执行 SQL，推荐图表类型，返回结果。

```mermaid
sequenceDiagram
participant U as "用户"
participant R as "API路由(router.py)"
participant Q as "查询处理(query.py)"
participant K as "知识加载器(loader.py)"
participant P as "提示(prompts.py)"
participant C as "LLM客户端(client.py)"
participant S as "解析(parser.py)"
U->>R : POST /api/query
R->>Q : 转发请求
Q->>Q : 获取Schema/解析时间范围
Q->>K : find_few_shots()/find_definitions()
K-->>Q : 返回示例与定义
Q->>P : 构建系统提示
P->>C : 发送消息
C-->>Q : 返回生成文本
Q->>S : 解析响应
S-->>Q : 返回SQL/解释
Q-->>U : 返回结果
```

图表来源
- [router.py:23-35](file://backend/app/api/router.py#L23-L35)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [loader.py:68-90](file://backend/app/knowledge/loader.py#L68-L90)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)

## 详细组件分析

### CSV 示例 SQL 库结构与质量标准
- 结构字段
  - question：自然语言问题描述，建议简洁明确，覆盖常见业务维度（如时间、指标、排序、限制等）。
  - sql：合法的 SELECT/ WITH 查询，使用占位符 {start_date}/{end_date}，避免硬编码日期。
  - tags：逗号分隔的关键词标签，便于快速检索与分类。
- 质量标准
  - 语义清晰：问题与 SQL 匹配度高，避免歧义。
  - SQL 合规：仅使用 Schema 中存在的表与字段；避免 DDL/DML；遵循粒度与去重规则。
  - 时间范围：统一使用占位符，不包含复杂日期函数。
  - 可读性：SQL 结构清晰，注释可选，便于人类与 LLM 理解。
- 示例来源
  - 示例来源于 CSV 文件，每行对应一个示例，第一行为列头。

章节来源
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)

### 示例匹配算法：分词、相似度与阈值
- 分词策略
  - 文本预处理：转小写，分别抽取英文单词、数字序列与中文字符。
  - 中文分词：对连续中文字符生成字符级与双字符级 n-gram，提升跨词匹配能力。
- 相似度计算
  - 使用 Jaccard 相似度：交集大小除以并集大小，衡量查询与示例问题的词汇重叠程度。
- 阈值过滤
  - 设定最小相似度阈值，仅保留高于阈值的候选示例，避免噪声干扰。
- Top-K 选择
  - 对候选按相似度降序排序，取前 K 个作为最终参考示例。

```mermaid
flowchart TD
Start(["开始"]) --> Clean["清洗与标准化"]
Clean --> TokenA["对查询分词"]
Clean --> TokenB["对示例问题分词"]
TokenA --> Jaccard["计算Jaccard相似度"]
TokenB --> Jaccard
Jaccard --> Threshold{"是否≥阈值?"}
Threshold --> |否| Drop["丢弃该示例"]
Threshold --> |是| Keep["保留候选"]
Keep --> Sort["按相似度降序排序"]
Sort --> TopK["取Top-K"]
TopK --> End(["结束"])
Drop --> Sort
```

图表来源
- [loader.py:13-31](file://backend/app/knowledge/loader.py#L13-L31)
- [loader.py:68-90](file://backend/app/knowledge/loader.py#L68-L90)

章节来源
- [loader.py:13-31](file://backend/app/knowledge/loader.py#L13-L31)
- [loader.py:68-90](file://backend/app/knowledge/loader.py#L68-L90)

### 加载与缓存策略：文件读取、CSV 解析与内存存储
- 文件定位
  - 默认路径：知识目录下的 data_dictionary.yaml 与 few_shot_library.csv。
- 读取与解析
  - YAML：读取指标词典，提取指标名称、关键字、定义等。
  - CSV：使用 DictReader 读取示例库，转换为字典列表。
- 内存存储
  - 以列表形式保存在实例属性中，避免重复 IO。
- 重新加载
  - 提供 reload 方法，支持运行时更新词典与示例库。

```mermaid
classDiagram
class KnowledgeLoader {
- Path _dict_path
- Path _few_shot_path
- list _dictionary
- list _few_shots
+ reload() void
+ find_definitions(query) str
+ find_few_shots(query, top_k) str
}
```

图表来源
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)

章节来源
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)

### 提示拼装与 LLM 交互
- 提示拼装
  - 系统提示包含 Schema、两步思维链、约束与输出格式；可选拼接 Few-shot 与指标定义。
- LLM 生成
  - 通过 LLM 客户端发送消息，接收生成文本。
- 响应解析
  - 解析器提取 SQL 代码块或纯文本 SQL，剥离思维块与注释，进行安全与格式校验。

```mermaid
sequenceDiagram
participant Q as "查询处理(query.py)"
participant P as "提示(prompts.py)"
participant C as "LLM客户端(client.py)"
participant S as "解析(parser.py)"
Q->>P : 构建系统提示(含few-shot/定义)
P->>C : 发送messages
C-->>Q : 返回生成文本
Q->>S : 解析响应
S-->>Q : 返回SQL/解释
```

图表来源
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [query.py:126-146](file://backend/app/api/query.py#L126-L146)

章节来源
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [parser.py:44-99](file://backend/app/llm/parser.py#L44-L99)
- [query.py:126-146](file://backend/app/api/query.py#L126-L146)

### 指标词典与辅助匹配
- 指标词典提供指标名称、关键字、定义、计算口径与条件，用于增强“指标定义检索”能力。
- 在查询处理流程中，会将匹配到的指标定义拼入系统提示，帮助 LLM 更准确地理解业务口径。

章节来源
- [data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)
- [loader.py:54-66](file://backend/app/knowledge/loader.py#L54-L66)

### API 查询流程中的示例库使用
- 查询入口：/api/query 接收用户问题，触发完整工作流。
- 关键步骤：获取 Schema、解析时间范围、检索示例与定义、生成 SQL、解析与校验、执行 SQL、推荐图表。
- 重试机制：若首次执行失败，可再次调用 LLM 生成并执行，提高成功率。

章节来源
- [router.py:23-35](file://backend/app/api/router.py#L23-L35)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [query.py:186-287](file://backend/app/api/query.py#L186-L287)

## 依赖关系分析
- 组件耦合
  - KnowledgeLoader 与 CSV/词典文件耦合，但对外暴露稳定接口。
  - 查询处理流程依赖 KnowledgeLoader、Prompts、Client、Parser。
- 外部依赖
  - LLM 客户端依赖 OpenAI SDK；SQL 执行依赖数据库引擎；前端通过 API 路由访问服务。
- 可能的循环依赖
  - 当前模块间为单向依赖，无明显循环。

```mermaid
graph LR
CSV["few_shot_library.csv"] --> Loader["loader.py"]
Dict["data_dictionary.yaml"] --> Loader
Loader --> Query["query.py"]
Query --> Prompts["prompts.py"]
Prompts --> Client["client.py"]
Client --> Parser["parser.py"]
Router["router.py"] --> Query
```

图表来源
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)
- [router.py:23-35](file://backend/app/api/router.py#L23-L35)

章节来源
- [router.py:23-35](file://backend/app/api/router.py#L23-L35)
- [query.py:88-183](file://backend/app/api/query.py#L88-L183)
- [loader.py:33-90](file://backend/app/knowledge/loader.py#L33-L90)
- [prompts.py:75-105](file://backend/app/llm/prompts.py#L75-L105)
- [client.py:48-63](file://backend/app/llm/client.py#L48-L63)

## 性能与可扩展性
- 性能特征
  - 示例匹配为 O(N) 遍历与集合运算，N 为示例数量；分词与 Jaccard 计算开销较小。
  - 建议控制示例规模与阈值，避免过高的 Top-K 导致提示过长。
- 可扩展方向
  - 向量化检索：将示例问题嵌入化，使用向量相似度替代 Jaccard，提升召回质量。
  - 缓存与增量更新：增加内存缓存与热更新机制，减少磁盘 IO。
  - 多模态示例：引入图表样式、字段注释等上下文，丰富 Few-shot 上下文。
  - 自动标注与质量评估：建立自动化评分与回放机制，持续优化示例质量。

[本节为通用性能讨论，无需特定文件来源]

## 故障排查指南
- 示例未命中
  - 检查示例库是否正确加载（reload）与阈值设置是否合理。
  - 确认问题描述与 SQL 是否匹配，标签是否有助于检索。
- LLM 未返回 SQL
  - 检查提示拼装是否包含 Few-shot 与定义；确认模型输出格式是否被解析器识别。
- SQL 不合规
  - 检查解析器的安全校验逻辑（仅 SELECT/ WITH、黑名单关键字）。
- 执行失败
  - 检查时间占位符是否正确替换；确认数据库连接与权限。

章节来源
- [loader.py:45-53](file://backend/app/knowledge/loader.py#L45-L53)
- [parser.py:91-99](file://backend/app/llm/parser.py#L91-L99)
- [query.py:147-156](file://backend/app/api/query.py#L147-L156)

## 结论
Few-shot 示例库通过结构化的 CSV 存储与基于 Jaccard 的简单而有效的匹配算法，为 LLM 提供了高质量的上下文引导。结合指标词典与严格的提示约束，能够稳定生成合规且可执行的 SQL。建议在实践中持续优化示例质量、完善匹配阈值与 Top-K 设置，并探索向量化检索与增量更新以提升长期可用性。

[本节为总结性内容，无需特定文件来源]

## 附录

### 示例 SQL 编写最佳实践
- 问题表述
  - 明确业务目标与时间范围，避免模糊表达。
  - 使用常见业务术语，与指标词典关键字保持一致。
- SQL 代码质量
  - 仅使用 SELECT/ WITH；避免 DDL/DML。
  - 使用占位符 {start_date}/{end_date}，不包含日期函数。
  - 注意粒度与去重：明细级字段可 SUM，主表级字段需 COUNT(DISTINCT)。
  - 合理使用 JOIN 与聚合，保证结果可解释。
- 匹配效果优化
  - 为示例添加相关标签，提升检索召回。
  - 保持示例多样性，覆盖不同维度与场景。

章节来源
- [few_shot_library.csv:1-13](file://backend/app/knowledge/few_shot_library.csv#L1-L13)
- [prompts.py:37-44](file://backend/app/llm/prompts.py#L37-L44)
- [data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)

### 维护指南与扩展方法
- 维护
  - 定期审阅示例与指标词典，剔除过时或低质量条目。
  - 建立示例评分与回放机制，跟踪匹配命中率与执行成功率。
- 扩展
  - 新增示例时，同步更新标签与指标词典关键字。
  - 如需更高召回，考虑引入向量检索与更丰富的上下文（如字段注释、图表样式）。

章节来源
- [loader.py:45-53](file://backend/app/knowledge/loader.py#L45-L53)
- [data_dictionary.yaml:1-60](file://backend/app/knowledge/data_dictionary.yaml#L1-L60)