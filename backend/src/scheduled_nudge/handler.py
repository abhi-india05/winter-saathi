from __future__ import annotations

from datetime import datetime
from typing import Any

from common.database import DatabaseAdapter, get_database
from common.escalation import select_recipients
from common.ids import new_correlation_id
from common.logging_config import get_logger
from common.notifications import NotificationAdapter, get_notification_adapter
from common.time_utils import (
    effective_checkin_times,
    parse_iso_utc,
    to_iso_utc,
    to_local_datetime,
    utc_now,
)

logger = get_logger("winter_saathi.scheduled_nudge")


def run_scheduled_nudge(
    now: datetime | None = None,
    db: DatabaseAdapter | None = None,
    notifier: NotificationAdapter | None = None,
) -> dict[str, Any]:
    ref_now = now or utc_now()
    database = db or get_database()
    notification_client = notifier or get_notification_adapter()
    correlation_id = new_correlation_id()

    elders = database.list_all_elders()
    nudged: list[dict[str, Any]] = []

    for elder in elders:
        tz = elder.timezone or "Asia/Kolkata"
        local_now = to_local_datetime(ref_now, tz)
        local_day = local_now.date()
        slots = effective_checkin_times(elder.checkin_times, festive_mode=elder.festive_mode)

        due_slot: str | None = None
        current_minutes = local_now.hour * 60 + local_now.minute
        for slot in slots:
            h, m = map(int, slot.split(":"))
            slot_minutes = h * 60 + m
            # Half-open [0, 30) window after the slot avoids duplicate nudges
            # on the 30-minute EventBridge schedule and handles midnight wrap.
            delta_minutes = (current_minutes - slot_minutes) % 1440
            if 0 <= delta_minutes < 30:
                due_slot = slot
                break

        if due_slot is None:
            continue

        recent = database.get_recent_checkins(elder.elder_id, limit=3)
        already_done = any(
            c.status == "complete"
            and to_local_datetime(parse_iso_utc(c.ts), tz).date() == local_day
            for c in recent
        )
        if already_done:
            continue

        recipients = select_recipients(elder, "moderate")
        subject = f"[Winter Saathi] Daily check-in due for {elder.name}"
        message = (
            f"Reminder: {elder.name}'s scheduled Winter Saathi check-in ({due_slot} {tz}) is due."
            + (" Festive travel mode is active." if elder.festive_mode else "")
        )
        pub = notification_client.publish_alert(
            subject=subject,
            message=message,
            risk_level="low",
            recipients=recipients,
        )
        logger.info(
            "scheduled_nudge_sent",
            correlation_id=correlation_id,
            elder_id=elder.elder_id,
            slot=due_slot,
            accepted=pub.accepted,
        )
        nudged.append({
            "elder_id": elder.elder_id,
            "slot": due_slot,
            "publication_status": pub.publication_status,
        })

    return {
        "executed_at": to_iso_utc(ref_now),
        "elders_checked": len(elders),
        "nudges_sent": len(nudged),
        "details": nudged,
    }


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    now_override = event.get("now_iso") if isinstance(event, dict) else None
    ref_now = parse_iso_utc(now_override) if isinstance(now_override, str) else utc_now()
    return run_scheduled_nudge(now=ref_now)
