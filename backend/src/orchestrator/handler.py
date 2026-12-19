from __future__ import annotations

from typing import Any

from common.auth import extract_elder_token_from_event, verify_elder_token
from common.database import get_database
from common.errors import AppError, NotFoundError, ValidationError, error_response, json_response
from common.ids import new_correlation_id
from common.logging_config import get_logger
from common.models import CheckInAbandonRequest, CheckInTurnRequest
from common.validation import parse_json_body, validate_model
from orchestrator.service import abandon_checkin, process_checkin_turn

logger = get_logger("winter_saathi.orchestrator.handler")


def _extract_method_and_path(event: dict[str, Any]) -> tuple[str, str]:
    http = (event.get("requestContext") or {}).get("http") or {}
    method = str(http.get("method") or event.get("httpMethod") or "POST").upper()
    path = str(http.get("path") or event.get("rawPath") or event.get("path") or "")
    return method, path


def _extract_origin(event: dict[str, Any]) -> str | None:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    return headers.get("origin")


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    correlation_id = headers.get("x-correlation-id") or new_correlation_id()
    origin = _extract_origin(event)
    method, path = _extract_method_and_path(event)

    if method == "OPTIONS":
        return json_response(200, {"preflight": True}, correlation_id=correlation_id, origin=origin)

    try:
        db = get_database()
        raw_token = extract_elder_token_from_event(event)

        if method == "GET" and path.rstrip("/").endswith("/elder/session"):
            qs = event.get("queryStringParameters") or {}
            elder_id = str(qs.get("elder_id") or "").strip()
            if not elder_id:
                raise ValidationError("elder_id query parameter is required.")
            elder = db.get_elder(elder_id)
            if elder is None:
                raise NotFoundError("Elder profile not found.")
            verify_elder_token(raw_token, elder)
            primary = sorted(elder.contacts, key=lambda c: c.priority)[0] if elder.contacts else None
            return json_response(
                200,
                {
                    "elder_id": elder.elder_id,
                    "name": elder.name,
                    "language": elder.language,
                    "city": elder.city,
                    "medicines": [
                        {"name": m.name, "time": m.time, "purpose": m.purpose}
                        for m in elder.medicines
                    ],
                    "primary_contact_name": primary.name if primary else "Family",
                    "festive_mode": elder.festive_mode,
                },
                correlation_id=correlation_id,
                origin=origin,
            )

        body = parse_json_body(event)

        if method == "POST" and path.rstrip("/").endswith("/checkins/abandon"):
            abandon_req = validate_model(CheckInAbandonRequest, body)
            elder = db.get_elder(abandon_req.elder_id)
            if elder is None:
                raise NotFoundError("Elder profile not found.")
            verify_elder_token(raw_token, elder)
            result = abandon_checkin(abandon_req, elder=elder, correlation_id=correlation_id, db=db)
            return json_response(200, result, correlation_id=correlation_id, origin=origin)

        if method == "POST" and path.rstrip("/").endswith("/checkins/turn"):
            turn_req = validate_model(CheckInTurnRequest, body)
            elder = db.get_elder(turn_req.elder_id)
            if elder is None:
                raise NotFoundError("Elder profile not found.")
            verify_elder_token(raw_token, elder)
            resp = process_checkin_turn(turn_req, elder=elder, correlation_id=correlation_id, db=db)
            return json_response(200, resp.model_dump(), correlation_id=correlation_id, origin=origin)

        raise NotFoundError("Route not found.")
    except AppError as err:
        logger.warning(
            "orchestrator_app_error",
            correlation_id=correlation_id,
            code=err.error_code,
            status=err.status_code,
        )
        return error_response(err, correlation_id=correlation_id, origin=origin)
    except Exception as exc:
        logger.error(
            "orchestrator_unhandled_error",
            correlation_id=correlation_id,
            error_type=type(exc).__name__,
        )
        return error_response(
            AppError("An unexpected error occurred while processing the check-in."),
            correlation_id=correlation_id,
            origin=origin,
        )
