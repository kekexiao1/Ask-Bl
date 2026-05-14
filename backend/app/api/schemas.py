from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="用户自然语言问题")
    session_id: str = Field("", description="会话 ID（多轮对话用）")


class DataPayload(BaseModel):
    columns: list[str] = []
    rows: list[dict] = []
    total_rows: int = 0


class ChartConfig(BaseModel):
    type: str = ""
    x_col: str = ""
    y_col: str = ""
    title: str = ""


class ChartPayload(BaseModel):
    chart_type: str = ""
    x_col: str = ""
    y_col: str = ""
    title: str = ""
    plotly_json: dict | None = None


class QueryResponse(BaseModel):
    success: bool = True
    sql: str | None = None
    explanation: str | None = None
    data: DataPayload | None = None
    chart: ChartPayload | None = None
    elapsed_ms: int = 0
    sql_elapsed_ms: int = 0
    error: str | None = None
    history_summary: str | None = None


class SchemaResponse(BaseModel):
    success: bool = True
    schema_text: str | None = None
    error: str | None = None


class ValidateSqlRequest(BaseModel):
    sql: str = Field(..., description="待校验的 SQL 语句")


class ValidateSqlResponse(BaseModel):
    valid: bool = False
    error: str | None = None


class SettingsUpdateRequest(BaseModel):
    db_host: str | None = None
    db_port: int | None = None
    db_user: str | None = None
    db_password: str | None = None
    db_database: str | None = None
    llm_api_key: str | None = None
    llm_api_base: str | None = None
    llm_model: str | None = None
    sql_max_rows: int | None = None
    sql_timeout_seconds: int | None = None


# ── 会话管理 ──────────────────────────────


class SessionItem(BaseModel):
    """会话列表中的单个条目。"""
    id: str
    title: str
    message_count: int
    updated_at: int


class SessionListResponse(BaseModel):
    """会话列表响应。"""
    sessions: list[SessionItem]


class SessionRenameRequest(BaseModel):
    """重命名会话请求。"""
    title: str
