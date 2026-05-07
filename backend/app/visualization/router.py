import re
import warnings

import pandas as pd

from .charts import create_bar_chart, create_line_chart, create_pie_chart, create_scatter_chart

_ID_COLUMN = re.compile(r"^(id|_id)$|_id$", re.IGNORECASE)


def _is_id_column(col: str) -> bool:
    """判断列名是否是 ID 类字段（id, user_id, dept_id 等），不应作为数值轴。"""
    return bool(_ID_COLUMN.search(col.strip()))


def _coerce_types(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_object_dtype(df[col]):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    converted = pd.to_datetime(df[col])
                if converted.notna().any():
                    df[col] = converted
                    continue
            except (ValueError, TypeError):
                pass
            try:
                converted = pd.to_numeric(df[col], errors="coerce")
                if converted.notna().any():
                    df[col] = converted
            except (ValueError, TypeError):
                pass
    return df


def _classify_columns(df: pd.DataFrame) -> dict:
    datetime_cols: list[str] = []
    numeric_cols: list[str] = []
    category_cols: list[str] = []
    for col in df.columns:
        if _is_id_column(col):
            category_cols.append(col)
        elif pd.api.types.is_datetime64_any_dtype(df[col]):
            datetime_cols.append(col)
        elif pd.api.types.is_numeric_dtype(df[col]):
            numeric_cols.append(col)
        else:
            category_cols.append(col)
    return {
        "datetime": datetime_cols,
        "numeric": numeric_cols,
        "category": category_cols,
    }


def recommend_chart(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"chart_type": "table"}

    df = _coerce_types(df)
    types = _classify_columns(df)
    dt = types["datetime"]
    num = types["numeric"]
    cat = types["category"]

    if dt and num:
        x = dt[0]
        y = num[0]
        title = f"{y} 趋势"
        plotly_json = create_line_chart(df, x, y, title)
        return {"chart_type": "line", "x_col": x, "y_col": y, "title": title, "plotly_json": plotly_json}

    if cat and num:
        x = cat[0]
        y = num[0]
        unique_count = df[x].nunique()
        title = f"{x} 按 {y}"
        if unique_count < 6:
            plotly_json = create_pie_chart(df, x, y, title)
            return {"chart_type": "pie", "x_col": x, "y_col": y, "title": title, "plotly_json": plotly_json}
        else:
            plotly_json = create_bar_chart(df, x, y, title)
            return {"chart_type": "bar", "x_col": x, "y_col": y, "title": title, "plotly_json": plotly_json}

    if len(num) >= 2:
        x = num[0]
        y = num[1]
        title = f"{x} vs {y}"
        plotly_json = create_scatter_chart(df, x, y, title)
        return {"chart_type": "scatter", "x_col": x, "y_col": y, "title": title, "plotly_json": plotly_json}

    if num:
        x = df.columns[0]
        y = num[0]
        title = y
        plotly_json = create_bar_chart(df, x, y, title)
        return {"chart_type": "bar", "x_col": x, "y_col": y, "title": title, "plotly_json": plotly_json}

    return {"chart_type": "table"}
