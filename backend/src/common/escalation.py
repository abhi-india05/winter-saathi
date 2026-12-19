from __future__ import annotations

from typing import Any

from common.config import get_settings
from common.database import DatabaseAdapter, get_database
from common.ids import new_alert_id
from common.models import (
    AlertKind,
    AlertRecipient,
    AlertRecord,
    ElderProfile,
    RiskLevel,
)
from common.notifications import NotificationAdapter, get_notification_adapter
from common.time_utils import utc_now_iso


def select_recipients(elder: ElderProfile, risk_level: RiskLevel) -> list[AlertRecipient]:
    if risk_level == "low":
        return []
    family_contacts = sorted(
        [c for c in elder.contacts if c.role == "family"], key=lambda c: c.priority
    )
    volunteer_contacts = sorted(
        [c for c in elder.contacts if c.role == "volunteer"], key=lambda c: c.priority
    )

    if risk_level == "moderate":
        chosen = family_contacts[:1] if family_contacts else elder.contacts[:1]
    elif risk_level == "high":
        chosen = family_contacts if family_contacts else elder.contacts
    else:
        chosen = family_contacts + volunteer_contacts

    return [
        AlertRecipient(name=c.name, channel="email", address=c.email, role=c.role)
        for c in chosen
    ]


def build_alert_message(
    elder: ElderProfile,
    risk_level: RiskLevel,
    reasons: list[str],
    dashboard_url: str,
) -> tuple[str, str]:
    subject = f"[Winter Saathi - {risk_level.upper()}] Wellbeing alert for {elder.name}"
    reason_lines = "\n".join(f"- {r}" for r in (reasons or ["Concerning wellbeing signal detected."]))
    emergency_note = (
        "\nIMPORTANT: The elder was instructed to call 112 (India emergency services). "
        "Winter Saathi does NOT automatically dial 112; please check on them immediately.\n"
        if risk_level == "critical"
        else ""
    )
    body = (
        f"Winter Saathi Wellbeing Alert\n"
        f"Elder: {elder.name} (Age {elder.age}, {elder.city})\n"
        f"Risk Level: {risk_level.upper()}\n\n"
        f"Why this alert fired:\n{reason_lines}\n"
        f"{emergency_note}\n"
        f"Review full details and acknowledge in the family dashboard:\n{dashboard_url}\n"
    )
    return subject, body


def find_existing_alert_by_idempotency(
    elder_id: str,
    idempotency_key: str,
    db: DatabaseAdapter,
) -> AlertRecord | None:
    for existing in db.list_alerts(elder_id=elder_id, limit=30):
        if existing.idempotency_key == idempotency_key:
            return existing
    return None


def dispatch_alert(
    elder: ElderProfile,
    risk_level: RiskLevel,
    kind: AlertKind,
    reasons: list[str],
    trace: dict[str, Any],
    idempotency_key: str,
    db: DatabaseAdapter | None = None,
    notifier: NotificationAdapter | None = None,
    force_gentle_notice: bool = False,
) -> AlertRecord | None:
    if risk_level == "low" and not force_gentle_notice:
        return None

    database = db or get_database()
    existing = find_existing_alert_by_idempotency(elder.elder_id, idempotency_key, database)
    if existing is not None:
        return existing

    settings = get_settings()
    notification_client = notifier or get_notification_adapter()

    recipients = (
        select_recipients(elder, "moderate")
        if force_gentle_notice and risk_level == "low"
        else select_recipients(elder, risk_level)
    )
    dashboard_url = f"{settings.frontend_base_url.rstrip('/')}/family/elder/{elder.elder_id}"
    subject, message = build_alert_message(elder, risk_level, reasons, dashboard_url)

    alert_id = new_alert_id()
    now_iso = utc_now_iso()

    pub_result = notification_client.publish_alert(
        subject=subject,
        message=message,
        risk_level=risk_level,
        recipients=recipients,
    )

    alert_trace = dict(trace)
    alert_trace["notification_attempt"] = {
        "channel": "sns_email",
        "attempts": pub_result.attempts,
        "publication_status": pub_result.publication_status,
        "accepted_by_sns": pub_result.accepted,
        "delivery_note": (
            "Accepted by SNS topic for fan-out; email inbox delivery depends on subscriber confirmation."
            if pub_result.accepted
            else (pub_result.error or "SNS publication failed.")
        ),
    }

    record = AlertRecord(
        elder_id=elder.elder_id,
        ts=now_iso,
        alert_id=alert_id,
        risk_level=risk_level,
        kind=kind,
        recipients=recipients,
        message=message,
        reasons=reasons,
        trace=alert_trace,
        status="sent" if pub_result.accepted else "failed",
        publication_status=pub_result.publication_status,
        sns_message_id=pub_result.sns_message_id,
        idempotency_key=idempotency_key,
    )
    database.put_alert(record)
    return record
