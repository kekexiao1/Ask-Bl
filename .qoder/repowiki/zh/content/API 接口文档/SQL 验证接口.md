# SQL 验证接口

<cite>
**本文引用的文件**
- [backend/app/api/router.py](file://backend/app/api/router.py)
- [backend/app/api/schemas.py](file://backend/app/api/schemas.py)
- [backend/app/llm/parser.py](file://backend/app/llm/parser.py)
- [frontend/src/api/query.ts](file://frontend/src/api/query.ts)
- [frontend/src/api/client.ts](file://frontend/src/api/client.ts)
- [backend/app/main.py](file://backend/app/main.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构概览](#架构概览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)

## 简介

AskBI 是一个自然语言到 SQL 的智能查询系统，提供了 SQL 语法验证功能。本文档详细说明了 `/api/validate-sql` 端点的功能、请求参数和响应格式，包括 ValidateSqlRequest 和 ValidateSqlResponse 的数据模型说明和使用示例。文档还解释了 SQL 语法验证的工作原理和验证规则，并提供了 SQL 调试和错误诊断的实用指南。

## 项目结构

AskBI 采用前后端分离的架构设计，后端基于 FastAPI 构建，前端使用 React + TypeScript 开发。

```mermaid
graph TB
subgraph "前端 (React + TypeScript)"
FE_Client[API 客户端]
FE_Query[查询模块]
FE_Editor[SQL 编辑器]
end
subgraph "后端 (FastAPI)"
BE_Main[应用入口]
BE_Router[路由管理]
BE_API[API 层]
BE_LLMParse[LLM 解析器]
BE_DB[数据库层]
end
FE_Client --> BE_Router
FE_Query --> FE_Client
FE_Editor --> FE_Query
BE_Main --> BE_Router
BE_Router --> BE_API
BE_API --> BE_LLMParse
BE_API --> BE_DB
```

**图表来源**
- [backend/app/main.py:15-30](file://backend/app/main.py#L15-L30)
- [backend/app/api/router.py:20](file://backend/app/api/router.py#L20)

**章节来源**
- [backend/app/main.py:15-30](file://backend/app/main.py#L15-L30)
- [backend/app/api/router.py:20](file://backend/app/api/router.py#L20)

## 核心组件

### API 路由定义

系统在 `backend/app/api/router.py` 中定义了 `/api/validate-sql` 端点，该端点负责处理 SQL 语法验证请求。

### 数据模型

系统使用 Pydantic 定义了标准的数据传输对象：

- **ValidateSqlRequest**: 包含待验证的 SQL 语句字段
- **ValidateSqlResponse**: 包含验证结果和错误信息

**章节来源**
- [backend/app/api/router.py:55-58](file://backend/app/api/router.py#L55-L58)
- [backend/app/api/schemas.py:46-52](file://backend/app/api/schemas.py#L46-L52)

## 架构概览

SQL 验证接口在整个系统中的位置和交互关系如下：

```mermaid
sequenceDiagram
participant Client as 前端客户端
participant API as API 路由
participant Parser as SQL 解析器
participant DB as 数据库
Client->>API : POST /api/validate-sql
API->>Parser : validate_sql_syntax(sql)
Parser->>Parser : 检查 SQL 语法规则
Parser-->>API : 返回验证结果
API-->>Client : JSON 响应 (valid, error)
Note over Client,DB : 实际执行 SQL 需要调用 /api/query 端点
```

**图表来源**
- [backend/app/api/router.py:55-58](file://backend/app/api/router.py#L55-L58)
- [backend/app/llm/parser.py:91-98](file://backend/app/llm/parser.py#L91-L98)

## 详细组件分析

### ValidateSqlRequest 数据模型

ValidateSqlRequest 是 SQL 验证接口的请求数据模型，定义如下：

| 字段名 | 类型 | 必填 | 描述 |
|--------|------|------|------|
| sql | string | 是 | 待校验的 SQL 语句 |

该模型确保了：
- 必须提供有效的 SQL 语句
- 使用 Pydantic 的自动验证机制
- 支持描述性文档生成

**章节来源**
- [backend/app/api/schemas.py:46-48](file://backend/app/api/schemas.py#L46-L48)

### ValidateSqlResponse 数据模型

ValidateSqlResponse 是 SQL 验证接口的响应数据模型，定义如下：

| 字段名 | 类型 | 默认值 | 描述 |
|--------|------|--------|------|
| valid | boolean | False | 验证结果，true 表示通过，false 表示失败 |
| error | string 或 null | None | 错误信息，验证通过时不返回错误 |

该模型的设计特点：
- 使用可选字段来区分成功和失败状态
- 提供清晰的错误信息反馈
- 符合 RESTful API 设计原则

**章节来源**
- [backend/app/api/schemas.py:50-53](file://backend/app/api/schemas.py#L50-L53)

### SQL 语法验证规则

SQL 语法验证通过 `validate_sql_syntax` 函数实现，采用三层验证机制：

#### 规则 1：基本格式检查
- 检查 SQL 语句是否为空或仅包含空白字符
- 返回 False 表示验证失败

#### 规则 2：查询类型检查
- 验证 SQL 语句必须以 SELECT 或 WITH 关键字开头
- 这是系统安全策略的重要组成部分
- 确保只允许查询操作，不允许修改数据库的操作

#### 规则 3：黑名单检查
- 检测 SQL 语句中是否包含危险操作关键字
- 黑名单包含：DROP、INSERT、UPDATE、DELETE、ALTER、TRUNCATE、EXEC、CREATE、REPLACE
- 这些操作可能对数据库造成不可逆的影响

```mermaid
flowchart TD
Start([开始验证]) --> CheckEmpty["检查是否为空"]
CheckEmpty --> Empty{"为空?"}
Empty --> |是| ReturnFalse1["返回 False"]
Empty --> |否| CheckType["检查查询类型"]
CheckType --> TypeValid{"以 SELECT/WITH 开头?"}
TypeValid --> |否| ReturnFalse2["返回 False"]
TypeValid --> |是| CheckBlacklist["检查黑名单关键字"]
CheckBlacklist --> BlacklistFound{"发现危险关键字?"}
BlacklistFound --> |是| ReturnFalse3["返回 False"]
BlacklistFound --> |否| ReturnTrue["返回 True"]
ReturnFalse1 --> End([结束])
ReturnFalse2 --> End
ReturnFalse3 --> End
ReturnTrue --> End
```

**图表来源**
- [backend/app/llm/parser.py:91-98](file://backend/app/llm/parser.py#L91-L98)

**章节来源**
- [backend/app/llm/parser.py:91-98](file://backend/app/llm/parser.py#L91-L98)

### API 端点实现

`/api/validate-sql` 端点的实现逻辑：

```mermaid
sequenceDiagram
participant Client as 客户端
participant Router as 路由器
participant Parser as 解析器
participant Response as 响应对象
Client->>Router : POST /api/validate-sql
Router->>Parser : validate_sql_syntax(request.sql)
Parser-->>Router : valid (boolean)
Router->>Response : 创建 ValidateSqlResponse
Response-->>Client : JSON 响应
```

**图表来源**
- [backend/app/api/router.py:55-58](file://backend/app/api/router.py#L55-L58)

**章节来源**
- [backend/app/api/router.py:55-58](file://backend/app/api/router.py#L55-L58)

### 前端集成

前端通过 `validateSql` 函数调用 SQL 验证接口：

```mermaid
sequenceDiagram
participant FE as 前端组件
participant API as API 客户端
participant BE as 后端服务
FE->>API : validateSql(sql)
API->>BE : POST /api/validate-sql
BE-->>API : {valid : boolean}
API-->>FE : 返回验证结果
FE->>FE : 根据结果更新 UI 状态
```

**图表来源**
- [frontend/src/api/query.ts:23-28](file://frontend/src/api/query.ts#L23-L28)

**章节来源**
- [frontend/src/api/query.ts:23-28](file://frontend/src/api/query.ts#L23-L28)

## 依赖关系分析

SQL 验证接口的依赖关系图：

```mermaid
graph LR
subgraph "外部依赖"
Axios[Axios HTTP 客户端]
Pydantic[Pydantic 数据验证]
end
subgraph "后端模块"
Router[API 路由器]
Parser[SQL 解析器]
Schemas[数据模型]
end
subgraph "前端模块"
FE_Client[API 客户端]
FE_Query[查询模块]
end
FE_Client --> Axios
FE_Query --> FE_Client
Router --> Parser
Router --> Schemas
Parser --> Pydantic
```

**图表来源**
- [backend/app/api/router.py:3](file://backend/app/api/router.py#L3)
- [backend/app/llm/parser.py:1](file://backend/app/llm/parser.py#L1)

**章节来源**
- [backend/app/api/router.py:3](file://backend/app/api/router.py#L3)
- [backend/app/llm/parser.py:1](file://backend/app/llm/parser.py#L1)

## 性能考虑

SQL 语法验证是一个轻量级操作，主要考虑以下性能因素：

1. **内存使用**：验证过程只涉及字符串匹配和正则表达式操作，内存占用极低
2. **CPU 时间**：正则表达式匹配操作通常在微秒级别完成
3. **网络延迟**：主要受网络状况影响，本地开发环境通常在几十毫秒内完成
4. **并发处理**：FastAPI 基于异步处理，可以有效处理多个并发验证请求

## 故障排除指南

### 常见错误类型及解决方案

#### 1. SQL 语句为空
**症状**：返回 `valid: false`，`error: null`
**原因**：请求中没有提供 SQL 字段或为空字符串
**解决方案**：确保在请求中提供有效的 SQL 语句

#### 2. 非查询语句
**症状**：返回 `valid: false`，`error: "SQL 语法校验未通过"`
**原因**：SQL 语句不以 SELECT 或 WITH 开头
**解决方案**：确保 SQL 语句以 SELECT 或 WITH 关键字开始

#### 3. 包含危险关键字
**症状**：返回 `valid: false`，`error: "SQL 语法校验未通过"`
**原因**：SQL 语句包含 DROP、INSERT、UPDATE、DELETE 等危险关键字
**解决方案**：移除或替换这些危险关键字，只保留查询操作

#### 4. 前端调用错误
**症状**：网络请求失败或超时
**原因**：API 地址配置错误或网络连接问题
**解决方案**：
- 检查 `VITE_API_BASE_URL` 环境变量设置
- 确认后端服务正在运行
- 检查 CORS 配置

### 调试技巧

#### 后端调试
1. 查看日志输出：后端会在验证过程中记录详细的日志信息
2. 使用浏览器开发者工具：检查网络请求和响应
3. 测试不同类型的 SQL 语句：验证各种边界情况

#### 前端调试
1. 检查 API 客户端配置：确认 base URL 设置正确
2. 验证响应数据结构：确保接收的数据格式符合预期
3. 实现错误处理：为网络错误和业务错误提供适当的处理逻辑

### SQL 语法错误识别与修复

#### 识别常见问题
1. **语法错误**：缺少分号、括号不匹配、关键字拼写错误
2. **逻辑错误**：表名或列名不存在、数据类型不匹配
3. **性能问题**：缺少索引、复杂嵌套查询、全表扫描

#### 修复建议
1. **逐步验证**：从简单的 SELECT 语句开始，逐步增加复杂度
2. **使用工具**：利用 SQL 格式化工具检查语法
3. **测试数据**：使用小规模测试数据验证查询逻辑
4. **性能优化**：添加适当的索引和 LIMIT 子句

## 结论

AskBI 的 SQL 验证接口提供了一个简洁而强大的 SQL 语法验证功能。通过三层验证机制（格式检查、查询类型检查、黑名单检查），系统能够有效防止恶意 SQL 注入和危险操作。

该接口的设计具有以下优点：
- **安全性**：严格的 SQL 语法和操作类型限制
- **易用性**：简单明了的请求和响应格式
- **可扩展性**：基于 FastAPI 和 Pydantic 的现代化架构
- **可靠性**：完善的错误处理和日志记录机制

对于开发者而言，理解这些验证规则和错误处理机制有助于更好地使用和扩展该功能。同时，结合前端的实时验证功能，可以为用户提供更好的开发体验。