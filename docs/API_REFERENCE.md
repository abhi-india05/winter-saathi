# Winter Saathi — API Reference

All endpoints return a consistent JSON envelope with security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Strict-Transport-Security`, restricted CORS origin) and an `X-Correlation-Id` response header.

## Response Envelopes

**Success (`2xx`):**
```json
{
  "ok": true,
  "data": { "...": "..." },
  "correlation_id": "req_01..."
}
```

**Error (`4xx` / `5xx`):**
```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR | UNAUTHORIZED | FORBIDDEN | NOT_FOUND | CONFLICT | PAYLOAD_TOO_LARGE",
    "message": "Human-readable message",
    "details": []
  },
  "correlation_id": "req_01..."
}
```

---

## Family Endpoints (Auth: `Authorization: Bearer <Cognito JWT>`)

Every elder-scoped endpoint independently verifies `elder.owner_user_id == jwt.sub` on the backend, returning `403 FORBIDDEN` otherwise.

| Method | Path | Purpose | Status Codes |
| :--- | :--- | :--- | :--- |
| `POST` | `/elders` | Create elder profile (resolves city lat/lon/timezone, validates consent) | `201`, `400`, `401`, `413` |
| `GET` | `/elders` | List authenticated family member's elders (via `owner-index` GSI) with latest check-in and unacknowledged alert count | `200`, `401` |
| `GET` | `/elders/{id}` | Get elder profile (never exposes `elder_token_hash`) | `200`, `401`, `403`, `404` |
| `PUT` | `/elders/{id}` | Update profile fields (conditions, medicines, contacts, schedules, `festive_mode`) | `200`, `400`, `401`, `403`, `404` |
| `POST` | `/elders/{id}/elder-link` | Generate cryptographically random elder token, store HMAC-SHA256 hash + expiry, return one-time URL | `200`, `401`, `403`, `404` |
| `POST` | `/elders/{id}/elder-link/revoke` | Immediately revoke active elder token | `200`, `401`, `403`, `404` |
| `GET` | `/elders/{id}/checkins?days=14` | Get check-in timeline (1–90 days, newest first) | `200`, `401`, `403`, `404` |
| `GET` | `/elders/{id}/trends` | Compute timezone-aware trend statistics + current winter weather/AQI | `200`, `401`, `403`, `404` |
| `GET` | `/elders/{id}/alerts?limit=50` | List alerts newest first with full explainable decision `trace` | `200`, `401`, `403`, `404` |
| `GET` | `/elders/{id}/memories?limit=20` | List stored check-in memory summaries and tags (embeddings omitted) | `200`, `401`, `403`, `404` |
| `POST` | `/alerts/{id}/ack` | Acknowledge alert (resolves via `alert-id-index` GSI and verifies elder ownership before update) | `200`, `401`, `403`, `404` |

---

## Elder Endpoints (Auth: `X-Elder-Token: <raw_token>` or `?token=`)

Tokens are validated against the specific `elder_id`'s stored HMAC-SHA256 hash and expiry timestamp using constant-time comparison (`hmac.compare_digest`). An elder token can never access family endpoints or another elder's records.

| Method | Path | Purpose | Status Codes |
| :--- | :--- | :--- | :--- |
| `GET` | `/elder/session?elder_id={id}` | Validate elder link and return minimal non-sensitive UI bootstrap (`name`, `language`, `city`, medicine names, primary contact first name) | `200`, `400`, `401`, `404` |
| `POST` | `/checkins/turn` | Process one conversation turn (or initial opening greeting when `is_opening: true`). Returns `reply_text`, `audio_url`, `tts_provider`, `done`, `risk_level`, `rule_flags`, `call_emergency_112`, `alert_id`, and `trace`. | `200`, `400`, `401`, `404`, `409`, `413` |
| `POST` | `/checkins/abandon` | Mark an inactive/silent check-in as `abandoned` so missed-check-in monitoring accounts for it | `200`, `400`, `401`, `404`, `409` |

### `POST /checkins/turn` Request Example
```json
{
  "elder_id": "eld_01JFKAMALADEVI000000000001",
  "session_id": "ses_01...",
  "text": "Chakkar toh nahi, par seena bhaari lag raha hai.",
  "response_delay_sec": 4.2,
  "language_override": "hi-IN"
}
```

### `POST /checkins/turn` Response Example
```json
{
  "ok": true,
  "data": {
    "elder_id": "eld_01JFKAMALADEVI000000000001",
    "session_id": "ses_01...",
    "checkin_ts": "2026-12-18T16:00:00Z",
    "turn_number": 2,
    "max_turns": 6,
    "reply_text": "Yeh zaroori hai. Kripya baith jaiye aur 112 par call kijiye. Maine Rohan Sharma ko bata diya hai.",
    "audio_url": null,
    "tts_provider": "browser_fallback",
    "done": true,
    "risk_level": "critical",
    "model_risk": "critical",
    "rule_flags": ["red_flag_chest_pain_or_heaviness"],
    "reasons": ["Reported active chest pain or chest heaviness"],
    "call_emergency_112": true,
    "family_notified": true,
    "alert_id": "alt_01...",
    "alert_status": "sent",
    "trace": { "...": "..." }
  },
  "correlation_id": "req_01..."
}
```

---

## Development-Only Local Server Endpoints (`AWS_MODE=mock` only)

These routes exist solely in `backend/src/local_server.py` and are not deployed in `backend/template.yaml`:
- `GET /health` — Health check reporting `aws_mode` and `app_env`.
- `POST /auth/mock-login` — Issues a clearly tagged `DEV_MOCK_JWT` for `demo@example.com` (rejected if `AWS_MODE=aws`).
- `POST /internal/sweeper/run` — Manually invokes the missed-check-in sweeper locally.
- `POST /internal/nudge/run` — Manually invokes the scheduled daily nudge locally.
