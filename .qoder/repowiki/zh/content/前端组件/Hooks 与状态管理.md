# Hooks 与状态管理

<cite>
**本文引用的文件**
- [useHistory.ts](file://frontend/src/hooks/useHistory.ts)
- [useQuery.ts](file://frontend/src/hooks/useQuery.ts)
- [useSettings.ts](file://frontend/src/hooks/useSettings.ts)
- [index.ts](file://frontend/src/types/index.ts)
- [query.ts](file://frontend/src/api/query.ts)
- [client.ts](file://frontend/src/api/client.ts)
- [QueryPage.tsx](file://frontend/src/pages/QueryPage.tsx)
- [ChatView.tsx](file://frontend/src/components/ChatView.tsx)
- [SettingsPanel.tsx](file://frontend/src/components/SettingsPanel.tsx)
- [MainLayout.tsx](file://frontend/src/layouts/MainLayout.tsx)
- [App.tsx](file://frontend/src/App.tsx)
- [main.tsx](file://frontend/src/main.tsx)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考量](#性能考量)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件聚焦于前端 Hooks 与状态管理模块，围绕以下三个核心 Hook 展开：
- 历史记录钩子 useHistory：负责会话消息的增删改查、加载状态与会话 ID 管理，支撑“查询历史”与“聊天式交互”的 UI 表现。
- 查询钩子 useQuery：封装查询提交流程，统一处理用户输入校验、消息添加、调用后端接口、错误处理与状态更新。
- 设置钩子 useSettings：提供全局应用设置的状态管理与持久化能力，支持数据库连接、LLM 模型、查询限制等配置项。

文档将从架构设计、数据流、错误处理、性能优化与最佳实践等维度进行深入解析，并给出使用示例、参数说明与返回值说明，帮助开发者快速理解与扩展状态管理模式。

## 项目结构
前端采用 React + Zustand 的轻量状态管理方案，结合类型定义与 API 客户端，形成清晰的分层：
- 类型定义层：集中声明查询结果、消息体、应用设置等接口类型。
- API 层：封装 axios 客户端与具体接口函数，统一错误拦截与响应格式。
- Hooks 层：以 Zustand Store 提供状态与动作，暴露简洁的 Hook 接口。
- 组件层：页面与组件通过 Hook 订阅状态，驱动 UI 更新与交互。

```mermaid
graph TB
subgraph "类型定义"
T1["types/index.ts"]
end
subgraph "API 层"
A1["api/client.ts"]
A2["api/query.ts"]
end
subgraph "Hooks 层"
H1["hooks/useHistory.ts"]
H2["hooks/useQuery.ts"]
H3["hooks/useSettings.ts"]
end
subgraph "组件层"
C1["pages/QueryPage.tsx"]
C2["components/ChatView.tsx"]
C3["components/SettingsPanel.tsx"]
C4["layouts/MainLayout.tsx"]
end
T1 --> A1
T1 --> A2
A1 --> A2
H1 --> C2
H2 --> C2
H3 --> C3
H1 --> C4
H1 --> C1
C1 --> A2
C2 --> H2
C3 --> H3
C4 --> H1
```

图示来源
- [index.ts:1-50](file://frontend/src/types/index.ts#L1-L50)
- [client.ts:1-38](file://frontend/src/api/client.ts#L1-L38)
- [query.ts:1-35](file://frontend/src/api/query.ts#L1-L35)
- [useHistory.ts:1-42](file://frontend/src/hooks/useHistory.ts#L1-L42)
- [useQuery.ts:1-51](file://frontend/src/hooks/useQuery.ts#L1-L51)
- [useSettings.ts:1-26](file://frontend/src/hooks/useSettings.ts#L1-L26)
- [QueryPage.tsx:1-204](file://frontend/src/pages/QueryPage.tsx#L1-L204)
- [ChatView.tsx:1-148](file://frontend/src/components/ChatView.tsx#L1-L148)
- [SettingsPanel.tsx:1-128](file://frontend/src/components/SettingsPanel.tsx#L1-L128)
- [MainLayout.tsx:1-140](file://frontend/src/layouts/MainLayout.tsx#L1-L140)

章节来源
- [App.tsx:1-30](file://frontend/src/App.tsx#L1-L30)
- [main.tsx:1-11](file://frontend/src/main.tsx#L1-L11)

## 核心组件
本节对三个 Hook 的职责、状态结构、动作与对外接口进行概览性说明。

- useHistory（useChatStore）
  - 职责：维护会话内的消息列表、当前会话 ID、加载状态；提供消息增删改与清空历史的能力。
  - 关键状态：messages、currentSessionId、isLoading。
  - 关键动作：addMessage、updateMessage、clearHistory、setLoading。
  - 会话标识：每次清空历史或初始化时生成新的随机 ID，确保历史隔离。

- useQuery
  - 职责：封装一次完整查询流程，包括输入校验、消息添加、调用后端、错误处理与状态恢复。
  - 依赖：useChatStore（读写消息与加载状态）、sendQuery（API 调用）。
  - 返回：submitQuery 函数，接收用户文本，异步返回查询结果并更新消息状态。

- useSettings（useSettingsStore）
  - 职责：提供全局应用设置的读写能力，包含数据库连接信息、LLM 模型、查询限制等。
  - 关键状态：sqlConfirmEnabled、maxRows、llmModel、dbHost、dbPort、dbUser、dbDatabase。
  - 关键动作：set（部分更新）。

章节来源
- [useHistory.ts:1-42](file://frontend/src/hooks/useHistory.ts#L1-L42)
- [useQuery.ts:1-51](file://frontend/src/hooks/useQuery.ts#L1-L51)
- [useSettings.ts:1-26](file://frontend/src/hooks/useSettings.ts#L1-L26)
- [index.ts:30-50](file://frontend/src/types/index.ts#L30-L50)

## 架构总览
下图展示了从用户输入到后端响应的完整数据流，以及各层之间的依赖关系。

```mermaid
sequenceDiagram
participant U as "用户"
participant CV as "ChatView 组件"
participant UQ as "useQuery.submitQuery"
participant CH as "useChatStore"
participant API as "sendQuery"
participant CL as "apiClient"
participant BE as "后端服务"
U->>CV : 输入问题并点击发送
CV->>UQ : 调用 submitQuery(text)
UQ->>CH : addMessage(用户消息)
UQ->>CH : addMessage(助手占位消息)
UQ->>CH : setLoading(true)
UQ->>API : 发送查询请求(session_id)
API->>CL : axios.post(...)
CL->>BE : POST /api/query
BE-->>CL : 返回 QueryResult
CL-->>API : 返回 QueryResult
API-->>UQ : 返回 QueryResult
UQ->>CH : updateMessage(助手消息, 结果/错误)
UQ->>CH : setLoading(false)
CH-->>CV : 订阅的消息变更触发 UI 更新
```

图示来源
- [ChatView.tsx:46-70](file://frontend/src/components/ChatView.tsx#L46-L70)
- [useQuery.ts:5-47](file://frontend/src/hooks/useQuery.ts#L5-L47)
- [useHistory.ts:19-41](file://frontend/src/hooks/useHistory.ts#L19-L41)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)
- [client.ts:3-38](file://frontend/src/api/client.ts#L3-L38)

## 详细组件分析

### 历史记录钩子 useHistory（useChatStore）
- 设计要点
  - 使用 Zustand 创建带状态与动作的 Store，避免样板代码。
  - 会话隔离：通过随机 ID 生成 currentSessionId，清空历史时重置，保证不同会话互不影响。
  - 消息状态：每条消息包含 id、role、content、result、timestamp、status，便于 UI 展示与回放。
  - 加载状态：isLoading 控制 UI 中的“查询中”提示，避免并发重复提交。

- 数据结构与复杂度
  - messages 列表：增删改查均为 O(n)，其中 n 为消息数量。在高频对话场景下可考虑分页或虚拟滚动优化。
  - updateMessage：线性扫描匹配 id，时间复杂度 O(n)。
  - clearHistory：O(1) 重置状态并生成新会话 ID。

- 错误处理与边界
  - addMessage：自动填充 id 与 timestamp，保证消息完整性。
  - updateMessage：仅对匹配 id 的消息进行合并更新，避免误改。
  - clearHistory：同时重置 messages 与 currentSessionId，确保一致性。

- 使用示例（路径）
  - 在 ChatView 中订阅 messages 与 isLoading，渲染消息卡片与加载态。
  - 在 MainLayout 中读取最近 20 条用户消息用于侧边栏历史列表。
  - 在 QueryPage 中直接调用 store.addMessage 与 store.setLoading 进行简化流程。

- 参数与返回
  - addMessage(msg)：入参为省略 id 与 timestamp 的消息片段，返回完整消息对象。
  - updateMessage(id, partial)：按 id 更新消息的部分字段。
  - clearHistory()：无返回。
  - setLoading(v)：无返回。

- 最佳实践
  - 将消息状态与 UI 解耦：通过 store 订阅渲染，避免在组件内直接拼接字符串。
  - 合理使用 currentSessionId：跨页面共享同一会话，确保历史连续性。
  - 避免在 updateMessage 中频繁触发重渲染：尽量合并多次更新为单次 set。

章节来源
- [useHistory.ts:1-42](file://frontend/src/hooks/useHistory.ts#L1-L42)
- [ChatView.tsx:46-70](file://frontend/src/components/ChatView.tsx#L46-L70)
- [MainLayout.tsx:15-27](file://frontend/src/layouts/MainLayout.tsx#L15-L27)
- [QueryPage.tsx:17-45](file://frontend/src/pages/QueryPage.tsx#L17-L45)

### 查询钩子 useQuery
- 设计架构
  - 输入校验：空字符串或 isLoading 时直接返回，防止重复提交。
  - 消息编排：先添加用户消息，再添加占位的助手消息，随后设置加载态。
  - API 调用：通过 sendQuery 发送 queryText 与 currentSessionId。
  - 结果处理：根据 success 字段更新助手消息状态与结果；异常时构造统一错误对象。
  - 状态恢复：finally 分支统一关闭加载态，保证 UI 不卡死。

- 错误处理策略
  - 后端错误：拦截 axios 响应错误，构造包含 success=false 与 error 字段的对象。
  - 网络超时：基于 axios timeout 与错误码，返回“请求超时”提示。
  - 其他异常：兜底“网络错误”提示，确保用户体验一致。

- 缓存与回放
  - 当前实现未引入独立缓存层，但消息状态可作为“轻量缓存”：UI 可直接复用 store 中的历史消息，无需二次请求。
  - 若需更严格的缓存策略，可在 store 中增加“查询结果缓存”字段，并在 submitQuery 中命中缓存。

- 使用示例（路径）
  - ChatView：通过 useQuery 获取 submitQuery，绑定到输入框与按钮事件。
  - QueryPage：直接调用 sendQuery 并自行管理状态（与 useQuery 的差异点）。

- 参数与返回
  - submitQuery(queryText: string)：异步函数，无显式返回值，通过消息状态反映结果。
  - 内部依赖：useChatStore（读写）、sendQuery（API）。

- 性能优化建议
  - 防抖/去抖：对高频输入进行防抖，减少不必要的请求。
  - 并发控制：isLoading 作为并发开关，避免重复提交。
  - UI 懒加载：对大结果集采用分页或虚拟滚动，降低渲染压力。

章节来源
- [useQuery.ts:1-51](file://frontend/src/hooks/useQuery.ts#L1-L51)
- [client.ts:9-35](file://frontend/src/api/client.ts#L9-L35)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)
- [ChatView.tsx:46-70](file://frontend/src/components/ChatView.tsx#L46-L70)

### 设置钩子 useSettings（useSettingsStore）
- 功能特性
  - 全局状态管理：集中管理数据库连接、LLM 模型、查询限制等配置。
  - 配置持久化：可通过外部持久化方案（如 localStorage）与 store 同步，实现跨会话记忆。
  - 状态同步：通过 set(partial) 支持局部更新，避免全量替换导致的性能问题。

- 数据结构
  - 关键字段：sqlConfirmEnabled、maxRows、llmModel、dbHost、dbPort、dbUser、dbDatabase。
  - 默认值：合理默认值确保首次使用即可工作。

- 使用示例（路径）
  - SettingsPanel：读取 store 初始化表单，提交时调用 store.set 与 updateSettings API。
  - 其他组件：通过 useSettingsStore 订阅配置变化，动态调整行为（如是否弹出 SQL 确认）。

- 参数与返回
  - set(partial: Partial<SettingsState>)：无返回，内部通过 Zustand 更新状态。

- 最佳实践
  - 分离 UI 与逻辑：表单只负责收集值，实际保存通过 API 完成，store 仅做本地状态。
  - 类型安全：利用 TypeScript 接口约束，避免传入未知字段。
  - 安全性：敏感字段（如密码）在提交时可选择性传递，避免明文泄露。

章节来源
- [useSettings.ts:1-26](file://frontend/src/hooks/useSettings.ts#L1-L26)
- [SettingsPanel.tsx:20-60](file://frontend/src/components/SettingsPanel.tsx#L20-L60)
- [index.ts:40-50](file://frontend/src/types/index.ts#L40-L50)

## 依赖关系分析
- 类型依赖
  - types/index.ts 为 API 与 Hooks 提供统一的数据契约，确保前后端一致。
- API 依赖
  - api/query.ts 依赖 api/client.ts 的 axios 实例与拦截器，统一错误处理。
- 组件依赖
  - ChatView 依赖 useQuery 与 useChatStore，形成“查询-渲染”的闭环。
  - MainLayout 依赖 useChatStore 渲染历史与清空操作。
  - SettingsPanel 依赖 useSettingsStore 与 updateSettings API。

```mermaid
classDiagram
class ChatState {
+messages : Message[]
+currentSessionId : string
+isLoading : boolean
+addMessage(msg)
+updateMessage(id, partial)
+clearHistory()
+setLoading(v)
}
class SettingsState {
+sqlConfirmEnabled : boolean
+maxRows : number
+llmModel : string
+dbHost : string
+dbPort : number
+dbUser : string
+dbDatabase : string
+set(partial)
}
class QueryResult {
+success : boolean
+sql? : string
+explanation? : string
+data? : { columns : string[], rows : Record<string, unknown>[], total_rows : number }
+chart? : { chart_type, x_col, y_col, title, plotly_json? }
+elapsed_ms : number
+sql_elapsed_ms : number
+error? : string
}
class Message {
+id : string
+role : "user"|"assistant"
+content : string
+result? : QueryResult
+timestamp : number
+status : "pending"|"success"|"error"
}
ChatState --> Message : "管理"
SettingsState --> QueryResult : "影响"
```

图示来源
- [useHistory.ts:8-17](file://frontend/src/hooks/useHistory.ts#L8-L17)
- [useSettings.ts:3-13](file://frontend/src/hooks/useSettings.ts#L3-L13)
- [index.ts:1-50](file://frontend/src/types/index.ts#L1-L50)

章节来源
- [index.ts:1-50](file://frontend/src/types/index.ts#L1-L50)
- [client.ts:1-38](file://frontend/src/api/client.ts#L1-L38)
- [query.ts:1-35](file://frontend/src/api/query.ts#L1-L35)
- [useHistory.ts:1-42](file://frontend/src/hooks/useHistory.ts#L1-L42)
- [useQuery.ts:1-51](file://frontend/src/hooks/useQuery.ts#L1-L51)
- [useSettings.ts:1-26](file://frontend/src/hooks/useSettings.ts#L1-L26)

## 性能考量
- 渲染优化
  - 使用 React.memo 或 useMemo 保护昂贵计算，避免因消息列表频繁更新导致的重渲染。
  - 对长列表采用虚拟滚动或分页，减少 DOM 节点数量。
- 状态粒度
  - 将 isLoading 与 messages 分离订阅，避免无关状态变更触发 UI 更新。
  - 使用局部 set 更新（如 useSettings 的 set），减少不必要的全量替换。
- 请求控制
  - 防抖/去抖：对高频输入进行节流，降低请求频率。
  - 并发控制：利用 isLoading 阻止重复提交，必要时引入队列或取消策略。
- 缓存策略
  - 对相同问题或 SQL 的结果进行缓存，命中时直接渲染，减少网络往返。
  - 结合消息状态作为“轻量缓存”，优先复用 store 中的历史结果。

## 故障排查指南
- 常见问题与定位
  - 无法发起查询：检查 isLoading 是否被意外置为 true，或 queryText 是否为空。
  - 查询无响应：确认 axios 拦截器是否正确返回 Promise.reject，以及后端 /api/query 是否可达。
  - 消息状态异常：核对 updateMessage 的 id 是否正确，避免误更新其他消息。
  - 设置未生效：确认 store.set 已调用且 updateSettings API 成功返回。
- 错误处理
  - axios 响应拦截器：统一包装错误对象，包含 success=false 与 error 字段，便于 UI 一致展示。
  - 异常兜底：当错误对象缺少 error 字段时，使用默认提示，提升健壮性。
- 调试建议
  - 在 ChatView 中打印 messages 与 isLoading，观察状态变化轨迹。
  - 在 SettingsPanel 中打印提交的表单值与 API 响应，验证配置同步链路。

章节来源
- [client.ts:9-35](file://frontend/src/api/client.ts#L9-L35)
- [useQuery.ts:22-44](file://frontend/src/hooks/useQuery.ts#L22-L44)
- [SettingsPanel.tsx:41-60](file://frontend/src/components/SettingsPanel.tsx#L41-L60)

## 结论
本项目通过轻量的 Zustand Store 与清晰的类型定义，构建了简洁而可扩展的状态管理方案。useHistory 提供了可靠的会话与历史管理，useQuery 封装了完整的查询流程并具备良好的错误处理，useSettings 则实现了全局配置的读写与持久化。配合 API 层的统一拦截与错误包装，整体架构具备良好的可维护性与可扩展性。建议后续在缓存策略、并发控制与 UI 优化方面进一步完善，以应对更高负载与更复杂的交互场景。

## 附录
- 开发者自定义 Hook 指南
  - 命名规范：以 use 前缀命名，遵循 React Hooks 规范。
  - 状态拆分：将关注点分离到多个小 Store，避免单一 Store 过大。
  - 类型先行：先定义接口，再实现 Hook，确保类型安全。
  - 错误处理：统一错误包装与提示，保持 UI 一致性。
  - 性能优先：避免不必要的重渲染，合理使用订阅与缓存。
- 状态管理模式扩展方法
  - 引入中间件：如持久化中间件，将 store 自动同步至 localStorage。
  - 分层缓存：在 store 中增加“查询结果缓存”，命中时直接渲染。
  - 并发与取消：引入请求队列与取消令牌，避免竞态与资源浪费。
  - 主题与国际化：通过全局 store 管理主题与语言，实现跨组件共享。