import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta

_LOG = logging.getLogger("askbi.time")

_CHINESE_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
    "十一": 11, "十二": 12,
}
_PATTERNS: list[tuple[re.Pattern, str]] = []


def _p(pattern: str) -> re.Pattern:
    return re.compile(pattern)


def _reg(pattern: str, name: str) -> None:
    _PATTERNS.append((re.compile(pattern), name))


_reg(r"最近(\d+)天", "recent_days")
_reg(r"最近(\d+)周", "recent_weeks")
_reg(r"最近(\d+)个月", "recent_months")
_reg(r"上个月", "last_month")
_reg(r"本月", "this_month")
_reg(r"去年", "last_year")
_reg(r"今年", "this_year")
_reg(r"(\d{4})年(\d{1,2})月份?", "year_month")
_reg(r"(\d{1,2})月份?", "month_only")
_reg(r"(\d{4})年第([一二三四1-4])季度", "year_quarter")
_reg(r"上一周", "last_week")
_reg(r"上周", "last_week")
_reg(r"本周", "this_week")
_reg(r"昨天", "yesterday")
_reg(r"今天", "today")


@dataclass
class TimeRange:
    start_date: str
    end_date: str
    description: str = ""


def _cn_to_int(s: str) -> int:
    s = s.strip()
    if s.isdigit():
        return int(s)
    return _CHINESE_NUM.get(s, 0)


def _today() -> date:
    return date.today()


def parse_time_range(query: str) -> TimeRange | None:
    today = _today()

    for pattern, name in _PATTERNS:
        m = pattern.search(query)
        if not m:
            continue
        _LOG.debug("matched: name=%s pattern=%r", name, pattern.pattern)

        if name == "recent_days":
            n = int(m.group(1))
            start = today - timedelta(days=n)
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=start.isoformat(),
                end_date=end.isoformat(),
                description=f"最近{n}天",
            )

        if name == "recent_weeks":
            n = int(m.group(1))
            start = today - timedelta(weeks=n)
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=start.isoformat(),
                end_date=end.isoformat(),
                description=f"最近{n}周",
            )

        if name == "recent_months":
            n = int(m.group(1))
            month = today.month - n
            year = today.year
            while month <= 0:
                month += 12
                year -= 1
            try:
                start = today.replace(year=year, month=month, day=today.day)
            except ValueError:
                start = today.replace(year=year, month=month, day=1)
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=start.isoformat(),
                end_date=end.isoformat(),
                description=f"最近{n}个月",
            )

        if name == "last_month":
            first_this = today.replace(day=1)
            first_last = first_this - timedelta(days=1)
            first_last = first_last.replace(day=1)
            return TimeRange(
                start_date=first_last.isoformat(),
                end_date=first_this.isoformat(),
                description=f"{first_last.year}年{first_last.month}月",
            )

        if name == "this_month":
            first = today.replace(day=1)
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=first.isoformat(),
                end_date=end.isoformat(),
                description=f"{today.year}年{today.month}月",
            )

        if name == "last_year":
            start = today.replace(year=today.year - 1, month=1, day=1)
            end = today.replace(year=today.year, month=1, day=1)
            return TimeRange(
                start_date=start.isoformat(),
                end_date=end.isoformat(),
                description=f"{today.year - 1}年",
            )

        if name == "this_year":
            start = today.replace(month=1, day=1)
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=start.isoformat(),
                end_date=end.isoformat(),
                description=f"{today.year}年",
            )

        if name == "year_month":
            y, m = int(m.group(1)), int(m.group(2))
            end_month = m + 1
            end_year = y
            if end_month > 12:
                end_month = 1
                end_year += 1
            return TimeRange(
                start_date=f"{y:04d}-{m:02d}-01",
                end_date=f"{end_year:04d}-{end_month:02d}-01",
                description=f"{y}年{m}月",
            )

        if name == "month_only":
            m = int(m.group(1))
            y = today.year
            end_month = m + 1
            end_year = y
            if end_month > 12:
                end_month = 1
                end_year += 1
            return TimeRange(
                start_date=f"{y:04d}-{m:02d}-01",
                end_date=f"{end_year:04d}-{end_month:02d}-01",
                description=f"{y}年{m}月",
            )

        if name == "year_quarter":
            y = int(m.group(1))
            q = _cn_to_int(m.group(2))
            start_month = (q - 1) * 3 + 1
            end_month = start_month + 3
            end_year = y
            if end_month > 12:
                end_month = 1
                end_year += 1
            return TimeRange(
                start_date=f"{y:04d}-{start_month:02d}-01",
                end_date=f"{end_year:04d}-{end_month:02d}-01",
                description=f"{y}年第{q}季度",
            )

        if name == "last_week":
            monday = today - timedelta(days=today.weekday())
            last_monday = monday - timedelta(days=7)
            return TimeRange(
                start_date=last_monday.isoformat(),
                end_date=monday.isoformat(),
                description=f"上周（{last_monday} ~ {monday - timedelta(days=1)}）",
            )

        if name == "this_week":
            monday = today - timedelta(days=today.weekday())
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=monday.isoformat(),
                end_date=end.isoformat(),
                description=f"本周（{monday} ~ {today}）",
            )

        if name == "yesterday":
            y = today - timedelta(days=1)
            return TimeRange(
                start_date=y.isoformat(),
                end_date=today.isoformat(),
                description=y.isoformat(),
            )

        if name == "today":
            end = today + timedelta(days=1)
            return TimeRange(
                start_date=today.isoformat(),
                end_date=end.isoformat(),
                description=today.isoformat(),
            )

    return None


def replace_date_placeholders(sql: str, time_range: TimeRange) -> str:
    if "{start_date}" not in sql and "{end_date}" not in sql:
        return sql
    return sql.replace("{start_date}", f"'{time_range.start_date}'").replace(
        "{end_date}", f"'{time_range.end_date}'"
    )
