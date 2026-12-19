from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from common.aws_clients import get_boto_client
from common.config import get_settings
from common.models import AlertRecipient, RiskLevel


@dataclass(frozen=True)
class NotificationResult:
    accepted: bool
    publication_status: str
    sns_message_id: str | None = None
    attempts: int = 1
    error: str | None = None


class NotificationAdapter(Protocol):
    def publish_alert(
        self,
        subject: str,
        message: str,
        risk_level: RiskLevel,
        recipients: list[AlertRecipient],
    ) -> NotificationResult: ...


class SNSNotificationAdapter:
    def publish_alert(
        self,
        subject: str,
        message: str,
        risk_level: RiskLevel,
        recipients: list[AlertRecipient],
    ) -> NotificationResult:
        settings = get_settings()
        if not settings.alert_topic_arn:
            return NotificationResult(
                accepted=False,
                publication_status="failed",
                attempts=1,
                error="ALERT_TOPIC_ARN is not configured.",
            )
        sns = get_boto_client("sns", settings.aws_region)
        last_error: str | None = None
        for attempt in (1, 2):
            try:
                resp = sns.publish(
                    TopicArn=settings.alert_topic_arn,
                    Subject=subject[:100],
                    Message=message,
                    MessageAttributes={
                        "risk_level": {"DataType": "String", "StringValue": risk_level},
                        "recipient_count": {
                            "DataType": "Number",
                            "StringValue": str(len(recipients)),
                        },
                    },
                )
                return NotificationResult(
                    accepted=True,
                    publication_status="published_to_sns",
                    sns_message_id=str(resp.get("MessageId", "")),
                    attempts=attempt,
                )
            except Exception as exc:
                last_error = str(exc)

        return NotificationResult(
            accepted=False,
            publication_status="failed",
            attempts=2,
            error=f"SNS publish failed after 2 attempts: {last_error}",
        )


class LocalMockNotificationAdapter:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.sent_messages: list[dict[str, object]] = []
        self.attempt_count = 0

    def publish_alert(
        self,
        subject: str,
        message: str,
        risk_level: RiskLevel,
        recipients: list[AlertRecipient],
    ) -> NotificationResult:
        for attempt in (1, 2):
            self.attempt_count += 1
            if not self.should_fail:
                msg_id = f"mock-sns-{len(self.sent_messages) + 1:04d}"
                self.sent_messages.append({
                    "subject": subject,
                    "message": message,
                    "risk_level": risk_level,
                    "recipients": [r.model_dump() for r in recipients],
                    "sns_message_id": msg_id,
                })
                return NotificationResult(
                    accepted=True,
                    publication_status="published_mock",
                    sns_message_id=msg_id,
                    attempts=attempt,
                )
        return NotificationResult(
            accepted=False,
            publication_status="failed",
            attempts=2,
            error="Simulated SNS publish failure after retry.",
        )


_NOTIFICATION_ADAPTER: NotificationAdapter | None = None


def get_notification_adapter() -> NotificationAdapter:
    global _NOTIFICATION_ADAPTER
    if _NOTIFICATION_ADAPTER is None:
        settings = get_settings()
        _NOTIFICATION_ADAPTER = (
            LocalMockNotificationAdapter() if settings.is_mock else SNSNotificationAdapter()
        )
    return _NOTIFICATION_ADAPTER


def set_notification_adapter_override(adapter: NotificationAdapter | None) -> None:
    global _NOTIFICATION_ADAPTER
    _NOTIFICATION_ADAPTER = adapter
