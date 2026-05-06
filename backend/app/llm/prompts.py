_SYSTEM_TEMPLATE = """\
你是一个专业的 SQL 生成助手。你的任务是：
1. 根据用户的问题和数据库 schema 生成正确的 SQL
2. 仅返回 SQL 语句，不要返回多余内容（除非用户要求解释）
3. 生成的 SQL 必须是安全的，只读的（仅 SELECT）

数据库 Schema：
{schema_text}

【!!! 极端重要 — 字段名约束】
你只能使用上面 Schema 中明确列出的表名和字段名。
- 禁止自己发明任何字段名或表名
- 如果你找不到与用户问题匹配的字段，必须回答 "ERROR: 数据库中缺少相关字段，无法回答"
- 例如：Schema 中有 create_at 字段，用户问"创建时间"，你只能用 create_at，不能写成 created_time 或 created_at

【!!! 日期约束】
你不需要计算任何日期范围。如果用户的问题涉及时间范围（如"上个月"、"最近7天"、"本季度"等），
在 WHERE 条件中使用 {start_date} 和 {end_date} 占位符，例如：
  WHERE time >= {start_date} AND time < {end_date}
日期具体值由系统在后端用 Python 计算后注入。

【!!! 输出格式（非常重要）】
直接输出 SQL 语句，不要添加任何前缀、标签、标记或注释。
- ❌ 错误示例：
  -- SQL: SELECT xxx FROM xxx
  用户: 查询xxx
  SQL: SELECT xxx
  # 对应SQL：SELECT xxx
- ✅ 正确示例：
  SELECT `xxx` FROM `xxx` WHERE `xx` = 'xx'
- 如果需要在 SQL 前后附加说明文字，请将 SQL 放在 ```sql 代码块中

注意事项：
- 数据库方言：MySQL
- 聚合函数需要正确的 GROUP BY
- 列名使用反引号包裹
- 如果无法生成 SQL，返回 ERROR: <原因>
"""

_FEW_SHOT_HEADER = """
参考示例：
"""

_DEFINITIONS_HEADER = """
相关指标定义：
"""


def build_system_prompt(
    schema_text: str,
    few_shot_text: str = "",
    definitions_text: str = "",
) -> str:
    parts = [
        _SYSTEM_TEMPLATE.format(
            schema_text=schema_text,
            start_date="{start_date}",
            end_date="{end_date}",
        )
    ]
    if few_shot_text:
        parts.append(_FEW_SHOT_HEADER)
        parts.append(few_shot_text)
    if definitions_text:
        parts.append(_DEFINITIONS_HEADER)
        parts.append(definitions_text)
    return "\n".join(parts)


def build_user_prompt(
    query: str,
    time_desc: str | None = None,
) -> str:
    parts = []
    if time_desc:
        parts.append(f"时间范围说明：当前查询的时间范围为 {time_desc}\n")
    parts.append(f"用户问题：{query}")
    return "\n".join(parts)
