# Winter Saathi

**A winter-aware, memory-driven wellbeing companion that checks on elderly people living alone and keeps their families informed.**

> **Important Safety & Data Notice**
> - Winter Saathi is **NOT** a medical diagnostic application. It never diagnoses diseases, recommends or modifies medication doses, advises stopping prescribed medication, replaces clinicians, or claims emergency services were contacted automatically. On confirmed critical red flags, it instructs the elder to call **112** (India emergency services) and immediately alerts configured family and volunteer contacts.
> - **All demo profiles, contacts, check-in records, memories, and alerts in this repository are 100% synthetic data.** No real patient data is stored or used.

---

## Problem Statement

Cold waves and festive travel leave many elderly adults living alone at elevated risk of cardiovascular events, respiratory flare-ups, hypothermia, falls, and missed medication. Families living in other cities cannot call continuously, and generic reminder apps cannot understand whether an elder is genuinely well or notice deteriorating patterns across days.

Winter Saathi delivers a calm, voice-first daily check-in in Hindi (`hi-IN`) or Indian English (`en-IN`) that knows the elder's actual medical profile, recalls relevant past conversations using vector embeddings, computes deterministic wellbeing trends, incorporates local winter weather and AQI, applies a post-model deterministic safety layer, and gives family members an explainable **"Why this alert?"** view.

---

## Key Features

- **Elder Voice-First Mobile PWA (`/elder/:id?token=...`)**: Giant microphone button (≥112px), ≥22px high-contrast typography, zero navigation clutter, audio autoplay unlock on first tap, Amazon Transcribe Streaming (16 kHz PCM via `AudioWorklet`) with automatic Web Speech API fallback and type-instead box, Polly speech playback with browser TTS fallback, 10-second silence repeat/abandon handling, and an emergency `tel:112` button on critical outcomes.
- **Central AI Check-In Orchestrator**: Single Python 3.12 Lambda orchestrating Amazon Bedrock (configurable Claude model + Bedrock Guardrails), strict Pydantic v2 JSON contract validation (≤40-word replies, profile-whitelisted medicines), one automatic retry, and a safe deterministic fallback if Bedrock is unavailable.
- **Personalised Memory (RAG) without Vector DB Overhead**: Concise summaries embedded with Amazon Titan Text Embeddings V2 (512-dimensional normalized float32 binary stored in DynamoDB `Memory`), retrieving top-3 cosine-similar memories from the latest 60 entries plus the most recent check-in, strictly partitioned by `elder_id`.
- **Deterministic Trend Analytics**: Timezone-aware code-computed adherence streak, 7-day vs. prior 7-day symptom counts, 14-day new symptom flags, response delay trend (3d vs. prior 4d), 7-day low-mood share, and missed check-in counts.
- **Winter Weather & AQI Context**: Open-Meteo geocoding, temperature, weather code, and US AQI with 30-minute in-memory caching and graceful failure (never fabricating weather values). Outdoor temperature is never treated as proof of indoor room warmth.
- **Post-Model Deterministic Safety Engine**: Context-aware English, Devanagari Hindi, and Romanised Hindi red-flag detection (with clause-level negation, historical, and third-person filtering) plus combination rules (missed BP medicine + dizziness → ≥`moderate`; outdoor <5°C + explicitly unheated room + any symptom → +1 risk level). Rules can only raise risk, never lower it.
- **Escalation, Missed Check-In Sweeper & Festive Travel Mode**: Escalation matrix (`low` log-only, `moderate` primary family contact, `high` all family contacts, `critical` all family + volunteer + 112 instruction), hourly EventBridge sweeper (1st miss reminder → 2nd miss moderate → 3rd/end-of-day high, idempotent and cleared on next check-in), daily scheduled nudge, alert acknowledgement (`POST /alerts/{id}/ack`), and Festive Travel Mode (expands to 3 daily check-in windows).
- **Family Dashboard & "Why This Alert?" Drawer**: Cognito-authenticated portal displaying elder cards, 14-day timeline, Recharts trajectory chart, trend chips, memories, profile & QR elder-link manager (SHA-256 hashed revocable tokens), and full evidence traces.

---

## Architecture Overview

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`infrastructure/architecture/architecture.mmd`](infrastructure/architecture/architecture.mmd) for the complete Mermaid architecture diagram and data flow.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router v6, TanStack Query, React Hook Form, Zod, Recharts, Lucide React, `qrcode.react`, `vite-plugin-pwa`, AWS SDK v3 (`@aws-sdk/client-transcribe-streaming`, `@aws-sdk/client-cognito-identity-provider`, `@aws-sdk/credential-provider-cognito-identity`) |
| **Backend** | Python 3.12, AWS Lambda, AWS SAM (`backend/template.yaml`), API Gateway HTTP API, Pydantic v2, `boto3`, AWS Lambda Powertools, `pytest`/`unittest`, Ruff, mypy |
| **AWS Services** | Amazon Bedrock (Claude + Guardrails), Amazon Titan Text Embeddings V2, Amazon Transcribe Streaming, Amazon Polly (Kajal), Amazon DynamoDB (4 tables + 2 GSIs), Amazon S3 (private, encrypted, 1-day lifecycle), Amazon SNS, Amazon Cognito (User Pool + Identity Pool), Amazon EventBridge Scheduler, Amazon CloudWatch, AWS Amplify Hosting |
| **External Free API** | Open-Meteo Forecast, Air Quality, and Geocoding APIs (with 30-min cache) |

---

## Repository Structure

```text
winter-saathi/
├── README.md, LICENSE, Makefile, package.json, amplify.yml, docker-compose.yml
├── docs/                   # 6 original specification PDFs + architecture, API, security, testing & decisions docs
├── frontend/               # React + TypeScript + Tailwind + PWA application & Vitest tests
├── backend/                # AWS SAM template.yaml, 5 Lambda handlers, common domain/safety/AWS adapters, seed data & tests
├── infrastructure/         # Mermaid architecture diagram & least-privilege IAM policy references
├── scripts/                # Setup (Bash/PowerShell), test-all, package, and release validation scripts
└── .github/workflows/      # GitHub Actions CI pipeline
```

---

## Prerequisites

- **Local Mock Mode**: Python 3.10+ (3.12 recommended for AWS SAM parity) and Node.js 20+ with npm.
- **AWS Deployment**: AWS CLI v2, AWS SAM CLI, an AWS account with Bedrock model access enabled in your chosen region (default `ap-south-1`).

---

## Local Setup & Mock-Mode Execution (No AWS Account Required)

Winter Saathi separates production AWS adapters (`AWS_MODE=aws`) from deterministic local development adapters (`AWS_MODE=mock`).

1. **Copy environment examples**:
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```
2. **Install dependencies**:
   ```bash
   bash scripts/setup.sh
   # Windows PowerShell: .\scripts\setup.ps1
   ```
3. **Seed synthetic data (Kamala Devi + 7 days of history with 512-dim embeddings)**:
   ```bash
   AWS_MODE=mock python3 backend/seed/seed.py --reset
   ```
4. **Start the local API server** (runs the exact Lambda handlers against local SQLite):
   ```bash
   AWS_MODE=mock python3 backend/src/local_server.py
   ```
5. **Start the frontend dev server**:
   ```bash
   npm --prefix frontend run dev
   ```
6. **Sign in to the Family Dashboard** at `http://localhost:5173/login`:
   - Development-only demo account: `demo@example.com` / `WinterSaathiDemo!2026` (disabled whenever `AWS_MODE=aws`).
7. **Run the Demo Workflow**:
   - Open **Kamala Devi** → review 7 days of history, rising symptom count, Day -2 dizziness alert, and `4°C` Delhi weather.
   - Click **Edit Profile & Link** → **Generate Elder Link** → open the elder URL.
   - Turn 1: `"Nahi, aaj bhool gayi."` → agent recalls Day -2 dizziness (`"Do din pehle aapko chakkar aaye the..."`).
   - Turn 2: `"Chakkar toh nahi, par seena bhaari lag raha hai."` → deterministic safety layer sets risk to **CRITICAL**, displays large **Call 112** button, persists alert, and populates the **Why this alert?** drawer on the family dashboard.

---

## Environment Variables

### Backend (`backend/.env.example`)
| Variable | Purpose |
| :--- | :--- |
| `AWS_MODE` | `mock` (local SQLite & deterministic adapters) or `aws` (real boto3 AWS services) |
| `AWS_REGION` | Single region for all AWS resources (e.g. `ap-south-1`) |
| `BEDROCK_MODEL_ID` | Configurable Claude model ID or inference profile ARN |
| `EMBEDDING_MODEL_ID` | `amazon.titan-embed-text-v2:0` |
| `GUARDRAIL_ID`, `GUARDRAIL_VERSION` | Optional Amazon Bedrock Guardrail identifier & version |
| `POLLY_VOICE_ID`, `POLLY_ENGINE` | Configurable Polly voice (default `Kajal`, `neural`) |
| `ELDERS_TABLE`, `CHECKINS_TABLE`, `MEMORY_TABLE`, `ALERTS_TABLE` | DynamoDB table names |
| `AUDIO_BUCKET`, `ALERT_TOPIC_ARN` | Private S3 audio bucket & SNS topic ARN |
| `ALLOWED_ORIGIN`, `FRONTEND_BASE_URL` | Exact CORS origin (never `*`) and dashboard URL for alert emails |
| `ELDER_TOKEN_PEPPER` | Secret server-side HMAC pepper for hashing elder tokens |

### Frontend (`frontend/.env.example`)
Never place privileged AWS secrets in frontend env vars. Only public Cognito/API identifiers are configured:
- `VITE_API_URL`
- `VITE_USER_POOL_ID`
- `VITE_USER_POOL_CLIENT_ID`
- `VITE_IDENTITY_POOL_ID`
- `VITE_AWS_REGION`
- `VITE_APP_MODE` (`mock` or `aws`)

---

## AWS Setup & Deployment

1. **Confirm Regional Service Support & Billing Budget**:
   - Create a 10 USD AWS Budget alert.
   - In Amazon Bedrock, request access to your chosen Claude model and `amazon.titan-embed-text-v2:0`, and optionally create a Bedrock Guardrail blocking medical diagnosis and dosing changes.
   - Verify regional availability of Bedrock, Polly `Kajal`, and Transcribe `hi-IN` (`python3 backend/scripts/verify_aws_resources.py`).
2. **Deploy Backend via AWS SAM**:
   ```bash
   cp backend/samconfig.toml.example backend/samconfig.toml
   cd backend
   sam validate --lint
   sam build
   sam deploy --guided
   ```
   Confirm the SNS email subscription sent to `AlertEmail`.
3. **Create Demo Cognito Family User & Seed DynamoDB**:
   ```bash
   python3 backend/scripts/create_demo_user.py --user-pool-id <UserPoolId> --email demo@example.com --password '<StrongPassword!1>'
   AWS_MODE=aws ELDERS_TABLE=<Stack>-Elders CHECKINS_TABLE=<Stack>-CheckIns MEMORY_TABLE=<Stack>-Memory ALERTS_TABLE=<Stack>-Alerts python3 backend/seed/seed.py --user <CognitoSub>
   ```
4. **Deploy Frontend via AWS Amplify Hosting**:
   - Connect your GitHub repository in Amplify Hosting with `amplify.yml` (`appRoot: frontend`).
   - Configure the `VITE_*` environment variables with `VITE_APP_MODE=aws`.
   - Add the SPA rewrite rule (`</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|ttf|map|json)$)([^.]+$)/>` → `/index.html`, HTTP `200`).
   - Update SAM `AllowedOrigin` and `FrontendBaseUrl` to the Amplify HTTPS URL and redeploy.

---

## Testing

See [`docs/TESTING.md`](docs/TESTING.md) for full commands and verified results:
- Backend unit, integration, contract, and 8 E2E scenario tests: `make test-backend`
- Live local HTTP smoke test: `python3 backend/scripts/smoke_test.py http://127.0.0.1:8000`
- Frontend typecheck, lint, Vitest, and production build (requires Node.js 20): `make test-frontend`

---

## Troubleshooting

- **Bedrock `AccessDeniedException`**: Ensure model access is enabled in the target region and the SAM stack's region matches your Bedrock inference profile.
- **Microphone blocked on mobile**: Browsers require HTTPS (or `localhost`). Use the Amplify HTTPS URL when testing on a phone.
- **Transcribe WebSocket `403`**: Verify `VITE_IDENTITY_POOL_ID`, `VITE_AWS_REGION`, and the `TranscribeBrowserRole` IAM permission (`transcribe:StartStreamTranscriptionWebSocket`).
- **Polly voice unavailable**: Set `POLLY_VOICE_ID` / `POLLY_ENGINE` to a voice supported in your region; browser TTS fallback automatically takes over if Polly fails.
- **No alert email received**: Confirm the SNS subscription email in your inbox/spam folder.

---

## Security & Limitations

See [`docs/SECURITY.md`](docs/SECURITY.md) and [`docs/IMPLEMENTATION_DECISIONS.md`](docs/IMPLEMENTATION_DECISIONS.md) for the complete security architecture, threat controls, and explicit scope limitations (e.g., no telephony/SMS DLT, no delete-elder cascade endpoint in v1, and AWS deployment requires your own credentials).
