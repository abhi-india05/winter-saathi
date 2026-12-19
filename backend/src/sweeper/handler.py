from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from common.database import DatabaseAdapter, get_database
from common.escalation import dispatch_alert
from common.ids import new_correlation_id, new_session_id
from common.logging_config import get_logger
from common.models import CheckInRecord, ElderProfile, RiskLevel
from common.notifications import NotificationAdapter, get_notification_adapter
from common.time_utils import (
    days_ago_utc_iso,
    parse_iso_utc,
    scheduled_datetimes_for_local_date,
    to_iso_utc,
    to_local_datetime,
    utc_now,
)

logger = get_logger("winter_saathi.sweeper")

GRACE_WINDOW_MINUTES = 60
END_OF_DAY_LOCAL_HOUR = 21


def evaluate_elder_missed_checkins(
    elder: ElderProfile,
    now: datetime,
    db: DatabaseAdapter,
    notifier: NotificationAdapter,
    correlation_id: str,
) -> dict[str, Any]:
    tz = elder.timezone or "Asia/Kolkata"
    local_now = to_local_datetime(now, tz)
    local_day = local_now.date()
    day_key = local_day.isoformat()

    scheduled_utc = scheduled_datetimes_for_local_date(
        local_day=local_day,
        checkin_times=elder.checkin_times,
        tz_name=tz,
        festive_mode=elder.festive_mode,
    )

    recent = db.list_checkins_range(
        elder_id=elder.elder_id,
        start_ts=days_ago_utc_iso(3, now=now),
        limit=50,
    )
    completed = [c for c in recent if c.status == "complete"]
    today_completed = [
        c for c in completed if to_local_datetime(parse_iso_utc(c.ts), tz).date() == local_day
    ]

    elapsed_slots = [s for s in scheduled_utc if now >= s + timedelta(minutes=GRACE_WINDOW_MINUTES)]
    if not elapsed_slots:
        return {"elder_id": elder.elder_id, "action": "none", "reason": "no_elapsed_slot"}

    latest_completed_ts = max((parse_iso_utc(c.ts) for c in completed), default=None)
    latest_elapsed_slot = elapsed_slots[-1]

    if latest_completed_ts is not None and latest_completed_ts >= latest_elapsed_slot - timedelta(minutes=30):
        return {"elder_id": elder.elder_id, "action": "cleared", "reason": "recent_completed_checkin"}

    slot_ts_iso = to_iso_utc(latest_elapsed_slot + timedelta(minutes=GRACE_WINDOW_MINUTES))
    existing_slot_miss = any(c.status == "missed" and c.ts == slot_ts_iso for c in recent)
    if not existing_slot_miss:
        miss_record = CheckInRecord(
            elder_id=elder.elder_id,
            ts=slot_ts_iso,
            session_id=new_session_id(),
            status="missed",
            risk_level="low",
            reasons=[f"No completed check-in within {GRACE_WINDOW_MINUTES} minutes of scheduled slot."],
            trace={"scheduled_slot_utc": to_iso_utc(latest_elapsed_slot), "local_date": day_key},
        )
        db.put_checkin(miss_record)
        recent.insert(0, miss_record)

    ordered = sorted(recent, key=lambda c: c.ts, reverse=True)
    consecutive_misses = 0
    for c in ordered:
        if c.status == "complete":
            break
        if c.status in {"missed", "abandoned"}:
            consecutive_misses += 1

    end_of_day_no_checkin = (local_now.hour >= END_OF_DAY_LOCAL_HOUR) and (len(today_completed) == 0)

    stage: str
    risk_level: RiskLevel
    force_gentle = False
    reasons: list[str]

    if consecutive_misses >= 3 or end_of_day_no_checkin:
        stage = "stage_3_high"
        risk_level = "high"
        reasons = [
            f"{elder.name} has missed {consecutive_misses} consecutive scheduled check-in(s)."
            if consecutive_misses >= 3
            else f"End-of-day check: {elder.name} has not completed any check-in on {day_key}."
        ]
    elif consecutive_misses == 2:
        stage = "stage_2_moderate"
        risk_level = "moderate"
        reasons = [f"{elder.name} has missed 2 consecutive scheduled check-ins."]
    else:
        stage = "stage_1_reminder"
        risk_level = "low"
        force_gentle = True
        reasons = [f"Gentle reminder: {elder.name} has not completed today's check-in yet ({day_key})."]

    idem_key = f"missed:{elder.elder_id}:{day_key}:{stage}"
    trace = {
        "profile_facts": {"name": elder.name, "city": elder.city, "timezone": tz, "festive_mode": elder.festive_mode},
        "missed_checkin_context": {
            "local_date": day_key,
            "consecutive_misses": consecutive_misses,
            "end_of_day_no_checkin": end_of_day_no_checkin,
            "stage": stage,
        },
        "safety_evaluation": {
            "model_risk": "low",
            "final_risk": risk_level,
            "rule_flags": [f"missed_checkin_{stage}"],
        },
    }

    alert = dispatch_alert(
        elder=elder,
        risk_level=risk_level,
        kind="missed_checkin",
        reasons=reasons,
        trace=trace,
        idempotency_key=idem_key,
        db=db,
        notifier=notifier,
        force_gentle_notice=force_gentle,
    )

    logger.info(
        "sweeper_evaluated_elder",
        correlation_id=correlation_id,
        elder_id=elder.elder_id,
        consecutive_misses=consecutive_misses,
        stage=stage,
        alert_id=alert.alert_id if alert else None,
    )
    return {
        "elder_id": elder.elder_id,
        "action": stage,
        "consecutive_misses": consecutive_misses,
        "risk_level": risk_level,
        "alert_id": alert.alert_id if alert else None,
    }


def run_sweeper(
    now: datetime | None = None,
    db: DatabaseAdapter | None = None,
    notifier: NotificationAdapter | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    ref_now = now or utc_now()
    database = db or get_database()
    notification_client = notifier or get_notification_adapter()
    corr = correlation_id or new_correlation_id()

    elders = database.list_all_elders()
    results = [
        evaluate_elder_missed_checkins(e, ref_now, database, notification_client, corr)
        for e in elders
    ]
    return {
        "evaluated_at": to_iso_utc(ref_now),
        "elders_checked": len(elders),
        "results": results,
    }


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    now_override = event.get("now_iso") if isinstance(event, dict) else None
    ref_now = parse_iso_utc(now_override) if isinstance(now_override, str) else utc_now()
    return run_sweeper(now=ref_now)
