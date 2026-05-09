"""测试图表生成与推荐逻辑。"""

import pandas as pd
import pytest

from app.visualization.charts import (
    create_bar_chart,
    create_line_chart,
    create_pie_chart,
    create_scatter_chart,
)
from app.visualization.router import recommend_chart


# ── 图表生成 ────────────────────────────────────────

def _valid_plotly(obj: dict) -> bool:
    return "data" in obj and "layout" in obj


class TestCreateBarChart:
    def test_basic(self):
        df = pd.DataFrame({"a": ["x", "y", "z"], "b": [1, 2, 3]})
        r = create_bar_chart(df, "a", "b", "测试柱状图")
        assert _valid_plotly(r)

    def test_empty_df(self):
        df = pd.DataFrame({"a": pd.Series(dtype=str), "b": pd.Series(dtype=int)})
        r = create_bar_chart(df, "a", "b")
        assert "error" in r

    def test_missing_column(self):
        df = pd.DataFrame({"a": [1]})
        r = create_bar_chart(df, "a", "b")
        assert "error" in r


class TestCreateLineChart:
    def test_basic(self):
        df = pd.DataFrame({"t": pd.date_range("2026-01-01", periods=3), "v": [1, 2, 3]})
        r = create_line_chart(df, "t", "v", "趋势")
        assert _valid_plotly(r)

    def test_empty_df(self):
        df = pd.DataFrame({"t": pd.Series(dtype=str), "v": pd.Series(dtype=int)})
        r = create_line_chart(df, "t", "v")
        assert "error" in r


class TestCreatePieChart:
    def test_basic(self):
        df = pd.DataFrame({"label": ["A", "B", "C"], "val": [10, 20, 30]})
        r = create_pie_chart(df, "label", "val")
        assert _valid_plotly(r)

    def test_empty_df(self):
        df = pd.DataFrame({"label": pd.Series(dtype=str), "val": pd.Series(dtype=int)})
        r = create_pie_chart(df, "label", "val")
        assert "error" in r


class TestCreateScatterChart:
    def test_basic(self):
        df = pd.DataFrame({"x": [1, 2, 3], "y": [4, 5, 6]})
        r = create_scatter_chart(df, "x", "y")
        assert _valid_plotly(r)

    def test_empty_df(self):
        df = pd.DataFrame({"x": pd.Series(dtype=float), "y": pd.Series(dtype=float)})
        r = create_scatter_chart(df, "x", "y")
        assert "error" in r


# ── 图表推荐 ────────────────────────────────────────

class TestRecommendChart:
    def test_time_and_numeric_returns_line(self):
        df = pd.DataFrame({
            "date": pd.date_range("2026-01-01", periods=10),
            "sales": range(10),
        })
        r = recommend_chart(df)
        assert r["chart_type"] == "line"
        assert "plotly_json" in r

    def test_category_and_numeric_few_returns_pie(self):
        df = pd.DataFrame({"cat": ["A", "B", "C"], "val": [10, 20, 30]})
        r = recommend_chart(df)
        assert r["chart_type"] == "pie"

    def test_category_and_numeric_many_returns_bar(self):
        df = pd.DataFrame({"cat": [f"X{i}" for i in range(10)], "val": range(10)})
        r = recommend_chart(df)
        assert r["chart_type"] == "bar"

    def test_two_numeric_returns_scatter(self):
        df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        r = recommend_chart(df)
        assert r["chart_type"] == "scatter"

    def test_empty_df_returns_table(self):
        df = pd.DataFrame()
        r = recommend_chart(df)
        assert r["chart_type"] == "table"

    def test_id_column_not_treated_as_numeric(self):
        df = pd.DataFrame({"user_id": [1, 2, 3], "cat": ["A", "B", "C"], "val": [10, 20, 30]})
        r = recommend_chart(df)
        assert r["chart_type"] in ("pie", "bar")

    def test_only_numeric_returns_bar(self):
        df = pd.DataFrame({"val": [1, 2, 3]})
        r = recommend_chart(df)
        assert r["chart_type"] == "bar"

    def test_mixed_types_coerced(self):
        df = pd.DataFrame({"cat": pd.Series(["A", "B", "C"]), "num": pd.Series(["1", "2", "3"])})
        r = recommend_chart(df)
        assert r["chart_type"] in ("pie", "bar")
