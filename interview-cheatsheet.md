# AskBI 面试速查手册

## 一句话项目介绍

> 基于 LLM 的自然语言数据查询系统：用户输入中文问题 → LLM 生成 SQL → 执行 MySQL → 自动可视化图表。

---

## 一、核心架构

```
用户输入 → 输入校验 → Schema 缓存 → 时间解析器
  → 语义层（数据字典 + Few-Shot 向量检索 + 实体解析）
    → LLM（6 步强制思维链）→ SQL → sqlglot AST 安全校验
      → 执行 → 图表推荐 → 返回
```

**面试话术**：不是简单的"调 API 出结果"，每一层都有自己的职责。尤其语义层和校验层是独立于 LLM 的——即使换模型，这两层代码一行都不用改。

---

## 二、关键技术选型（面试必问）

### 1. 为什么不用 LangChain？

| 追问方向 | 回答要点 |
|---------|---------|
| 调研过吗？ | 仔细看过 SQLDatabaseChain 源码，它的通用 Prompt 和我们四个不可妥协约束冲突 |
| 冲突在哪？ | 它会生成 `DATE_SUB` / `INTERVAL`（踩了我们"禁止 LLM 算日期"的禁令），字段名约束需要完全重写它的 Prompt |
| 那你得到了什么？ | 无额外依赖（少 50MB）、完全可控的 Prompt 结构、轻量调试 |

核心论点：**我们要的不是"接 LLM 快"，而是"管好 LLM"。LangChain 帮不了后者。**

### 2. 为什么用 sqlglot 做 SQL 校验，不用正则？

| 追问方向 | 回答要点 |
|---------|---------|
| 正则的痛点 | 可以写 `/*! DROP */ SELECT ...` 绕过；多语句 `SELECT 1; DROP TABLE users` 正则很难拦截第二条 |
| sqlglot 怎么做 | 解析为 AST 树，递归遍历每个节点。只允许 `Select` 类型，遇到 `Insert`/`Drop`/`Update` 等直接拒绝 |
| 额外收益 | AST 可以分析查询涉及的表、字段、聚合函数，未来可以做血缘分析 |

### 3. 日期为什么不让 LLM 算？

> LLM 算日期经常出错（闰年、时区、"上周"的语义歧义）。让它在 WHERE 里用 `{start_date}/{end_date}` 占位符，Python `time_parser.py` 精确解析后注入。这样跟 LLM 没关系——你想换哪个模型都行，日期永远是准的。

### 4. 语义层（RAG）具体怎么做的？

三层结构，由简到繁：

| 层 | 技术 | 用途 |
|----|------|------|
| 数据字典 | YAML 定义业务指标 | "活跃用户=近30天有登录记录的用户" |
| Few-Shot 库 | CSV 存问题+SQL 对 | 相似问题的 SQL 写法参考 |
| 向量检索 | Qdrant + SentenceTransformer | 语义相似度召回，Jaccard 回退 |

面试话术：**"调 Prompt 收益递减后，这是提升准确率的核心分水岭。"**

### 5. 多轮对话怎么实现的？

| 组件 | 实现 |
|------|------|
| 会话存储 | 内存 dict + threading.Lock + 30 分钟 TTL |
| 上下文注入 | 历史结构化为 `[用户]: 问题 / [助手]: SQL / 结果摘要 / 图表类型` 注入 Prompt |
| 意图分类 | LLM 自己判断 4 种追问意图（修改条件/改图表/追含义/全新问题） |
| 结果摘要 | 自动提取前 3-5 行关键值，≤200 字符，不塞全量数据 |

---

## 三、项目核心难点（STAR 法则准备）

### 难点 1：LLM 生成 SQL 总是不准

- **Situation**：复杂 JOIN 和业务指标（如"退货率"需要从两张表计算），LLM 经常写错
- **Task**：提升准确率，尤其是复杂查询
- **Action**：建了数据字典 + Few-Shot 示例库 + Entity Resolution 三层语义层。不是调 Prompt，而是让 LLM "抄正确答案"
- **Result**：常见 `JOIN` 和指标计算基本不出错

### 难点 2：SQL 注入和安全

- **Situation**：LLM 可能生成恶意或错误 SQL（DROP、全表扫描、多语句）
- **Task**：保证查询安全
- **Action**：sqlglot AST 递归校验（非正则）+ 强制 LIMIT + 关键词黑名单 + 查询超时
- **Result**：从 Prompt 到执行，做三层拦截

### 难点 3：LLM 自己算日期

- **Situation**：LLM 用 `DATE_SUB` / `INTERVAL` 算日期经常出错（闰年、时区）
- **Task**：让日期计算绝对可靠
- **Action**：Python 规则引擎 `time_parser.py` 解析时间语义，`{start_date}/{end_date}` 占位符注入，Prompt 里写 4 条"绝对禁止"
- **Result**：日期计算 100% 精确，且跟 LLM 型号无关

---

## 四、技术栈速查（按重要程度排序）

| 技术 | 项目里怎么用的 | 面试官可能问 |
|------|--------------|------------|
| OpenAI SDK | LLM 调用封装，支持通过 `base_url` 换兼容接口的模型 | 为什么不用 LangChain？ |
| SQLAlchemy | Schema 反射提取（表/列/注释/主外键） | 连接池配置？`inspect()`？ |
| Qdrant | 向量存储和相似度检索 | 为什么选 Qdrant 不是 Milvus？ |
| SentenceTransformer | 文本向量化（bge-base-zh） | 模型选型考虑？ |
| sqlglot | AST 解析做 SQL 安全校验 | 和正则比优缺点？ |
| Plotly | 后端生成图表 JSON，前端 react-plotly.js 渲染 | 为什么不前端生成？ |
| FastAPI | 路由 + StreamingResponse + Pydantic 校验 | 异步优势？StreamingResponse 原理？ |
| zustand | 前端状态管理 | 为什么不是 Redux？ |
| Ant Design | 前端 UI 框架 | ProLayout / ProTable 用过吗？ |

---

## 五、常见面试追问与回答

### Q: 你的项目跟 LangChain SQL Agent 比有什么优势？

**A:** LangChain SQL Agent 强在"快"——几行代码就能跑。我们的强在"准"和"安全"——138 行 System Prompt 做了 6 步强制思维链，语义层（数据字典 + Few-Shot + 向量检索）围绕准确率设计，sqlglot AST 校验不给恶意 SQL 任何机会。场景不一样：LangChain 适合原型，我们适合生产。

### Q: 准确率怎么评估的？

**A:** 项目没有做严格的 benchmark（说明客观事实），但在开发过程中我们对高频查询（销售额排行、日活、退款率等）做了手工验证，加入 Few-Shot 库后效果明显提升。后续可以引入 Spider 或 BIRD 数据集做标准化评估。

### Q: 支持哪些数据库？

**A:** 当前只支持 MySQL（PyMySQL 驱动），但 SQLAlchemy 抽象层理论上可以扩展 PostgreSQL、SQLite 等。实际支持要看业务需求。

### Q: 大表查询性能怎么样？

**A:** 做了三层保护：LIMIT 自动注入（默认 1000 行）、30 秒查询超时、数据量 > 500 行时建议聚合。性能瓶颈在数据库本身，应用层主要做好防护不拖垮数据库。

### Q: 多轮对话中 Token 开销怎么控制的？

**A:** 结果摘要控制在 ≤200 字符（只取前 3-5 行关键值），历史只保留最近的 N 轮对话（后续可以加窗口截断）。不会把全量数据塞给 LLM。

### Q: 线上部署了吗？

**A:** （如实回答即可）

---

## 六、简历关键词

LLM / Prompt Engineering / RAG / Text-to-SQL / 向量检索 / FastAPI / React / SQLAlchemy / Qdrant / SQL 安全

---

## 七、自我评价（30 秒版本）

> 这是一个从 0 到 1 独立设计的全栈 AI 应用项目。
> 核心不在于"接入了 LLM"，而在于**为了让 LLM 在真实业务中可靠工作，做了大量工程化设计**：语义层对抗幻觉、AST 校验保证安全、日期解析消除不确定性、多轮对话支撑交互。
> 我认为 AI 应用开发的关键不是模型本身，而是围绕模型搭一套靠谱的工程框架。
