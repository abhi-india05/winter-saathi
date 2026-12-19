from __future__ import annotations

import json
import logging
from typing import Any

from common.time_utils import utc_now_iso

_SENSITIVE_KEYS = frozenset({
    "text",
    "transcript",
    "next_reply",
    "reply_text",
    "message",
    "token",
    "elder_token",
    "elder_token_hash",
    "authorization",
    "password",
    "email",
    "phone",
    "address",
    "turns",
    "allergies",
    "conditions",
    "medicines",
})


def sanitize_log_payload(value: Any, depth: int = 0) -> Any:
    if depth > 4:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if key_lower in _SENSITIVE_KEYS or "token" in key_lower or "secret" in key_lower:
                out[k] = "[REDACTED]"
            else:
                out[k] = sanitize_log_payload(v, depth + 1)
        return out
    if isinstance(value, list):
        return [sanitize_log_payload(item, depth + 1) for item in value[:20]]
    if isinstance(value, str) and len(value) > 256:
        return value[:256] + "...[TRUNCATED]"
    return value


class StructuredLogger:
    """JSON structured logger that redacts transcripts, tokens, and PII."""

    def __init__(self, name: str) -> None:
        self._logger = logging.getLogger(name)
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.INFO)
            self._logger.propagate = False

    def format_entry(self, level: str, event: str, correlation_id: str | None = None, **fields: Any) -> str:
        payload = {
            "ts": utc_now_iso(),
            "level": level,
            "event": event,
            "correlation_id": correlation_id or "none",
            "data": sanitize_log_payload(fields),
        }
        return json.dumps(payload, default=str, ensure_ascii=True)

    def _emit(self, level: str, event: str, correlation_id: str | None = None, **fields: Any) -> None:
        line = self.format_entry(level, event, correlation_id=correlation_id, **fields)
        if level == "ERROR":
            self._logger.error(line)
        elif level == "WARNING":
            self._logger.warning(line)
        else:
            self._logger.info(line)

    def info(self, event: str, correlation_id: str | None = None, **fields: Any) -> None:
        self._emit("INFO", event, correlation_id=correlation_id, **fields)

    def warning(self, event: str, correlation_id: str | None = None, **fields: Any) -> None:
        self._emit("WARNING", event, correlation_id=correlation_id, **fields)

    def error(self, event: str, correlation_id: str | None = None, **fields: Any) -> None:
        self._emit("ERROR", event, correlation_id=correlation_id, **fields)


def get_logger(name: str) -> StructuredLogger:
    return StructuredLogger(name)
