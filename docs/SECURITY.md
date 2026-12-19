# Winter Saathi — Security & Privacy Architecture

## 1. Authentication & Authorization Separation

- **Family Portal**: Authenticated via Amazon Cognito User Pool JWTs validated by the API Gateway HTTP API JWT Authorizer (`CognitoFamilyJwt`). In local development (`AWS_MODE=mock`), `local_server.py` validates HMAC-signed `DEV_MOCK_JWT` tokens; mock authentication is strictly rejected when `AWS_MODE=aws`.
- **Ownership Enforcement**: Every family API handler (`profile_api`, `dashboard_api`) calls `ensure_elder_ownership(principal, elder)` verifying `elder.owner_user_id == principal.user_id`. Even `POST /alerts/{id}/ack` resolves the alert via `alert-id-index`, loads the owning elder, and checks ownership to prevent unauthorized acknowledgement via guessed alert IDs.
- **Elder Access Links**: Generated with 256 bits of CSPRNG entropy (`secrets.token_urlsafe(32)`). Only an HMAC-SHA256 digest (`sha256:<hex>`) salted with `ELDER_TOKEN_PEPPER` and an expiry timestamp (`token_expires_at`) are stored in DynamoDB. Raw tokens are never persisted, never returned on subsequent `GET /elders/{id}` calls, and verified with `hmac.compare_digest()`. Elder tokens are scoped to a single `elder_id` and cannot authenticate family routes.

## 2. AI & Medical Safety Controls

- **Non-Diagnostic Scope**: System prompts, Bedrock Guardrails (`GUARDRAIL_ID`), and UI disclaimers enforce that Winter Saathi never diagnoses diseases, prescribes doses, or advises stopping medication.
- **Prompt Injection Defense**: `sanitize_transcript_for_prompt()` strips markdown code fences, special delimiters, and common instruction-override patterns, wrapping elder utterances inside `<elder_utterance>` tags as untrusted data.
- **Strict Output Validation**: All model responses pass through Pydantic (`ModelOutputContract`), rejecting unknown fields, invalid enums, replies exceeding 40 words, or missing completion summaries. `validate_model_output()` drops any medicine name not matching the elder's actual profile.
- **Post-Model Deterministic Safety Engine**: `evaluate_safety_rules()` executes independently after validation and can only increase risk (`max_risk`). Even if Bedrock fails twice, red-flag detection still runs in the deterministic fallback path.

## 3. Data Protection, Logging & Infrastructure Hardening

- **No Transcripts or PII in Logs**: `common/logging_config.py` redacts sensitive keys (`text`, `transcript`, `next_reply`, `reply_text`, `token`, `elder_token`, `authorization`, `password`, `email`, `phone`, `address`, `turns`, `medicines`, `conditions`, `allergies`) before JSON emission. CloudWatch Log Groups retain logs for 7 days.
- **Encryption & Storage**: All 4 DynamoDB tables enable SSE at rest. The S3 audio bucket blocks all public access, enforces AES-256 encryption, denies non-TLS (`aws:SecureTransport: false`) via bucket policy, serves audio exclusively through short-lived presigned URLs (300s default), and expires `audio/` objects after 1 day.
- **Least-Privilege IAM**:
  - `TranscribeBrowserRole` (Cognito Identity Pool) permits **only** `transcribe:StartStreamTranscriptionWebSocket`.
  - Each Lambda function receives scoped permissions only for the tables, indexes, S3 prefix (`audio/*`), and SNS topic it requires.
- **HTTP Hardening**: Restricted CORS (`AllowedOrigin` parameter, never `*`), `Referrer-Policy: no-referrer` (also set via `<meta name="referrer" content="no-referrer">` in `frontend/index.html` to prevent elder URL token leakage via HTTP Referer), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`, and 64 KB maximum JSON request payload enforcement (`413 PAYLOAD_TOO_LARGE`).

## 4. Known Security Limitations

- **Elder Token in Query String**: Per App Flow §1 (`/elder/:id?token=...`), the initial elder link carries the token in the URL query string for one-tap PWA Home Screen installation. `Referrer-Policy: no-referrer` and header-based API calls (`X-Elder-Token`) mitigate leakage, and links can be revoked/rotated at any time from the family portal.
- **Unauthenticated Identity Pool for Transcribe**: To keep the elder phone experience login-free, the Cognito Identity Pool allows unauthenticated identities restricted strictly to `transcribe:StartStreamTranscriptionWebSocket`. Operators should enable the 10 USD AWS billing alarm documented in `4. Deployment - Winter Saathi.pdf`.
- **Delete-Elder Data Erasure**: Cascade deletion across all four DynamoDB tables and S3 is documented as future roadmap scope in `3. Schema - Winter Saathi.pdf` §8 and is not yet implemented in v1.
