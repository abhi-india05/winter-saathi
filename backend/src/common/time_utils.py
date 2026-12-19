from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_now_iso() -> str:
    return to_iso_utc(utc_now())


def to_iso_utc(dt: datetime) -> str:
    dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    return dt.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_utc(ts: str) -> datetime:
    cleaned = ts.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def safe_zoneinfo(tz_name: str | None) -> ZoneInfo:
    if tz_name:
        try:
            return ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            pass
    return ZoneInfo("Asia/Kolkata")


def to_local_datetime(dt: datetime, tz_name: str) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(safe_zoneinfo(tz_name))


def to_local_date(ts_or_dt: str | datetime, tz_name: str) -> date:
    dt = parse_iso_utc(ts_or_dt) if isinstance(ts_or_dt, str) else ts_or_dt
    return to_local_datetime(dt, tz_name).date()


def effective_checkin_times(checkin_times: list[str], festive_mode: bool) -> list[str]:
    normalized: set[str] = set()
    for t in checkin_times or ["09:00"]:
        parts = t.strip().split(":")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            h, m = int(parts[0]), int(parts[1])
            if 0 <= h <= 23 and 0 <= m <= 59:
                normalized.add(f"{h:02d}:{m:02d}")
    if not normalized:
        normalized.add("09:00")
    if festive_mode:
        for extra in ("09:00", "14:00", "19:30"):
            if len(normalized) >= 3:
                break
            if extra not in normalized:
                normalized.add(extra)
    return sorted(normalized)


def scheduled_datetimes_for_local_date(
    local_day: date, checkin_times: list[str], tz_name: str, festive_mode: bool = False
) -> list[datetime]:
    tz = safe_zoneinfo(tz_name)
    slots = effective_checkin_times(checkin_times, festive_mode=festive_mode)
    result: list[datetime] = []
    for slot in slots:
        hour, minute = map(int, slot.split(":"))
        local_dt = datetime(local_day.year, local_day.month, local_day.day, hour, minute, tzinfo=tz)
        result.append(local_dt.astimezone(UTC))
    return result


def days_ago_utc_iso(days: int, now: datetime | None = None) -> str:
    base = now or utc_now()
    return to_iso_utc(base - timedelta(days=days))
