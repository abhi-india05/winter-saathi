from __future__ import annotations

import json
from typing import Any

from common.config import get_settings


class AppError(Exception):
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        error_code: str | None = None,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details


class ValidationError(AppError):
    status_code = 400
    error_code = "VALIDATION_ERROR"


class UnauthorizedError(AppError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    error_code = "CONFLICT"


class PayloadTooLargeError(AppError):
    status_code = 413
    error_code = "PAYLOAD_TOO_LARGE"


class RateLimitError(AppError):
    status_code = 429
    error_code = "RATE_LIMITED"


class ExternalServiceError(AppError):
    status_code = 502
    error_code = "EXTERNAL_SERVICE_ERROR"


def security_headers(origin: str | None = None, correlation_id: str | None = None) -> dict[str, str]:
    settings = get_settings()
    allowed = settings.allowed_origin
    cors_origin = allowed
    if origin and origin == allowed:
        cors_origin = origin
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Access-Control-Allow-Origin": cors_origin,
        "Access-Control-Allow-Headers": "Authorization,Content-Type,X-Elder-Token,X-Correlation-Id",
        "Access-Control-Allow-Methods": "GET,POST,PUT,OPTIONS",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Cache-Control": "no-store",
    }
    if correlation_id:
        headers["X-Correlation-Id"] = correlation_id
    return headers


def json_response(
    status_code: int,
    data: Any,
    correlation_id: str | None = None,
    origin: str | None = None,
) -> dict[str, Any]:
    body = {
        "ok": 200 <= status_code < 300,
        "data": data,
        "correlation_id": correlation_id,
    }
    return {
        "statusCode": status_code,
        "headers": security_headers(origin=origin, correlation_id=correlation_id),
        "body": json.dumps(body, default=str, ensure_ascii=False),
    }


def error_response(
    err: AppError,
    correlation_id: str | None = None,
    origin: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "ok": False,
        "error": {
            "code": err.error_code,
            "message": err.message,
        },
        "correlation_id": correlation_id,
    }
    if err.details is not None:
        body["error"]["details"] = err.details
    return {
        "statusCode": err.status_code,
        "headers": security_headers(origin=origin, correlation_id=correlation_id),
        "body": json.dumps(body, default=str, ensure_ascii=False),
    }
