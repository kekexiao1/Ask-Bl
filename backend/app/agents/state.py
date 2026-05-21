from typing import Any, TypedDict

from ..database.executor import TimeRange


class QueryState(TypedDict, total=False):
    user_query: str
    session_id: str
    conversation_history: list[dict]

    schema_text: str
    time_range: TimeRange | None
    clean_query: str
    few_shot_text: str
    definitions_text: str
    entity_mappings: str

    generated_sql: str
    sql_explanation: str

    review_decision: str
    review_issues: list[dict]
    error_category: str
    gen_attempt: int
    max_gen_attempts: int

    execution_success: bool
    exec_result_columns: list[str]
    exec_result_rows: list[dict]
    exec_result_row_count: int
    exec_result_elapsed: float
    exec_error: str
    error_fix_suggestion: str
    exec_attempt: int
    max_exec_attempts: int

    summary: str
    chart_config: dict | None

    response_sql: str
    response_explanation: str
    response_success: bool
    response_error: str
    response_elapsed_ms: int
    response_data: Any
    response_chart: Any
    response_sql_elapsed_ms: int
    response_history_summary: str

    messages: list[dict]
