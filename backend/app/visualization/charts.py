import pandas as pd
import plotly.graph_objects as go


def _common_layout(title: str, x_title: str | None = None, y_title: str | None = None) -> dict:
    layout: dict = {
        "title": {"text": title, "x": 0.5},
        "template": "plotly_white",
        "margin": {"t": 50, "b": 80, "l": 80, "r": 40},
    }
    if x_title:
        layout["xaxis"] = {"title": {"text": x_title}}
    yaxis: dict = {"tickformat": ","}
    if y_title:
        yaxis["title"] = {"text": y_title}
    layout["yaxis"] = yaxis
    return layout


def _validate(df: pd.DataFrame, *cols: str) -> str | None:
    if df.empty:
        return "数据为空，无法生成图表"
    for col in cols:
        if col not in df.columns:
            return f"列 '{col}' 不存在"
    return None


def create_bar_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str = "",
) -> dict:
    err = _validate(df, x_col, y_col)
    if err:
        return {"error": err}

    fig = go.Figure()
    fig.add_trace(go.Bar(x=df[x_col], y=df[y_col], marker_color="#1677ff"))
    fig.update_layout(**_common_layout(title, x_col, y_col))
    return fig.to_dict()


def create_line_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str = "",
) -> dict:
    err = _validate(df, x_col, y_col)
    if err:
        return {"error": err}

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=df[x_col], y=df[y_col], mode="lines+markers", line={"color": "#1677ff"})
    )
    fig.update_layout(**_common_layout(title, x_col, y_col))
    return fig.to_dict()


def create_pie_chart(
    df: pd.DataFrame,
    label_col: str,
    value_col: str,
    title: str = "",
) -> dict:
    err = _validate(df, label_col, value_col)
    if err:
        return {"error": err}

    fig = go.Figure()
    fig.add_trace(go.Pie(labels=df[label_col], values=df[value_col]))
    fig.update_layout(
        title={"text": title, "x": 0.5},
        template="plotly_white",
        margin={"t": 50, "b": 40, "l": 40, "r": 40},
    )
    return fig.to_dict()


def create_scatter_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str = "",
) -> dict:
    err = _validate(df, x_col, y_col)
    if err:
        return {"error": err}

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=df[x_col], y=df[y_col], mode="markers", marker={"color": "#1677ff", "size": 8})
    )
    fig.update_layout(**_common_layout(title, x_col, y_col))
    return fig.to_dict()
