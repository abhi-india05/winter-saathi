from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from common.models import CheckInRecord, ElderProfile, TrendStats
from common.time_utils import to_iso_utc, to_local_date, utc_now


def _extract_symptoms(checkin: CheckInRecord) -> list[str]:
    extracted = checkin.extracted or {}
    symptoms = extracted.get("symptoms") or []
    names: list[str] = []
    for item in symptoms:
        if isinstance(item, dict) and item.get("name"):
            names.append(str(item["name"]).strip().lower())
    return names


def _all_due_medicines_taken(checkin: CheckInRecord, elder: ElderProfile) -> bool:
    extracted = checkin.extracted or {}
    meds = extracted.get("medicines") or []
    if not elder.medicines:
        return True
    scheduled_meds = [
        m.name.strip().lower()
        for m in elder.medicines
        if "as needed" not in m.time.lower() and "prn" not in m.time.lower()
    ]
    if not scheduled_meds:
        scheduled_meds = [m.name.strip().lower() for m in elder.medicines]

    status_by_name: dict[str, str] = {}
    for entry in meds:
        if isinstance(entry, dict) and entry.get("name"):
            status_by_name[str(entry["name"]).strip().lower()] = str(
                entry.get("status", "unknown")
            ).lower()

    if any(st == "missed" for st in status_by_name.values()):
        return False

    for req_name in scheduled_meds:
        matched = status_by_name.get(req_name)
        if matched is None:
            for k, v in status_by_name.items():
                if req_name in k or k in req_name:
                    matched = v
                    break
        if matched != "taken":
            return False
    return True


def compute_trends(
    elder: ElderProfile,
    checkins: list[CheckInRecord],
    now: datetime | None = None,
) -> TrendStats:
    ref_now = now or utc_now()
    tz = elder.timezone or "Asia/Kolkata"
    today_local: date = to_local_date(ref_now, tz)

    ordered = sorted(checkins, key=lambda c: c.ts, reverse=True)
    completed = [c for c in ordered if c.status == "complete"]

    by_day: dict[date, list[CheckInRecord]] = {}
    for c in completed:
        day = to_local_date(c.ts, tz)
        by_day.setdefault(day, []).append(c)

    streak = 0
    if today_local in by_day:
        cursor = today_local
    elif (today_local - timedelta(days=1)) in by_day:
        cursor = today_local - timedelta(days=1)
    else:
        cursor = None

    while cursor is not None and cursor in by_day:
        day_records = by_day[cursor]
        if all(_all_due_medicines_taken(r, elder) for r in day_records):
            streak += 1
            cursor = cursor - timedelta(days=1)
        else:
            break

    last_7_start = today_local - timedelta(days=6)
    prev_7_start = today_local - timedelta(days=13)
    prev_7_end = today_local - timedelta(days=7)

    symptoms_last_7 = 0
    symptoms_prev_7 = 0
    prior_14d_symptom_set: set[str] = set()
    recent_symptom_set: set[str] = set()

    for c in completed:
        day = to_local_date(c.ts, tz)
        syms = _extract_symptoms(c)
        if last_7_start <= day <= today_local:
            symptoms_last_7 += len(syms)
        elif prev_7_start <= day <= prev_7_end:
            symptoms_prev_7 += len(syms)

        if (today_local - timedelta(days=14)) <= day < today_local:
            prior_14d_symptom_set.update(syms)
        if day == today_local:
            recent_symptom_set.update(syms)

    if not recent_symptom_set and completed:
        latest = completed[0]
        latest_day = to_local_date(latest.ts, tz)
        recent_symptom_set.update(_extract_symptoms(latest))
        prior_14d_symptom_set = set()
        for c in completed[1:]:
            d = to_local_date(c.ts, tz)
            if (latest_day - timedelta(days=14)) <= d < latest_day:
                prior_14d_symptom_set.update(_extract_symptoms(c))

    new_symptoms_14d = sorted(recent_symptom_set - prior_14d_symptom_set)

    last_3_delays: list[float] = []
    prev_4_delays: list[float] = []
    for c in completed:
        if c.response_delay_sec is None:
            continue
        day = to_local_date(c.ts, tz)
        if (today_local - timedelta(days=2)) <= day <= today_local:
            last_3_delays.append(float(c.response_delay_sec))
        elif (today_local - timedelta(days=6)) <= day <= (today_local - timedelta(days=3)):
            prev_4_delays.append(float(c.response_delay_sec))

    avg_last_3 = round(sum(last_3_delays) / len(last_3_delays), 2) if last_3_delays else None
    avg_prev_4 = round(sum(prev_4_delays) / len(prev_4_delays), 2) if prev_4_delays else None
    delay_trend: Literal["increasing", "stable", "decreasing", "insufficient_data"]
    if avg_last_3 is None or avg_prev_4 is None:
        delay_trend = "insufficient_data"
    elif avg_last_3 > avg_prev_4 + 1.5:
        delay_trend = "increasing"
    elif avg_last_3 < avg_prev_4 - 1.5:
        delay_trend = "decreasing"
    else:
        delay_trend = "stable"

    moods_last_7: list[str] = []
    moods_prev_7: list[str] = []
    for c in completed:
        day = to_local_date(c.ts, tz)
        mood = str((c.extracted or {}).get("mood", "ok")).lower()
        if last_7_start <= day <= today_local:
            moods_last_7.append(mood)
        elif prev_7_start <= day <= prev_7_end:
            moods_prev_7.append(mood)

    low_share_7d = (
        round(sum(1 for m in moods_last_7 if m == "low") / len(moods_last_7), 2)
        if moods_last_7
        else 0.0
    )
    if not moods_last_7:
        mood_trend: Literal["declining", "stable", "improving", "insufficient_data"] = "insufficient_data"
    elif low_share_7d >= 0.4 or (
        moods_prev_7
        and low_share_7d > (sum(1 for m in moods_prev_7 if m == "low") / len(moods_prev_7)) + 0.15
    ):
        mood_trend = "declining"
    elif moods_prev_7 and low_share_7d + 0.15 < (
        sum(1 for m in moods_prev_7 if m == "low") / len(moods_prev_7)
    ):
        mood_trend = "improving"
    else:
        mood_trend = "stable"

    missed_7d = sum(
        1
        for c in ordered
        if c.status in {"missed", "abandoned"} and last_7_start <= to_local_date(c.ts, tz) <= today_local
    )
    consecutive_missed = 0
    for c in ordered:
        if c.status in {"missed", "abandoned"}:
            consecutive_missed += 1
        elif c.status == "complete":
            break

    return TrendStats(
        adherence_streak=streak,
        symptom_count_last_7d=symptoms_last_7,
        symptom_count_prev_7d=symptoms_prev_7,
        symptom_delta_7d=symptoms_last_7 - symptoms_prev_7,
        new_symptoms_14d=new_symptoms_14d,
        response_delay_last_3d_avg=avg_last_3,
        response_delay_prev_4d_avg=avg_prev_4,
        response_delay_trend=delay_trend,
        mood_low_share_7d=low_share_7d,
        mood_trend=mood_trend,
        missed_checkins_7d=missed_7d,
        consecutive_missed_checkins=consecutive_missed,
        computed_at=to_iso_utc(ref_now),
    )
