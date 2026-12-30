# -*- coding: utf-8 -*-
"""Time helpers. All persisted timestamps are UTC ISO strings ending in Z."""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

CN_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")


def parse_time(value, *, assume_cn: bool = True) -> datetime:
    """Accept datetime or ISO string; naive values are interpreted as China time."""
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None and assume_cn:
        dt = dt.replace(tzinfo=CN_TZ)
    return dt


def utc_iso(dt: datetime | None = None) -> str:
    if dt is None:
        dt = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CN_TZ)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def previous_slot(now: datetime) -> datetime:
    """Most recent daily slot boundary (09:30 or 17:30 Asia/Shanghai)."""
    t = now.astimezone(CN_TZ)
    today = t.date()
    if t.timetz().replace(tzinfo=None) < time(9, 30):
        day = today - timedelta(days=1)
        return datetime(day.year, day.month, day.day, 17, 30, tzinfo=CN_TZ)
    if t.timetz().replace(tzinfo=None) < time(17, 30):
        return datetime(today.year, today.month, today.day, 9, 30, tzinfo=CN_TZ)
    return datetime(today.year, today.month, today.day, 17, 30, tzinfo=CN_TZ)


def slot_label(slot: datetime) -> str:
    return slot.astimezone(CN_TZ).strftime("%Y-%m-%d %H:%M")
