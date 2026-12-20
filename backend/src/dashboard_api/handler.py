from __future__ import annotations

import re
from typing import Any

from common.auth import authenticate_family, ensure_elder_ownership
from common.database import get_database
from common.errors import (
    AppError,
    NotFoundError,
    ValidationError,
    error_response,
    json_response,
)
from common.ids import new_correlation_id
from common.logging_config import get_logger
from common.time_utils import days_ago_utc_iso, utc_now_iso
from common.trends import compute_trends
from common.weather import get_weather_adapter

logger = get_logger("winter_saathi.dashboard_api")


def _parse_int_param(qs: dict[str, Any], name: str, default: int, minimum: int, maximum: int) -> int:
    raw = qs.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise ValidationError(f"Query parameter '{name}' must be an integer.") from exc
    return min(maximum, max(minimum, value))


def _extract_method_and_path(event: dict[str, Any]) -> tuple[str, str]:
    http = (event.get("requestContext") or {}).get("http") or {}
    method = str(http.get("method") or event.get("httpMethod") or "GET").upper()
    path = str(http.get("path") or event.get("rawPath") or event.get("path") or "")
    return method, path


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    correlation_id = headers.get("x-correlation-id") or new_correlation_id()
    origin = headers.get("origin")
    method, path = _extract_method_and_path(event)

    if method == "OPTIONS":
        return json_response(200, {"preflight": True}, correlation_id=correlation_id, origin=origin)

    try:
        principal = authenticate_family(event)
        db = get_database()
        clean_path = path.rstrip("/")

        ack_match = re.search(r"/alerts/([^/]+)/ack$", clean_path)
        if method == "POST" and ack_match:
            alert_id = ack_match.group(1).strip()
            alert = db.get_alert_by_id(alert_id)
            if alert is None:
                raise NotFoundError("Alert not found.")
            elder = db.get_elder(alert.elder_id)
            if elder is None:
                raise NotFoundError("Associated elder profile not found.")
            ensure_elder_ownership(principal, elder)
            now = utc_now_iso()
            updated = alert.model_copy(
                update={
                    "status": "acknowledged",
                    "acknowledged_by": principal.email or principal.user_id,
                    "acknowledged_at": now,
                }
            )
            db.update_alert(updated)
            logger.info("alert_acknowledged", correlation_id=correlation_id, elder_id=elder.elder_id, alert_id=alert_id)
            return json_response(200, updated.model_dump(), correlation_id=correlation_id, origin=origin)

        elder_match = re.search(r"/elders/([^/]+)/(checkins|trends|alerts|memories)$", clean_path)
        if not elder_match or method != "GET":
            raise NotFoundError("Dashboard route not found.")

        elder_id, resource = elder_match.group(1).strip(), elder_match.group(2)
        elder = db.get_elder(elder_id)
        if elder is None:
            raise NotFoundError("Elder profile not found.")
        ensure_elder_ownership(principal, elder)

        qs = event.get("queryStringParameters") or {}

        if resource == "checkins":
            days = _parse_int_param(qs, "days", default=14, minimum=1, maximum=90)
            start_ts = days_ago_utc_iso(days)
            records = db.list_checkins_range(elder_id=elder_id, start_ts=start_ts, limit=100)
            return json_response(
                200,
                {"elder_id": elder_id, "days": days, "checkins": [r.model_dump() for r in records]},
                correlation_id=correlation_id,
                origin=origin,
            )

        if resource == "trends":
            start_ts = days_ago_utc_iso(21)
            records = db.list_checkins_range(elder_id=elder_id, start_ts=start_ts, limit=120)
            trends = compute_trends(elder=elder, checkins=records)
            weather = get_weather_adapter().get_weather(elder.city, elder.lat, elder.lon)
            return json_response(
                200,
                {"elder_id": elder_id, "trends": trends.model_dump(), "weather": weather.model_dump()},
                correlation_id=correlation_id,
                origin=origin,
            )

        if resource == "alerts":
            limit = _parse_int_param(qs, "limit", default=50, minimum=1, maximum=100)
            alerts = db.list_alerts(elder_id=elder_id, limit=limit)
            return json_response(
                200,
                {"elder_id": elder_id, "alerts": [a.model_dump() for a in alerts]},
                correlation_id=correlation_id,
                origin=origin,
            )

        if resource == "memories":
            limit = _parse_int_param(qs, "limit", default=20, minimum=1, maximum=60)
            memories = db.list_memories(elder_id=elder_id, limit=limit)
            return json_response(
                200,
                {"elder_id": elder_id, "memories": [m.public_dict() for m in memories]},
                correlation_id=correlation_id,
                origin=origin,
            )

        raise NotFoundError("Dashboard resource not found.")
    except AppError as err:
        logger.warning("dashboard_api_app_error", correlation_id=correlation_id, code=err.error_code, status=err.status_code)
        return error_response(err, correlation_id=correlation_id, origin=origin)
    except Exception as exc:
        logger.error("dashboard_api_unhandled_error", correlation_id=correlation_id, error_type=type(exc).__name__)
        return error_response(
            AppError("An unexpected error occurred in the dashboard service."),
            correlation_id=correlation_id,
            origin=origin,
        )
