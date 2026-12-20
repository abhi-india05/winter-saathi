from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from common.config import get_settings
from common.errors import ForbiddenError, UnauthorizedError
from common.models import ElderProfile
from common.time_utils import parse_iso_utc, to_iso_utc, utc_now


@dataclass(frozen=True)
class FamilyPrincipal:
    user_id: str
    email: str
    is_mock: bool = False


def generate_elder_token() -> tuple[str, str, str]:
    settings = get_settings()
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_elder_token(raw_token)
    expires_at = to_iso_utc(utc_now() + timedelta(days=settings.elder_token_ttl_days))
    return raw_token, token_hash, expires_at


def hash_elder_token(raw_token: str) -> str:
    settings = get_settings()
    digest = hmac.new(
        settings.elder_token_pepper.encode("utf-8"),
        raw_token.strip().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"sha256:{digest}"


def verify_elder_token(raw_token: str | None, elder: ElderProfile) -> None:
    if not raw_token or not raw_token.strip():
        raise UnauthorizedError("Missing elder access token.")
    if not elder.elder_token_hash or not elder.token_expires_at:
        raise UnauthorizedError("Elder access link has been revoked or not generated.")
    try:
        expires_dt = parse_iso_utc(elder.token_expires_at)
    except ValueError as exc:
        raise UnauthorizedError("Elder access link expiry is invalid.") from exc
    if utc_now() >= expires_dt:
        raise UnauthorizedError("Elder access link has expired. Ask your family for a new link.")

    candidate_hash = hash_elder_token(raw_token)
    if not hmac.compare_digest(candidate_hash, elder.elder_token_hash):
        raise UnauthorizedError("Invalid elder access token.")


def extract_elder_token_from_event(event: dict[str, Any]) -> str | None:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    if "x-elder-token" in headers and headers["x-elder-token"].strip():
        return headers["x-elder-token"].strip()
    qs = event.get("queryStringParameters") or {}
    if isinstance(qs, dict) and qs.get("token"):
        return str(qs["token"]).strip()
    return None


def _decode_jwt_payload_unverified(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise UnauthorizedError("Malformed bearer token.")
    payload_b64 = parts[1]
    padding = "=" * (-len(payload_b64) % 4)
    try:
        raw = base64.urlsafe_b64decode(payload_b64 + padding)
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise UnauthorizedError("Unable to decode authentication token.") from exc
    if not isinstance(data, dict):
        raise UnauthorizedError("Invalid authentication token claims.")
    return data


def create_dev_mock_token(user_id: str, email: str, expires_in_sec: int = 86400) -> str:
    settings = get_settings()
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "HS256", "typ": "DEV_MOCK_JWT"}).encode("utf-8")
    ).rstrip(b"=").decode("ascii")
    exp = int(utc_now().timestamp()) + expires_in_sec
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": user_id, "email": email, "exp": exp, "dev_mock": True}).encode("utf-8")
    ).rstrip(b"=").decode("ascii")
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = base64.urlsafe_b64encode(
        hmac.new(settings.elder_token_pepper.encode("utf-8"), signing_input, hashlib.sha256).digest()
    ).rstrip(b"=").decode("ascii")
    return f"{header}.{payload}.{sig}"


def verify_dev_mock_token(token: str) -> FamilyPrincipal:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise UnauthorizedError("Malformed development token.")
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = base64.urlsafe_b64encode(
        hmac.new(settings.elder_token_pepper.encode("utf-8"), signing_input, hashlib.sha256).digest()
    ).rstrip(b"=").decode("ascii")
    if not hmac.compare_digest(expected_sig, parts[2]):
        raise UnauthorizedError("Invalid development token signature.")
    claims = _decode_jwt_payload_unverified(token)
    if not claims.get("dev_mock"):
        raise UnauthorizedError("Token is not a valid development mock token.")
    exp = int(claims.get("exp", 0))
    if int(utc_now().timestamp()) >= exp:
        raise UnauthorizedError("Session expired. Please log in again.")
    sub = str(claims.get("sub", "")).strip()
    email = str(claims.get("email", "")).strip()
    if not sub:
        raise UnauthorizedError("Missing subject in development token.")
    return FamilyPrincipal(user_id=sub, email=email, is_mock=True)


def authenticate_family(event: dict[str, Any]) -> FamilyPrincipal:
    settings = get_settings()
    rc = event.get("requestContext") or {}
    authorizer = rc.get("authorizer") or {}
    jwt_block = authorizer.get("jwt") or {}
    claims = jwt_block.get("claims") or authorizer.get("claims")

    if isinstance(claims, dict) and claims.get("sub"):
        return FamilyPrincipal(
            user_id=str(claims["sub"]),
            email=str(claims.get("email") or claims.get("cognito:username") or ""),
            is_mock=False,
        )

    if not settings.is_mock:
        raise UnauthorizedError("Authentication required via Cognito JWT.")

    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    auth_header = headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        raise UnauthorizedError("Missing Bearer token.")
    raw_token = auth_header.split(" ", 1)[1].strip()
    return verify_dev_mock_token(raw_token)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${salt}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    _, salt, expected_hex = parts
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(derived, expected_hex)


def ensure_elder_ownership(principal: FamilyPrincipal, elder: ElderProfile) -> None:
    if elder.owner_user_id != principal.user_id:
        raise ForbiddenError("You do not have permission to access this elder profile.")
