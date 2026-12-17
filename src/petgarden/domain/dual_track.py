"""双轨数值（P1）：成长值只涨不跌 + 本周表现周一翻篇。

- 成长值：正向表扬累积，每日上限 5，阶段阈值 0/15/35/60/90；减分永不扣成长。
- 本周表现：本周（周一 00:00 起，Asia/Shanghai）全部事件 delta 之和，
  可正可负，只在教师视图出现，大屏不展示数值与排名。
- 宠物状态文案与大屏状态解耦：减分不产生 sad（sad 仅教师私有视图）。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

LOCAL_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")
GROWTH_THRESHOLDS: list[int] = [0, 15, 35, 60, 90]
DAILY_GROWTH_CAP = 5
MAX_GROWTH = 90


def level_from_growth(growth: int) -> int:
    level = 1
    for idx, threshold in enumerate(GROWTH_THRESHOLDS, start=1):
        if growth >= threshold:
            level = idx
    return level


def growth_gain(delta: int, gained_today: int, growth: int) -> int:
    """本次事件实际增加的成长值：减分 0；正向受每日上限与满级封顶。"""
    if delta <= 0:
        return 0
    room_today = max(0, DAILY_GROWTH_CAP - gained_today)
    room_total = max(0, MAX_GROWTH - growth)
    return max(0, min(delta, room_today, room_total))


def _local_now(now_utc: datetime | None = None) -> datetime:
    return (now_utc or datetime.now(UTC)).astimezone(LOCAL_TZ)


def day_bounds_utc(now_utc: datetime | None = None) -> tuple[str, str]:
    """今天（本地）起止时刻，转 UTC ISO 字符串（与 created_at 同格式）。"""
    local = _local_now(now_utc)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return start.astimezone(UTC).strftime(fmt), end.astimezone(UTC).strftime(fmt)


def week_start_utc(now_utc: datetime | None = None) -> str:
    """本周一 00:00（本地）转 UTC ISO 字符串。"""
    local = _local_now(now_utc)
    monday = (local - timedelta(days=local.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return monday.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def pet_state(*, is_present: bool, today_positive: bool, is_new: bool) -> str:
    """大屏基础状态：缺席睡觉、今日被表扬开心、新伙伴好奇、其余平静。
    永不返回 sad——难过只出现在教师私有视图。"""
    if not is_present:
        return "sleepy"
    if today_positive:
        return "happy"
    if is_new:
        return "curious"
    return "idle"


STATE_WORDS = {
    "idle": "平静",
    "curious": "好奇",
    "happy": "活力满满",
    "sleepy": "休息中",
    "sad": "有点累",
}


def local_today(now_utc: datetime | None = None):
    """本地（Asia/Shanghai）今天的 date。"""
    return _local_now(now_utc).date()


def week_monday(now_utc: datetime | None = None):
    """本周一的本地 date。"""
    today = local_today(now_utc)
    return today - timedelta(days=today.weekday())


def week_bounds_utc(monday) -> tuple[str, str]:
    """给定周一 date，返回该周 [周一00:00, 下周一00:00) 的 UTC ISO 串。"""
    from datetime import datetime as _dt

    start = _dt(monday.year, monday.month, monday.day, tzinfo=LOCAL_TZ)
    end = start + timedelta(days=7)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return start.astimezone(UTC).strftime(fmt), end.astimezone(UTC).strftime(fmt)


def _parse_utc(value: str) -> datetime:
    """解析历史/当前时间戳：兼容 ISO Z、带偏移与旧版 SQLite 'YYYY-MM-DD HH:MM:SS'。"""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                dt = datetime.strptime(value.strip(), fmt)
                break
            except ValueError:
                continue
        else:
            raise
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def local_date_of(created_at_utc: str):
    """UTC 时间戳 -> 本地 date（事件按本地日封顶/分布统计用）。"""
    dt = _parse_utc(created_at_utc)
    return dt.astimezone(LOCAL_TZ).date()


def growth_from_legacy_score(score: int | None) -> int:
    """旧 0-100 积分 -> 新成长值 0-90，保留旧等级边界（20/40/60/80）。

    旧 L5（>=80）映射到成长 90，保证已达标毕业换宠的学生仍可换宠。
    """
    value = max(0, min(100, int(score or 0)))
    if value >= 80:
        return 90
    if value >= 60:
        return 60 + round((value - 60) * 29 / 19)
    if value >= 40:
        return 35 + round((value - 40) * 24 / 19)
    if value >= 20:
        return 15 + (value - 20)
    return round(value * 14 / 19)
