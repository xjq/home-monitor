from __future__ import annotations

from datetime import datetime, timedelta, timezone

BEIJING = timezone(timedelta(hours=8))


def now_beijing() -> datetime:
    return datetime.now(BEIJING)


def unix_seconds(dt: datetime) -> int:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BEIJING)
    return int(dt.timestamp())


def day_start_unix(date_str: str) -> int:
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=BEIJING)
    return unix_seconds(dt)


def month_start_unix(month_str: str) -> int:
    dt = datetime.strptime(month_str + "-01", "%Y-%m-%d").replace(tzinfo=BEIJING)
    return unix_seconds(dt)


def parse_beijing_date(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:19] if fmt != "%Y-%m-%d" else text[:10], fmt).replace(
                tzinfo=BEIJING
            )
        except ValueError:
            continue
    return None
