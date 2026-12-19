# Winter Saathi — Testing Strategy & Observed Results

## 1. Test Commands

### Backend (Python)
```bash
# Run full unit, integration, contract, and 8 E2E scenario tests (works with stdlib unittest or pytest)
AWS_MODE=mock PYTHONPATH=backend/src:backend python3 -m unittest discover -s backend/tests -p "test_*.py" -t backend -v

# Or with pytest (after pip install -r backend/requirements-dev.txt)
cd backend && pytest

# Linting & type checking (when ruff/mypy installed)
cd backend && ruff check src tests seed scripts && mypy src

# Live HTTP smoke test (in a second terminal after starting local_server.py and seed.py)
python3 backend/scripts/smoke_test.py http://127.0.0.1:8000
```

### Frontend (Node.js 20+)
```bash
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run format:check
npm --prefix frontend run test
npm --prefix frontend run build
```

### Infrastructure (AWS SAM CLI)
```bash
cd backend && sam validate --lint
```

---

## 2. Executed Verification Summary (Observed in Delivery Sandbox)

| Suite / Check | Tool Executed | Result | Notes |
| :--- | :--- | :--- | :--- |
| Backend Python Compilation | `py_compile` | **PASSED** (all Python files) | 0 syntax errors |
| Backend Unit: Red Flags & Safety Engine | `unittest` (`test_redflags_and_safety.py`) | **7 / 7 PASSED** | Hindi, Devanagari, English, negation, historical, third-person, monotonic risk, BP+dizziness, cold-wave+unheated room |
| Backend Unit: Validation, Memory, Trends, Auth, Escalation | `unittest` (`test_validation_memory_trends_auth.py`) | **5 / 5 PASSED** | Strict JSON/40-word/medicine whitelist, 512d float32 cosine + elder isolation, IST date boundaries, token hashing/expiry/revocation, escalation matrix & sweeper idempotency |
| Backend Unit: Security & Resilience | `unittest` (`test_extra_security_and_resilience.py`) | **5 / 5 PASSED** | Prompt-injection sanitization, log PII/token/transcript redaction, weather failure without fabrication, cross-elder token isolation & abandon flow, scheduled nudge |
| Backend Integration | `unittest` (`test_api_integration.py`) | **1 / 1 PASSED** | 11-step flow: CRUD, 403 ownership, festive mode, elder link, multi-turn check-in, memory, dashboard queries, 403 vs 200 alert ack, token revocation |
| Backend API Contracts & Security Headers | `unittest` (`test_api_contracts.py`) | **2 / 2 PASSED** | Security headers, non-wildcard CORS, correlation IDs, 413 payload limit |
| Backend 8 Required E2E Scenarios | `unittest` (`test_eight_e2e_scenarios.py`) | **8 / 8 PASSED** | Normal day; missed BP + dizziness; chest heaviness + Day -2 recall + 112 + volunteer alert; 3 missed check-ins + recovery; cold room + new cough; ambiguous Hindi-English; Bedrock unavailable retry + red-flag fallback; SNS failure retry + persisted `failed` alert |
| Live Local HTTP Smoke Test | `local_server.py` + `seed.py` + `smoke_test.py` | **PASSED** | Full HTTP round-trip on `127.0.0.1` |
| Static JSON, YAML & TS Relative Import Audit | Python audit script | **PASSED** | All JSON files valid; all 49 TS/TSX relative imports resolved; 0 forbidden TODO/placeholder markers |
| Frontend `tsc`, `eslint`, `vitest`, `vite build` | **NOT EXECUTED** | Not run in sandbox | Node.js/npm are not installed in this container |
| AWS `sam validate`, Bedrock, Transcribe, Polly, Cognito, SNS | **NOT EXECUTED** | Not run in sandbox | AWS/SAM CLI and AWS credentials are not available in this container |
