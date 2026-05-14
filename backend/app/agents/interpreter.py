import logging

import pandas as pd

from ..visualization.router import recommend_chart
from .state import QueryState

logger = logging.getLogger("askbi.agent.interpreter")


def interpret_result(state: QueryState) -> dict:
    rows = state.get("exec_result_rows", [])
    columns = state.get("exec_result_columns", [])
    total_rows = state.get("exec_result_row_count", 0)

    if not rows:
        return {
            "summary": "未查询到数据，请尝试调整查询条件",
            "insights": [],
            "chart_config": None,
            "followup_questions": [],
            "messages": [],
        }

    df = pd.DataFrame(rows)
    chart_result = recommend_chart(df)

    chart_config = None
    if chart_result.get("chart_type") != "table" and chart_result.get("plotly_json"):
        chart_config = {
            "chart_type": chart_result["chart_type"],
            "x_col": chart_result.get("x_col", ""),
            "y_col": chart_result.get("y_col", ""),
            "title": chart_result.get("title", ""),
            "plotly_json": chart_result["plotly_json"],
        }

    summary = _build_summary(rows, columns, total_rows, chart_result)

    logger.info("interpret: chart=%s rows=%d cols=%d",
                chart_config.get("chart_type") if chart_config else "table",
                total_rows, len(columns))

    return {
        "summary": summary,
        "insights": [],
        "chart_config": chart_config,
        "followup_questions": [],
        "messages": [{
            "type": "step", "current": 5, "total": 0,
            "message": "正在生成可视化图表...",
        }],
    }


def _build_summary(rows: list[dict], columns: list[str],
                   total_rows: int, chart_result: dict) -> str:
    chart_type = chart_result.get("chart_type", "table")
    chart_name = {"line": "趋势图", "bar": "柱状图", "pie": "饼图",
                  "scatter": "散点图", "table": "表格"}.get(chart_type, "表格")

    if total_rows <= 5:
        preview = []
        for row in rows:
            vals = [f"{c}={row.get(c, '')}" for c in columns[:3] if c in row]
            preview.append("、".join(vals))
        return f"查询完成，共 {total_rows} 行，已生成{chart_name}。结果：{'；'.join(preview)}"

    first_row = rows[0]
    preview_vals = [f"{c}={first_row.get(c, '')}" for c in columns[:3] if c in first_row]
    return f"查询完成，共 {total_rows} 行，已生成{chart_name}。首行：{'、'.join(preview_vals)} 等"
