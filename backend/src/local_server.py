from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from common.auth import create_dev_mock_token, hash_password, verify_password
from common.config import get_settings
from common.database import LocalSQLiteDatabaseAdapter, get_database
from common.errors import AppError, ValidationError, error_response, json_response
from common.ids import generate_ulid, new_correlation_id
from common.time_utils import to_iso_utc, utc_now
from dashboard_api.handler import lambda_handler as dashboard_handler
from orchestrator.handler import lambda_handler as orchestrator_handler
from profile_api.handler import lambda_handler as profile_handler
from scheduled_nudge.handler import lambda_handler as nudge_handler
from sweeper.handler import lambda_handler as sweeper_handler


def dispatch_http_event(method: str, path: str, headers: dict[str, str], query: dict[str, str], body: str) -> dict[str, Any]:
    clean_path = path.rstrip("/") or "/"
    origin = {k.lower(): v for k, v in headers.items()}.get("origin")
    corr_id = {k.lower(): v for k, v in headers.items()}.get("x-correlation-id") or new_correlation_id()

    if clean_path == "/health" and method == "GET":
        settings = get_settings()
        return json_response(
            200,
            {
                "status": "healthy",
                "service": "winter-saathi-api",
                "aws_mode": settings.aws_mode,
                "app_env": settings.app_env,
            },
            correlation_id=corr_id,
            origin=origin,
        )

    if clean_path == "/auth/signup" and method == "POST":
        settings = get_settings()
        if not settings.is_mock:
            return error_response(
                ValidationError("Local signup is disabled in AWS mode. Register with Amazon Cognito."),
                correlation_id=corr_id,
                origin=origin,
            )
        try:
            payload = json.loads(body or "{}")
        except json.JSONDecodeError:
            return error_response(ValidationError("Invalid JSON body."), correlation_id=corr_id, origin=origin)
        name = str(payload.get("name", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        password = str(payload.get("password", ""))
        if len(name) < 2:
            return error_response(ValidationError("Full name must be at least 2 characters."), correlation_id=corr_id, origin=origin)
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            return error_response(ValidationError("Enter a valid email address."), correlation_id=corr_id, origin=origin)
        if len(password) < 6:
            return error_response(ValidationError("Password must be at least 6 characters."), correlation_id=corr_id, origin=origin)
        db = get_database()
        if not isinstance(db, LocalSQLiteDatabaseAdapter):
            return error_response(ValidationError("Local user store unavailable."), correlation_id=corr_id, origin=origin)
        try:
            created_user = db.create_user(
                user_id=f"usr_{generate_ulid()}",
                email=email,
                name=name,
                password_hash=hash_password(password),
                created_at=to_iso_utc(utc_now()),
            )
        except AppError as exc:
            return error_response(exc, correlation_id=corr_id, origin=origin)
        token = create_dev_mock_token(user_id=created_user["user_id"], email=created_user["email"])
        return json_response(
            201,
            {
                "access_token": token,
                "user": created_user,
            },
            correlation_id=corr_id,
            origin=origin,
        )

    if clean_path in {"/auth/login", "/auth/mock-login"} and method == "POST":
        settings = get_settings()
        if not settings.is_mock:
            return error_response(
                ValidationError("Local login is disabled in AWS mode. Authenticate with Amazon Cognito."),
                correlation_id=corr_id,
                origin=origin,
            )
        try:
            payload = json.loads(body or "{}")
        except json.JSONDecodeError:
            return error_response(ValidationError("Invalid JSON body."), correlation_id=corr_id, origin=origin)
        email = str(payload.get("email", "")).strip().lower()
        password = str(payload.get("password", ""))
        db = get_database()
        if not isinstance(db, LocalSQLiteDatabaseAdapter):
            return error_response(ValidationError("Local user store unavailable."), correlation_id=corr_id, origin=origin)
        user_record = db.get_user_by_email(email)
        if not user_record or not verify_password(password, user_record["password_hash"]):
            return error_response(
                ValidationError("Invalid email or password.", status_code=401, error_code="INVALID_CREDENTIALS"),
                correlation_id=corr_id,
                origin=origin,
            )
        token = create_dev_mock_token(user_id=user_record["user_id"], email=user_record["email"])
        return json_response(
            200,
            {
                "access_token": token,
                "user": {"user_id": user_record["user_id"], "email": user_record["email"], "name": user_record["name"]},
            },
            correlation_id=corr_id,
            origin=origin,
        )

    if clean_path == "/internal/sweeper/run" and method == "POST" and get_settings().is_mock:
        payload = json.loads(body) if body.strip() else {}
        res = sweeper_handler(payload, None)
        return json_response(200, res, correlation_id=corr_id, origin=origin)

    if clean_path == "/internal/nudge/run" and method == "POST" and get_settings().is_mock:
        payload = json.loads(body) if body.strip() else {}
        res = nudge_handler(payload, None)
        return json_response(200, res, correlation_id=corr_id, origin=origin)

    event: dict[str, Any] = {
        "version": "2.0",
        "rawPath": clean_path,
        "headers": headers,
        "queryStringParameters": query,
        "body": body,
        "requestContext": {"http": {"method": method, "path": clean_path}},
    }

    if clean_path in {"/checkins/turn", "/checkins/abandon", "/elder/session"}:
        return orchestrator_handler(event, None)

    if re.match(r"^/alerts/[^/]+/ack$", clean_path) or re.match(
        r"^/elders/[^/]+/(checkins|trends|alerts|memories)$", clean_path
    ):
        return dashboard_handler(event, None)

    if clean_path == "/elders" or re.match(r"^/elders/[^/]+(/elder-link(/revoke)?)?$", clean_path):
        return profile_handler(event, None)

    return json_response(404, {"error": "Route not found"}, correlation_id=corr_id, origin=origin)


class WinterSaathiHTTPHandler(BaseHTTPRequestHandler):
    def _handle(self, method: str) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        query = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length).decode("utf-8") if length > 0 else ""
        hdrs = {k: v for k, v in self.headers.items()}

        resp = dispatch_http_event(method, parsed.path, hdrs, query, body)
        self.send_response(int(resp.get("statusCode", 500)))
        for k, v in (resp.get("headers") or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(str(resp.get("body", "")).encode("utf-8"))

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def do_OPTIONS(self) -> None:
        self._handle("OPTIONS")

    def log_message(self, format: str, *args: Any) -> None:
        return


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), WinterSaathiHTTPHandler)


if __name__ == "__main__":
    os.environ.setdefault("AWS_MODE", "mock")
    host = os.getenv("LOCAL_API_HOST", "127.0.0.1")
    port = int(os.getenv("LOCAL_API_PORT", "8000"))
    server = create_server(host=host, port=port)
    print(f"Winter Saathi local API listening on http://{host}:{port} (AWS_MODE={get_settings().aws_mode})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
