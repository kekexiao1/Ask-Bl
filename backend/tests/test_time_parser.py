"""测试时间解析器。"""

from datetime import date, timedelta

from app.llm.time_parser import parse_time_range, strip_time_phrases

TODAY = date.today()


class TestParseTimeRange:
    def test_最近n天(self):
        r = parse_time_range("查询最近7天的销售额")
        assert r is not None
        assert r.start_date == (TODAY - timedelta(days=7)).isoformat()
        assert r.description == "最近7天"

    def test_最近n周(self):
        r = parse_time_range("最近2周的数据")
        assert r is not None
        assert r.start_date == (TODAY - timedelta(weeks=2)).isoformat()

    def test_最近n个月(self):
        r = parse_time_range("最近3个月的用户")
        assert r is not None

    def test_上个月(self):
        r = parse_time_range("查询上个月的数据")
        assert r is not None
        # description 是格式化日期，如 "2026年4月"
        assert "年" in r.description
        assert "月" in r.description

    def test_本月(self):
        r = parse_time_range("本月销售额")
        assert r is not None
        assert r.description == f"{TODAY.year}年{TODAY.month}月"

    def test_今年(self):
        r = parse_time_range("今年的总利润")
        assert r is not None
        assert r.description == f"{TODAY.year}年"

    def test_昨天(self):
        r = parse_time_range("昨天的活跃用户数")
        assert r is not None

    def test_今天(self):
        r = parse_time_range("今天的订单")
        assert r is not None

    def test_本周(self):
        r = parse_time_range("本周的流量")
        assert r is not None

    def test_上周(self):
        r = parse_time_range("上周的流量")
        assert r is not None

    def test_上上周(self):
        r = parse_time_range("上上周的流量")
        assert r is not None
        monday = TODAY - timedelta(days=TODAY.weekday())
        last_monday = monday - timedelta(days=14)
        assert r.start_date == last_monday.isoformat()
        assert r.end_date == (last_monday + timedelta(days=7)).isoformat()

    def test_time_range_fields_are_strings(self):
        r = parse_time_range("上上周的流量")
        assert r is not None
        assert isinstance(r.start_date, str)
        assert isinstance(r.end_date, str)

    def test_去年(self):
        r = parse_time_range("去年同比")
        assert r is not None
        assert r.description == f"{TODAY.year - 1}年"

    def test_绝对年月(self):
        r = parse_time_range("2026年3月的数据")
        assert r is not None
        assert r.start_date == "2026-03-01"
        assert r.end_date == "2026-04-01"

    def test_季度(self):
        r = parse_time_range("2026年第一季度")
        assert r is not None
        assert r.start_date == "2026-01-01"
        assert r.end_date == "2026-04-01"

    def test_无时间语义(self):
        r = parse_time_range("查询所有用户")
        assert r is None

    def test_纯文本无日期(self):
        r = parse_time_range("你好，请问有什么帮助")
        assert r is None


class TestStripTimePhrases:
    def test_strip_最近n天(self):
        result = strip_time_phrases("查询最近7天的销售额")
        assert "最近7天" not in result
        assert "销售额" in result

    def test_strip_上个月(self):
        result = strip_time_phrases("上个月的订单数据")
        assert "上个月" not in result

    def test_strip_本月(self):
        result = strip_time_phrases("本月销售额")
        assert "本月" not in result

    def test_no_time_phrase(self):
        result = strip_time_phrases("查询所有用户")
        assert result == "查询所有用户"
