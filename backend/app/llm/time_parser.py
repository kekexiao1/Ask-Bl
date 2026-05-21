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


# --- 最近 / 近 ---
_reg(r"(?:最近|近)(\d+)天", "recent_days")
_reg(r"(?:最近|近)(\d+)周", "recent_weeks")
_reg(r"(?:最近|近)(\d+)个月?", "recent_months")

# --- 年 ---
_reg(r"前年", "year_before_last")
_reg(r"去年(?!同期)", "last_year")
_reg(r"今年", "this_year")
_reg(r"(?:明年|下年)", "next_year")
_reg(r"(\d{4})年(\d{1,2})月份?", "year_month")
_reg(r"(\d{4})年第([一二三四1-4])季度", "year_quarter")

# --- 月 ---
_reg(r"上上个月", "month_before_last")
_reg(r"(?<!上)(?:上个|上)月", "last_month")
_reg(r"(?:这个|本|这)月", "this_month")
_reg(r"下个月?", "next_month")
_reg(r"(\d{1,2})月份?", "month_only")

# --- 周 ---
_reg(r"上上周", "week_before_last")
_reg(r"(?<!上)(?:上个|上)周", "last_week")
_reg(r"(?:这个|本|这)周", "this_week")
_reg(r"下周", "next_week")

# --- 天 ---
_reg(r"大前天", "three_days_ago")
_reg(r"(?<!大)前天", "day_before_yesterday")
_reg(r"(?<!昨)昨天", "yesterday")
_reg(r"今天", "today")

# --- 跨周期 ---
_reg(r"去年同期", "same_period_last_year")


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


def _compute(name: str, m: re.Match, today: date) -> TimeRange | None:
    if name == "recent_days":
        n = int(m.group(1))
        start = today - timedelta(days=n)
        end = today + timedelta(days=1)
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"最近{n}天")

    if name == "recent_weeks":
        n = int(m.group(1))
        start = today - timedelta(weeks=n)
        end = today + timedelta(days=1)
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"最近{n}周")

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
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"最近{n}个月")

    if name == "month_before_last":
        first_this = today.replace(day=1)
        first_last = first_this - timedelta(days=1)
        first_last = first_last.replace(day=1)
        first_before_last = first_last - timedelta(days=1)
        first_before_last = first_before_last.replace(day=1)
        return TimeRange(start_date=first_before_last.isoformat(), end_date=first_last.isoformat(), description=f"{first_before_last.year}年{first_before_last.month}月")

    if name == "last_month":
        first_this = today.replace(day=1)
        first_last = first_this - timedelta(days=1)
        first_last = first_last.replace(day=1)
        return TimeRange(start_date=first_last.isoformat(), end_date=first_this.isoformat(), description=f"{first_last.year}年{first_last.month}月")

    if name == "next_month":
        first_this = today.replace(day=1)
        first_next = first_this + timedelta(days=32)
        first_next = first_next.replace(day=1)
        second_next = first_next + timedelta(days=32)
        second_next = second_next.replace(day=1)
        return TimeRange(start_date=first_next.isoformat(), end_date=second_next.isoformat(), description=f"{first_next.year}年{first_next.month}月")

    if name == "this_month":
        first = today.replace(day=1)
        end = today + timedelta(days=1)
        return TimeRange(start_date=first.isoformat(), end_date=end.isoformat(), description=f"{today.year}年{today.month}月")

    if name == "year_before_last":
        start = today.replace(year=today.year - 2, month=1, day=1)
        end = today.replace(year=today.year - 1, month=1, day=1)
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"{today.year - 2}年")

    if name == "last_year":
        start = today.replace(year=today.year - 1, month=1, day=1)
        end = today.replace(year=today.year, month=1, day=1)
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"{today.year - 1}年")

    if name == "next_year":
        start = today.replace(year=today.year + 1, month=1, day=1)
        end = today.replace(year=today.year + 2, month=1, day=1)
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"{today.year + 1}年")

    if name == "this_year":
        start = today.replace(month=1, day=1)
        end = today + timedelta(days=1)
        return TimeRange(start_date=start.isoformat(), end_date=end.isoformat(), description=f"{today.year}年")

    if name == "year_month":
        y, mo = int(m.group(1)), int(m.group(2))
        end_month = mo + 1
        end_year = y
        if end_month > 12:
            end_month = 1
            end_year += 1
        return TimeRange(start_date=f"{y:04d}-{mo:02d}-01", end_date=f"{end_year:04d}-{end_month:02d}-01", description=f"{y}年{mo}月")

    if name == "month_only":
        mo = int(m.group(1))
        y = today.year
        end_month = mo + 1
        end_year = y
        if end_month > 12:
            end_month = 1
            end_year += 1
        return TimeRange(start_date=f"{y:04d}-{mo:02d}-01", end_date=f"{end_year:04d}-{end_month:02d}-01", description=f"{y}年{mo}月")

    if name == "year_quarter":
        y = int(m.group(1))
        q = _cn_to_int(m.group(2))
        start_month = (q - 1) * 3 + 1
        end_month = start_month + 3
        end_year = y
        if end_month > 12:
            end_month = 1
            end_year += 1
        return TimeRange(start_date=f"{y:04d}-{start_month:02d}-01", end_date=f"{end_year:04d}-{end_month:02d}-01", description=f"{y}年第{q}季度")

    if name == "week_before_last":
        monday = today - timedelta(days=today.weekday())
        last_monday = monday - timedelta(days=14)
        return TimeRange(
            start_date=last_monday.isoformat(),
            end_date=(last_monday + timedelta(days=7)).isoformat(),
            description=f"上上周",
        )

    if name == "last_week":
        monday = today - timedelta(days=today.weekday())
        last_monday = monday - timedelta(days=7)
        return TimeRange(start_date=last_monday.isoformat(), end_date=monday.isoformat(), description=f"上周")

    if name == "next_week":
        monday = today - timedelta(days=today.weekday())
        next_monday = monday + timedelta(days=7)
        following_monday = next_monday + timedelta(days=7)
        return TimeRange(start_date=next_monday.isoformat(), end_date=following_monday.isoformat(), description=f"下周")

    if name == "this_week":
        monday = today - timedelta(days=today.weekday())
        end = today + timedelta(days=1)
        return TimeRange(start_date=monday.isoformat(), end_date=end.isoformat(), description=f"本周")

    if name == "three_days_ago":
        d = today - timedelta(days=3)
        return TimeRange(start_date=d.isoformat(), end_date=(d + timedelta(days=1)).isoformat(), description=d.isoformat())

    if name == "day_before_yesterday":
        d = today - timedelta(days=2)
        return TimeRange(start_date=d.isoformat(), end_date=(d + timedelta(days=1)).isoformat(), description=d.isoformat())

    if name == "yesterday":
        y = today - timedelta(days=1)
        return TimeRange(start_date=y.isoformat(), end_date=today.isoformat(), description=y.isoformat())

    if name == "today":
        end = today + timedelta(days=1)
        return TimeRange(start_date=today.isoformat(), end_date=end.isoformat(), description=today.isoformat())

    if name == "same_period_last_year":
        start = today.replace(year=today.year - 1)
        end = today.replace(year=today.year - 1) + timedelta(days=1)
        return TimeRange(
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            description=f"去年同期",
        )

    return None


def parse_time_range(query: str) -> TimeRange | None:
    today = _today()
    ranges: list[TimeRange] = []

    for pattern, name in _PATTERNS:
        for m in pattern.finditer(query):
            _LOG.debug("matched: name=%s pattern=%r at pos=%d", name, pattern.pattern, m.start())
            r = _compute(name, m, today)
            if r:
                ranges.append(r)

    if not ranges:
        return None

    if len(ranges) == 1:
        return ranges[0]

    descs = list(dict.fromkeys(r.description for r in ranges))
    merged = TimeRange(
        start_date=min(r.start_date for r in ranges),
        end_date=max(r.end_date for r in ranges),
        description="、".join(descs),
    )
    return merged


def strip_time_phrases(query: str) -> str:
    """移除用户问题中已被 time_parser 匹配的时间短语，防止 LLM 二次推算。"""
    result = query
    for pattern, _name in _PATTERNS:
        result = pattern.sub("", result)
    # 清理残留空白
    result = re.sub(r"\s+", " ", result).strip()
    return result


def replace_date_placeholders(sql: str, time_range: TimeRange) -> str:
    if "{start_date}" not in sql and "{end_date}" not in sql:
        return sql
    return sql.replace("{start_date}", f"'{time_range.start_date}'").replace(
        "{end_date}", f"'{time_range.end_date}'"
    )
