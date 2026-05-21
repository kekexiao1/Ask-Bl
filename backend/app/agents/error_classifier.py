def categorize_sql_issue(text: str) -> str:
    s = (text or "").lower()
    if any(k in s for k in ["field", "column", "unknown column", "no such column", "missing column", "unknown field"]):
        return "field"
    if any(k in s for k in ["date", "time", "timestamp", "start_date", "end_date", "interval", "month(", "year(", "curdate", "now("]):
        return "time"
    if any(k in s for k in ["join", "on clause", "missing join", "ambiguous column", "cartesian"]):
        return "join"
    if any(k in s for k in ["group by", "aggregate", "having", "count", "sum(", "avg(", "distinct"]):
        return "aggregation"
    return "other"
