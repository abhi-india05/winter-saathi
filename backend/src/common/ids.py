from __future__ import annotations

import secrets
import time

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encode_base32(value: int, length: int) -> str:
    chars = ["0"] * length
    for i in range(length - 1, -1, -1):
        chars[i] = _CROCKFORD[value & 31]
        value >>= 5
    return "".join(chars)


def generate_ulid(timestamp_ms: int | None = None) -> str:
    ts = int(time.time() * 1000) if timestamp_ms is None else int(timestamp_ms)
    if ts < 0 or ts >= (1 << 48):
        raise ValueError("ULID timestamp out of 48-bit range")
    rand_bits = secrets.randbits(80)
    return f"{_encode_base32(ts, 10)}{_encode_base32(rand_bits, 16)}"


def new_elder_id() -> str:
    return f"eld_{generate_ulid()}"


def new_session_id() -> str:
    return f"ses_{generate_ulid()}"


def new_alert_id() -> str:
    return f"alt_{generate_ulid()}"


def new_medicine_id() -> str:
    return f"med_{generate_ulid()[:12]}"


def new_correlation_id() -> str:
    return f"req_{generate_ulid()[:16]}"
