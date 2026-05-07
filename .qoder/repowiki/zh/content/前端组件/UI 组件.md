# UI 组件

<cite>
**本文引用的文件**
- [ChatView.tsx](file://frontend/src/components/ChatView.tsx)
- [SqlEditor.tsx](file://frontend/src/components/SqlEditor.tsx)
- [DataTable.tsx](file://frontend/src/components/DataTable.tsx)
- [SettingsPanel.tsx](file://frontend/src/components/SettingsPanel.tsx)
- [SqlBlock.tsx](file://frontend/src/components/SqlBlock.tsx)
- [ChartCard.tsx](file://frontend/src/components/ChartCard.tsx)
- [ResultView.tsx](file://frontend/src/components/ResultView.tsx)
- [useHistory.ts](file://frontend/src/hooks/useHistory.ts)
- [useQuery.ts](file://frontend/src/hooks/useQuery.ts)
- [useSettings.ts](file://frontend/src/hooks/useSettings.ts)
- [query.ts](file://frontend/src/api/query.ts)
- [client.ts](file://frontend/src/api/client.ts)
- [index.ts](file://frontend/src/types/index.ts)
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
本文件为 AskBI UI 组件库的组件文档，聚焦以下四个核心组件：
- 聊天界面（ChatView）：负责消息历史管理、实时交互与用户输入校验。
- SQL 编辑器（SqlEditor）：当前处于“待实现”阶段，后续将提供 SQL 编辑与确认能力。
- 数据表格（DataTable）：负责数据渲染、动态列生成、排序筛选与导出功能。
- 设置面板（SettingsPanel）：提供数据库与 LLM 配置界面，含表单验证、连接测试、持久化与实时预览。

同时，文档涵盖各组件的 API 接口定义、事件处理机制、样式定制选项、可访问性支持、性能优化策略以及跨浏览器兼容性说明。

## 项目结构
前端采用按组件分层组织，核心组件位于 src/components，状态通过 Zustand hooks 管理，API 请求封装在 src/api 下，类型定义集中在 src/types。

```mermaid
graph TB
subgraph "组件层"
CV["ChatView.tsx"]
SE["SqlEditor.tsx"]
DT["DataTable.tsx"]
SP["SettingsPanel.tsx"]
SB["SqlBlock.tsx"]
CC["ChartCard.tsx"]
RV["ResultView.tsx"]
end
subgraph "Hooks 层"
UH["useHistory.ts"]
UQ["useQuery.ts"]
US["useSettings.ts"]
end
subgraph "API 层"
AQ["query.ts"]
AC["client.ts"]
end
subgraph "类型定义"
T["index.ts"]
end
CV --> UH
CV --> UQ
CV --> SB
CV --> CC
CV --> DT
SP --> US
SB --> AQ
CC --> AQ
DT --> AQ
RV --> SB
RV --> CC
RV --> DT
UQ --> UH
UQ --> AQ
AQ --> AC
CV -. 类型引用 .-> T
SP -. 类型引用 .-> T
DT -. 类型引用 .-> T
SB -. 类型引用 .-> T
CC -. 类型引用 .-> T
RV -. 类型引用 .-> T
```

图表来源
- [ChatView.tsx:1-148](file://frontend/src/components/ChatView.tsx#L1-L148)
- [SqlEditor.tsx:1-17](file://frontend/src/components/SqlEditor.tsx#L1-L17)
- [DataTable.tsx:1-130](file://frontend/src/components/DataTable.tsx#L1-L130)
- [SettingsPanel.tsx:1-128](file://frontend/src/components/SettingsPanel.tsx#L1-L128)
- [SqlBlock.tsx:1-68](file://frontend/src/components/SqlBlock.tsx#L1-L68)
- [ChartCard.tsx:1-40](file://frontend/src/components/ChartCard.tsx#L1-L40)
- [ResultView.tsx:1-28](file://frontend/src/components/ResultView.tsx#L1-L28)
- [useHistory.ts:1-42](file://frontend/src/hooks/useHistory.ts#L1-L42)
- [useQuery.ts:1-50](file://frontend/src/hooks/useQuery.ts#L1-L50)
- [useSettings.ts:1-26](file://frontend/src/hooks/useSettings.ts#L1-L26)
- [query.ts:1-35](file://frontend/src/api/query.ts#L1-L35)
- [client.ts:1-35](file://frontend/src/api/client.ts#L1-L35)
- [index.ts:1-49](file://frontend/src/types/index.ts#L1-L49)

章节来源
- [ChatView.tsx:1-148](file://frontend/src/components/ChatView.tsx#L1-L148)
- [DataTable.tsx:1-130](file://frontend/src/components/DataTable.tsx#L1-L130)
- [SettingsPanel.tsx:1-128](file://frontend/src/components/SettingsPanel.tsx#L1-L128)
- [SqlEditor.tsx:1-17](file://frontend/src/components/SqlEditor.tsx#L1-L17)

## 核心组件
- ChatView：聊天对话容器，负责消息列表渲染、输入框交互、滚动定位、加载态与错误提示。
- DataTable：基于 Ant Design Table 的数据表格，具备动态列、智能宽度、排序、复制与导出。
- SettingsPanel：基于 Ant Design Drawer 的设置抽屉，包含数据库连接测试、表单校验与配置持久化。
- SqlEditor：占位组件，预留 SQL 编辑与执行确认流程（Phase 2）。

章节来源
- [ChatView.tsx:46-147](file://frontend/src/components/ChatView.tsx#L46-L147)
- [DataTable.tsx:23-129](file://frontend/src/components/DataTable.tsx#L23-L129)
- [SettingsPanel.tsx:20-127](file://frontend/src/components/SettingsPanel.tsx#L20-L127)
- [SqlEditor.tsx:10-16](file://frontend/src/components/SqlEditor.tsx#L10-L16)

## 架构总览
下图展示了从用户输入到结果渲染的整体流程，以及组件间的数据流与依赖关系。

```mermaid
sequenceDiagram
participant U as "用户"
participant CV as "ChatView"
participant UQ as "useQuery"
participant UH as "useChatStore"
participant API as "sendQuery(/api/query)"
participant AC as "apiClient"
participant SB as "SqlBlock"
participant CC as "ChartCard"
participant DT as "DataTable"
U->>CV : 输入自然语言问题
CV->>UQ : submitQuery(text)
UQ->>UH : addMessage(用户消息)
UQ->>UH : addMessage(助手消息, pending)
UQ->>AC : POST /api/query
AC-->>UQ : QueryResult
UQ->>UH : updateMessage(助手消息, 结果)
UQ->>UH : setLoading(false)
UH-->>CV : messages 更新
CV->>SB : 渲染 SQL若存在
CV->>CC : 渲染图表若存在
CV->>DT : 渲染数据表若存在
```

图表来源
- [ChatView.tsx:46-147](file://frontend/src/components/ChatView.tsx#L46-L147)
- [useQuery.ts:8-46](file://frontend/src/hooks/useQuery.ts#L8-L46)
- [useHistory.ts:19-41](file://frontend/src/hooks/useHistory.ts#L19-L41)
- [query.ts:4-13](file://frontend/src/api/query.ts#L4-L13)
- [client.ts:3-35](file://frontend/src/api/client.ts#L3-L35)
- [SqlBlock.tsx:14-67](file://frontend/src/components/SqlBlock.tsx#L14-L67)
- [ChartCard.tsx:8-39](file://frontend/src/components/ChartCard.tsx#L8-L39)
- [DataTable.tsx:23-129](file://frontend/src/components/DataTable.tsx#L23-L129)

## 详细组件分析

### 聊天界面（ChatView）
- 功能要点
  - 消息历史管理：使用 Zustand 状态存储 messages、currentSessionId、isLoading；支持添加消息、更新消息、清空历史、切换加载态。
  - 实时交互处理：通过 useQuery 提交查询，等待后端返回结果并更新对应消息的状态与内容。
  - 用户输入验证：禁用 Enter 键触发发送；输入为空或正在加载时阻止提交；回车键支持 Shift 多行输入。
  - 结果渲染：根据消息状态显示加载态、错误提示；根据 QueryResult 渲染 SQL、图表与数据表；支持解释文本展示。
  - 自动滚动：每次消息更新后滚动到底部，确保最新消息可见。
- API 接口
  - submitQuery：对外暴露的查询提交函数，内部调用 sendQuery 并更新状态。
  - useChatStore：提供 addMessage、updateMessage、clearHistory、setLoading 等方法。
- 事件处理机制
  - 文本域键盘事件：监听 Enter 键，Shift+Enter 触发换行。
  - 发送按钮点击事件：调用 handleSend。
- 样式定制选项
  - 支持通过内联样式覆盖气泡背景色、圆角、最大宽度等。
  - 使用 Ant Design 组件的默认主题与尺寸。
- 可访问性支持
  - 使用语义化标签与合理的颜色对比度；提供键盘快捷键支持。
- 性能优化策略
  - 使用 React.memo 化子组件（如 AssistantMessage）以减少重渲染。
  - 滚动使用 smooth 动画，避免频繁强制布局。
- 跨浏览器兼容性
  - 使用标准 DOM API 与现代浏览器特性；注意旧版浏览器对 Clipboard API 的支持差异。

```mermaid
flowchart TD
Start(["开始"]) --> InputCheck["检查输入是否为空或正在加载"]
InputCheck --> |是| Disable["阻止提交并保持禁用状态"]
InputCheck --> |否| AddUser["添加用户消息"]
AddUser --> AddAssistant["添加助手消息(状态=pending)"]
AddAssistant --> Submit["调用 sendQuery 提交查询"]
Submit --> LoadingOff["关闭加载态"]
LoadingOff --> UpdateMsg["更新助手消息状态与结果"]
UpdateMsg --> Render["渲染结果(SQL/图表/表格)"]
Render --> Scroll["滚动到底部"]
Scroll --> End(["结束"])
```

图表来源
- [ChatView.tsx:57-69](file://frontend/src/components/ChatView.tsx#L57-L69)
- [useQuery.ts:8-46](file://frontend/src/hooks/useQuery.ts#L8-L46)
- [useHistory.ts:24-34](file://frontend/src/hooks/useHistory.ts#L24-L34)

章节来源
- [ChatView.tsx:46-147](file://frontend/src/components/ChatView.tsx#L46-L147)
- [useQuery.ts:5-49](file://frontend/src/hooks/useQuery.ts#L5-L49)
- [useHistory.ts:8-41](file://frontend/src/hooks/useHistory.ts#L8-L41)

### SQL 编辑器（SqlEditor）
- 当前状态
  - 组件已定义 Props（open、sql、onClose、onExecute），但尚未实现具体编辑逻辑。
- 后续实现建议
  - 引入代码编辑器（如 monaco-editor 或 @uiw/react-textarea-code-editor）。
  - 实现 SQL 语法高亮、基本补全与错误提示。
  - 增加“确认执行”按钮，调用 onExecute 回传编辑后的 SQL。
- API 接口
  - Props：open、sql、onClose、onExecute。
- 事件处理机制
  - 关闭弹窗：onClose。
  - 执行回调：onExecute(editedSql)。
- 样式定制选项
  - 基于 Ant Design Modal 的标题与布局进行扩展。
- 可访问性支持
  - 提供键盘导航与屏幕阅读器友好的标签。
- 性能优化策略
  - 编辑器懒加载与按需渲染。
- 跨浏览器兼容性
  - 注意不同浏览器对编辑器库的支持差异。

章节来源
- [SqlEditor.tsx:3-16](file://frontend/src/components/SqlEditor.tsx#L3-L16)

### 数据表格（DataTable）
- 功能要点
  - 动态列生成：根据 columns 数组生成列定义，自动设置宽度与排序规则。
  - 智能宽度：针对常见字段名（如 id、email、name、time）设定默认宽度。
  - 排序与筛选：内置排序逻辑，支持数字与字符串比较；Ant Design Table 提供筛选能力。
  - 行复制：右侧固定操作列提供复制整行 JSON 的按钮。
  - 导出功能：支持导出 CSV 与 JSON，自动下载文件。
  - 分页与滚动：每页 20 条，支持横向滚动以适配宽表。
- API 接口
  - Props：columns（string[]）、rows（Record<string, unknown>[]）。
- 事件处理机制
  - 复制按钮：写入剪贴板并提示成功。
  - 导出菜单：CSV/JSON 两种格式，生成 Blob 并触发下载。
- 样式定制选项
  - 行交替背景色、悬停高亮、表头样式通过内联样式注入。
  - 可通过外部样式覆盖 Ant Design 默认样式。
- 可访问性支持
  - 表格具备可读性与键盘导航；建议为操作按钮提供 aria-label。
- 性能优化策略
  - 使用 rowKey 与虚拟滚动（如需要）提升大数据量渲染性能。
  - 列宽计算与 ellipsis 控制文本溢出，避免过度重排。
- 跨浏览器兼容性
  - Blob 下载与 Clipboard API 在现代浏览器中可用；需注意旧版 IE 不支持。

```mermaid
classDiagram
class DataTable {
+props : columns : string[]
+props : rows : Record<string, unknown>[]
+smartWidth(col) : number?
+render() : JSX.Element
}
class AntD_Table {
+columns : ColumnsType
+dataSource : Row[]
+pagination
+scroll
+size
}
DataTable --> AntD_Table : "生成列与数据源"
```

图表来源
- [DataTable.tsx:23-129](file://frontend/src/components/DataTable.tsx#L23-L129)

章节来源
- [DataTable.tsx:23-129](file://frontend/src/components/DataTable.tsx#L23-L129)

### 设置面板（SettingsPanel）
- 功能要点
  - 数据库连接测试：调用 fetchSchema，成功/失败分别反馈状态与消息。
  - 表单验证：基于 Ant Design Form 的默认校验；端口、行数、超时范围限制。
  - 实时预览：表单初始值来自 useSettingsStore，保存后立即生效。
  - 配置持久化：保存成功后调用 updateSettings，将配置同步至后端。
  - 抽屉布局：宽度 440，右上角保存按钮触发保存流程。
- API 接口
  - fetchSchema：测试数据库连接。
  - updateSettings：保存配置。
- 事件处理机制
  - 测试连接：handleTest -> fetchSchema -> 成功/失败状态反馈。
  - 保存配置：handleSave -> 获取表单值 -> 写入 store -> 调用 updateSettings -> 成功/失败消息。
- 样式定制选项
  - Drawer 宽度与按钮位置可通过 props 调整。
- 可访问性支持
  - 表单项具备标签与占位符；建议为按钮添加 aria-label。
- 性能优化策略
  - 表单懒加载与防抖保存。
- 跨浏览器兼容性
  - 表单控件在主流浏览器中表现一致。

```mermaid
sequenceDiagram
participant U as "用户"
participant SP as "SettingsPanel"
participant US as "useSettingsStore"
participant API as "updateSettings"
participant AC as "apiClient"
U->>SP : 点击“测试连接”
SP->>AC : GET /api/schema
AC-->>SP : SchemaResult
SP-->>U : 显示连接成功/失败
U->>SP : 点击“保存”
SP->>US : set(表单值)
SP->>AC : POST /api/settings/update
AC-->>SP : 成功
SP-->>U : 显示保存成功
```

图表来源
- [SettingsPanel.tsx:26-60](file://frontend/src/components/SettingsPanel.tsx#L26-L60)
- [query.ts:30-34](file://frontend/src/api/query.ts#L30-L34)
- [client.ts:3-35](file://frontend/src/api/client.ts#L3-L35)

章节来源
- [SettingsPanel.tsx:20-127](file://frontend/src/components/SettingsPanel.tsx#L20-L127)
- [useSettings.ts:15-25](file://frontend/src/hooks/useSettings.ts#L15-L25)
- [query.ts:15-34](file://frontend/src/api/query.ts#L15-L34)

### 辅助组件与工具
- SqlBlock：SQL 代码块组件，支持复制与可选的“编辑”按钮，使用 react-syntax-highlighter 进行语法高亮。
- ChartCard：基于 Plotly 的可视化卡片，接收 plotly_json 渲染图表，并在卸载时清理实例。
- ResultView：统一的结果视图容器，根据 QueryResult 渲染 SQL、图表与数据表。

章节来源
- [SqlBlock.tsx:14-67](file://frontend/src/components/SqlBlock.tsx#L14-L67)
- [ChartCard.tsx:8-39](file://frontend/src/components/ChartCard.tsx#L8-L39)
- [ResultView.tsx:10-27](file://frontend/src/components/ResultView.tsx#L10-L27)

## 依赖关系分析
- 组件耦合
  - ChatView 依赖 useQuery 与 useChatStore，间接依赖 API 层与类型定义。
  - DataTable、SqlBlock、ChartCard 作为纯展示组件，依赖类型定义与 Ant Design。
  - SettingsPanel 依赖 useSettingsStore 与 API 层。
- 外部依赖
  - Ant Design：提供基础 UI 组件与样式。
  - Axios：统一的 HTTP 客户端，包含拦截器处理错误。
  - react-syntax-highlighter：SQL 语法高亮。
  - plotly.js：图表渲染。
- 循环依赖
  - 未发现循环依赖；组件间为单向依赖。

```mermaid
graph LR
CV["ChatView"] --> UQ["useQuery"]
CV --> UH["useChatStore"]
CV --> SB["SqlBlock"]
CV --> CC["ChartCard"]
CV --> DT["DataTable"]
UQ --> UH
UQ --> API["query.ts"]
SP["SettingsPanel"] --> US["useSettingsStore"]
SP --> API
SB --> API
CC --> API
DT --> API
API --> AC["client.ts"]
CV -. 类型 .-> T["types/index.ts"]
SP -. 类型 .-> T
DT -. 类型 .-> T
SB -. 类型 .-> T
CC -. 类型 .-> T
```

图表来源
- [ChatView.tsx:1-148](file://frontend/src/components/ChatView.tsx#L1-L148)
- [useQuery.ts:1-50](file://frontend/src/hooks/useQuery.ts#L1-L50)
- [useHistory.ts:1-42](file://frontend/src/hooks/useHistory.ts#L1-L42)
- [SettingsPanel.tsx:1-128](file://frontend/src/components/SettingsPanel.tsx#L1-L128)
- [useSettings.ts:1-26](file://frontend/src/hooks/useSettings.ts#L1-L26)
- [query.ts:1-35](file://frontend/src/api/query.ts#L1-L35)
- [client.ts:1-35](file://frontend/src/api/client.ts#L1-L35)
- [index.ts:1-49](file://frontend/src/types/index.ts#L1-L49)

章节来源
- [query.ts:1-35](file://frontend/src/api/query.ts#L1-L35)
- [client.ts:1-35](file://frontend/src/api/client.ts#L1-L35)
- [index.ts:1-49](file://frontend/src/types/index.ts#L1-L49)

## 性能考虑
- 渲染优化
  - ChatView 中的消息列表使用稳定 key，避免不必要的重排。
  - DataTable 使用 rowKey 与小尺寸字体，减少渲染开销。
- 网络与超时
  - axios 超时时间较长（120 秒），适合长查询场景；建议在 UI 上提供取消或中断机制。
- 图表与大表
  - ChartCard 在卸载时清理 Plotly 实例，防止内存泄漏。
  - DataTable 支持横向滚动与分页，避免一次性渲染过多节点。
- 存储与状态
  - 使用 Zustand 管理轻量状态，避免全局状态污染。

## 故障排查指南
- 聊天无响应
  - 检查 isLoading 状态是否被正确切换；确认 submitQuery 是否被调用。
  - 查看 useQuery 的异常分支，确保错误信息被正确更新到消息状态。
- SQL 无法复制
  - 确认浏览器支持 Clipboard API；在旧版浏览器中可能不可用。
- 图表不显示
  - 检查 plotly_json 是否有效；确认 ChartCard 的 ref 是否正确挂载。
- 数据表空白
  - 确认 columns 与 rows 是否为空；检查导出与复制逻辑是否触发。
- 设置保存失败
  - 查看 updateSettings 的网络请求与后端响应；确认表单值范围是否合法。

章节来源
- [useQuery.ts:28-43](file://frontend/src/hooks/useQuery.ts#L28-L43)
- [SqlBlock.tsx:15-18](file://frontend/src/components/SqlBlock.tsx#L15-L18)
- [ChartCard.tsx:17-31](file://frontend/src/components/ChartCard.tsx#L17-L31)
- [DataTable.tsx:73-97](file://frontend/src/components/DataTable.tsx#L73-L97)
- [query.ts:30-34](file://frontend/src/api/query.ts#L30-L34)

## 结论
AskBI UI 组件库围绕“自然语言查询—SQL 展示—结果可视化—配置管理”的完整链路构建，组件职责清晰、依赖关系明确。ChatView 与 DataTable 提供了良好的用户体验与可扩展性；SettingsPanel 实现了关键配置的可视化与持久化；SqlEditor 作为后续增强点，将完善 SQL 编辑与确认流程。整体设计兼顾可访问性与性能，适合在多浏览器环境下稳定运行。

## 附录
- API 接口一览
  - /api/query：POST，参数包含 query 与 session_id，返回 QueryResult。
  - /api/schema：GET，返回 SchemaResult，用于数据库连接测试。
  - /api/validate-sql：POST，参数包含 sql，返回 { valid: boolean }。
  - /api/settings/update：POST，参数为配置对象，用于保存设置。
- 类型定义
  - QueryResult：包含 success、sql、explanation、data、chart、elapsed_ms、error。
  - SchemaResult：包含 success、schema_text、error。
  - Message：包含 id、role、content、result、timestamp、status。
  - AppSettings：包含 sqlConfirmEnabled、maxRows、llmModel、dbHost、dbPort、dbUser、dbDatabase。

章节来源
- [query.ts:4-34](file://frontend/src/api/query.ts#L4-L34)
- [index.ts:2-48](file://frontend/src/types/index.ts#L2-L48)