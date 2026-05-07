import logging
from datetime import datetime
from threading import Lock

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.dialects.mysql import ENUM as MySQLENUM

from .engine import get_engine

logger = logging.getLogger("askbi.schema")


def _format_type(col_type) -> str:
    if isinstance(col_type, MySQLENUM) and col_type.enums:
        values = ", ".join(col_type.enums)
        return f"ENUM({values})"
    return str(col_type)

_schema_cache: dict | None = None
_cache_time: datetime | None = None
_lock = Lock()


def get_schema(force_refresh: bool = False) -> list[dict]:
    global _schema_cache, _cache_time
    if not force_refresh and _schema_cache is not None:
        return _schema_cache

    with _lock:
        if not force_refresh and _schema_cache is not None:
            return _schema_cache

        engine = get_engine()
        inspector = sa_inspect(engine)
        db_name = engine.url.database

        tables = []
        try:
            table_names = inspector.get_table_names(schema=db_name or None)
        except Exception as e:
            logger.warning("get_table_names with schema=%r failed, retrying without schema: %s", db_name, e)
            table_names = inspector.get_table_names()

        for table_name in table_names:
            pk_constraint = inspector.get_pk_constraint(table_name)
            pk_columns = pk_constraint.get("constrained_columns", []) if pk_constraint else []

            fk_list = inspector.get_foreign_keys(table_name)

            columns = []
            for col in inspector.get_columns(table_name):
                col_info = {
                    "name": col["name"],
                    "type": _format_type(col["type"]),
                    "nullable": col.get("nullable", True),
                    "default": str(col.get("default", "")) if col.get("default") is not None else "",
                    "primary_key": col["name"] in pk_columns,
                    "comment": col.get("comment", "") or "",
                    "foreign_key": "",
                }
                for fk in fk_list:
                    for col_name in fk["constrained_columns"]:
                        if col_name == col["name"]:
                            col_info["foreign_key"] = f'{fk["referred_table"]}.{fk["referred_columns"][0]}'
                columns.append(col_info)

            table_comment = inspector.get_table_comment(table_name)
            tables.append({
                "name": table_name,
                "comment": table_comment.get("text", "") if table_comment else "",
                "columns": columns,
            })

        _schema_cache = tables
        _cache_time = datetime.now()
        return tables


def get_schema_text(force_refresh: bool = False) -> str:
    tables = get_schema(force_refresh=force_refresh)
    lines = []
    for table in tables:
        header = f"## 表 {table['name']}"
        if table["comment"]:
            header += f"（{table['comment']}）"
        lines.append(header)

        for col in table["columns"]:
            parts = [f"- {col['name']} ({col['type']}"]
            if col["primary_key"]:
                parts[0] += ", 主键"
            if col["foreign_key"]:
                parts[0] += f", 外键 → {col['foreign_key']}"
            parts[0] += ")"
            if col["comment"]:
                parts.append(col["comment"])
            if col["nullable"] is False:
                parts.append("NOT NULL")
            lines.append(": ".join(parts))
        lines.append("")
    return "\n".join(lines)


def get_cache_info() -> dict | None:
    if _cache_time is None:
        return None
    return {
        "cached_at": _cache_time.isoformat(),
        "table_count": len(_schema_cache) if _schema_cache else 0,
    }


def refresh_schema() -> str:
    return get_schema_text(force_refresh=True)
