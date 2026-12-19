from __future__ import annotations

import re
from typing import Any

from common.auth import authenticate_family, ensure_elder_ownership, generate_elder_token
from common.config import get_settings
from common.database import get_database
from common.errors import AppError, NotFoundError, ValidationError, error_response, json_response
from common.ids import new_correlation_id, new_elder_id, new_medicine_id
from common.logging_config import get_logger
from common.models import ElderCreateRequest, ElderProfile, ElderUpdateRequest, Medicine
from common.time_utils import utc_now_iso
from common.validation import parse_json_body, validate_model
from common.weather import resolve_city_coordinates

logger = get_logger("winter_saathi.profile_api")


def _extract_method_and_path(event: dict[str, Any]) -> tuple[str, str]:
    http = (event.get("requestContext") or {}).get("http") or {}
    method = str(http.get("method") or event.get("httpMethod") or "GET").upper()
    path = str(http.get("path") or event.get("rawPath") or event.get("path") or "")
    return method, path


def _extract_elder_id(event: dict[str, Any], path: str) -> str | None:
    params = event.get("pathParameters") or {}
    if isinstance(params, dict) and params.get("id"):
        return str(params["id"]).strip()
    m = re.search(r"/elders/([^/]+)", path)
    return m.group(1).strip() if m else None


def _normalize_medicines(meds: list[Medicine]) -> list[Medicine]:
    out: list[Medicine] = []
    for med in meds:
        med_id = med.med_id.strip() or new_medicine_id()
        out.append(med.model_copy(update={"med_id": med_id}))
    return out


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

        if method == "POST" and clean_path.endswith("/elders"):
            req = validate_model(ElderCreateRequest, parse_json_body(event))
            lat, lon, resolved_tz = resolve_city_coordinates(req.city, fallback_tz=req.timezone)
            now = utc_now_iso()
            elder = ElderProfile(
                elder_id=new_elder_id(),
                owner_user_id=principal.user_id,
                name=req.name.strip(),
                age=req.age,
                language=req.language,
                city=req.city.strip(),
                lat=lat,
                lon=lon,
                timezone=req.timezone or resolved_tz,
                conditions=[c.strip() for c in req.conditions if c.strip()],
                medicines=_normalize_medicines(req.medicines),
                allergies=[a.strip() for a in req.allergies if a.strip()],
                contacts=sorted(req.contacts, key=lambda c: c.priority),
                consent=req.consent,
                checkin_times=req.checkin_times,
                festive_mode=req.festive_mode,
                created_at=now,
                updated_at=now,
            )
            db.put_elder(elder)
            logger.info("elder_created", correlation_id=correlation_id, elder_id=elder.elder_id, city=elder.city)
            return json_response(201, elder.public_dict(), correlation_id=correlation_id, origin=origin)

        if method == "GET" and clean_path.endswith("/elders"):
            elders = db.list_elders_by_owner(principal.user_id)
            summaries: list[dict[str, Any]] = []
            for e in elders:
                recent = db.get_recent_checkins(e.elder_id, limit=1)
                alerts = db.list_alerts(e.elder_id, limit=5)
                unacked = [a for a in alerts if a.status != "acknowledged"]
                latest = recent[0] if recent else None
                item = e.public_dict()
                item["latest_checkin"] = (
                    {
                        "ts": latest.ts,
                        "status": latest.status,
                        "risk_level": latest.risk_level,
                        "reasons": latest.reasons,
                    }
                    if latest
                    else None
                )
                item["unacknowledged_alert_count"] = len(unacked)
                item["recent_alerts"] = [a.model_dump() for a in alerts[:3]]
                summaries.append(item)
            return json_response(200, {"elders": summaries}, correlation_id=correlation_id, origin=origin)

        elder_id = _extract_elder_id(event, clean_path)
        if not elder_id:
            raise NotFoundError("Elder route not found.")

        elder_row = db.get_elder(elder_id)
        if elder_row is None:
            raise NotFoundError("Elder profile not found.")
        ensure_elder_ownership(principal, elder_row)

        if method == "POST" and clean_path.endswith("/elder-link/revoke"):
            updated = elder_row.model_copy(
                update={"elder_token_hash": None, "token_expires_at": None, "updated_at": utc_now_iso()}
            )
            db.put_elder(updated)
            logger.info("elder_link_revoked", correlation_id=correlation_id, elder_id=elder_id)
            return json_response(
                200,
                {"elder_id": elder_id, "revoked": True, "updated_at": updated.updated_at},
                correlation_id=correlation_id,
                origin=origin,
            )

        if method == "POST" and clean_path.endswith("/elder-link"):
            raw_token, token_hash, expires_at = generate_elder_token()
            updated = elder_row.model_copy(
                update={
                    "elder_token_hash": token_hash,
                    "token_expires_at": expires_at,
                    "updated_at": utc_now_iso(),
                }
            )
            db.put_elder(updated)
            settings = get_settings()
            relative_path = f"/elder/{elder_id}?token={raw_token}"
            full_url = f"{settings.frontend_base_url.rstrip('/')}{relative_path}"
            logger.info("elder_link_generated", correlation_id=correlation_id, elder_id=elder_id, expires_at=expires_at)
            return json_response(
                200,
                {
                    "elder_id": elder_id,
                    "url": full_url,
                    "relative_path": relative_path,
                    "expires_at": expires_at,
                    "notice": "Save or scan this link now. The raw token is not stored on the server and cannot be shown again.",
                },
                correlation_id=correlation_id,
                origin=origin,
            )

        if method == "GET" and clean_path.endswith(f"/elders/{elder_id}"):
            return json_response(200, elder_row.public_dict(), correlation_id=correlation_id, origin=origin)

        if method == "PUT" and clean_path.endswith(f"/elders/{elder_id}"):
            update_req = validate_model(ElderUpdateRequest, parse_json_body(event))
            updates: dict[str, Any] = {"updated_at": utc_now_iso()}
            data = update_req.model_dump(exclude_none=True)
            if "city" in data and data["city"].strip().lower() != elder_row.city.lower():
                lat, lon, resolved_tz = resolve_city_coordinates(
                    data["city"], fallback_tz=data.get("timezone") or elder_row.timezone
                )
                updates["lat"] = lat
                updates["lon"] = lon
                if "timezone" not in data:
                    updates["timezone"] = resolved_tz
            if "medicines" in data and update_req.medicines is not None:
                data["medicines"] = _normalize_medicines(update_req.medicines)
            if "contacts" in data and update_req.contacts is not None:
                data["contacts"] = sorted(update_req.contacts, key=lambda c: c.priority)
            if "conditions" in data and update_req.conditions is not None:
                data["conditions"] = [c.strip() for c in update_req.conditions if c.strip()]
            if "allergies" in data and update_req.allergies is not None:
                data["allergies"] = [a.strip() for a in update_req.allergies if a.strip()]
            if "consent" in data and update_req.consent is not None and not update_req.consent.given:
                raise ValidationError("Consent cannot be unset to false on an active profile.")
            updates.update(data)
            updated = elder_row.model_copy(update=updates)
            db.put_elder(updated)
            logger.info("elder_updated", correlation_id=correlation_id, elder_id=elder_id)
            return json_response(200, updated.public_dict(), correlation_id=correlation_id, origin=origin)

        raise NotFoundError("Profile route not found.")
    except AppError as err:
        logger.warning("profile_api_app_error", correlation_id=correlation_id, code=err.error_code, status=err.status_code)
        return error_response(err, correlation_id=correlation_id, origin=origin)
    except Exception as exc:
        logger.error("profile_api_unhandled_error", correlation_id=correlation_id, error_type=type(exc).__name__)
        return error_response(
            AppError("An unexpected error occurred in the profile service."),
            correlation_id=correlation_id,
            origin=origin,
        )
