# Winter Saathi — System Architecture

## 1. High-Level Overview

Winter Saathi is a serverless, voice-first progressive web application built on React/TypeScript and Python 3.12 AWS Lambda. A single central check-in orchestrator coordinates personalised medical context, semantic memory retrieval, deterministic trend analytics, environmental winter context, LLM reasoning with guardrails, deterministic post-model safety rules, Polly speech synthesis, and SNS family alerting.

```mermaid
flowchart TB
    subgraph ElderDevice["Elder Phone (Mobile-First PWA)"]
        Mic["16 kHz PCM AudioWorklet\n+ Web Speech Fallback"]
        Speaker["Polly Audio Player\n+ Browser TTS Fallback"]
    end
    subgraph FamilyDevice["Family Browser (React + TypeScript PWA)"]
        Dashboard["Family Dashboard\n(14-day Timeline, Trends, Why This Alert Drawer)"]
        ProfileUI["Elder Profile & QR Link Generator"]
    end
    subgraph AWSAuth["AWS Auth & Hosting"]
        Amplify["AWS Amplify Hosting"]
        CognitoUP["Amazon Cognito User Pool"]
        CognitoIP["Amazon Cognito Identity Pool\n(Transcribe Streaming Only)"]
    end
    subgraph AWSVoice["AWS Voice & AI"]
        Transcribe["Amazon Transcribe Streaming"]
        BedrockLLM["Amazon Bedrock (Claude + Guardrails)"]
        BedrockEmb["Titan Text Embeddings V2 (512d)"]
        Polly["Amazon Polly (Kajal)"]
    end
    subgraph AWSCompute["Serverless Backend (HTTP API + Python 3.12 Lambda)"]
        APIGW["API Gateway HTTP API"]
        ProfileLambda["profile-api Lambda"]
        OrchLambda["checkin-orchestrator Lambda"]
        DashLambda["dashboard-api Lambda"]
        SweeperLambda["missed-checkin-sweeper Lambda"]
        NudgeLambda["scheduled-nudge Lambda"]
        EB["EventBridge Scheduler"]
    end
    subgraph AWSData["DynamoDB, S3, SNS & CloudWatch"]
        DDB[("4 DynamoDB Tables\nElders, CheckIns, Memory, Alerts")]
        S3[("Private S3 Audio Bucket\n1-day Expiry")]
        SNS["Amazon SNS Email Alerts"]
        CW["CloudWatch (7-day Redacted Logs)"]
    end
    OpenMeteo["Open-Meteo Weather & AQI (30-min cache)"]

    Amplify --> ElderDevice
    Amplify --> FamilyDevice
    FamilyDevice --> CognitoUP
    ElderDevice --> CognitoIP
    Mic --> Transcribe --> ElderDevice
    ElderDevice -->|POST /checkins/turn| APIGW
    FamilyDevice -->|JWT Bearer| APIGW
    APIGW --> ProfileLambda & OrchLambda & DashLambda
    OrchLambda --> DDB & BedrockEmb & BedrockLLM & OpenMeteo & Polly & SNS
    Polly --> S3 --> Speaker
    ProfileLambda --> DDB
    DashLambda --> DDB
    EB --> SweeperLambda & NudgeLambda
    SweeperLambda --> DDB & SNS
    NudgeLambda --> DDB & SNS
    OrchLambda -.-> CW
```

## 2. Frontend Architecture (`frontend/src/`)

- **Routing (`app/router.tsx`)**: Separates Cognito-protected family routes (`/family`, `/family/elder/:id`, `/family/elder/:id/profile`) via `ProtectedRoute` from the token-scoped, navigation-free elder check-in screen (`/elder/:id?token=...`).
- **Server State (`features/*`, `app/queryClient.ts`)**: TanStack Query manages caching and invalidation across elder profiles, 14-day check-in timelines, computed trends, memories, and alert acknowledgements.
- **Voice Capture (`services/aws/transcribeStreaming.ts`, `public/audio-processor.js`, `services/aws/webSpeechFallback.ts`)**: Captures microphone audio as 16 kHz mono 16-bit PCM via a dedicated `AudioWorkletProcessor`, streams chunks to Amazon Transcribe Streaming using scoped Cognito Identity Pool temporary credentials, displays partial transcripts live, and falls back automatically to the browser Web Speech API or a type-instead input when Transcribe is unavailable.
- **Audio Output (`services/aws/audioPlayer.ts`)**: Unlocks browser autoplay on the elder's first microphone tap, plays short-lived S3 presigned Polly MP3 URLs, and falls back to `window.speechSynthesis` if Polly fails or in local mock mode.

## 3. Backend Lambda Responsibilities (`backend/src/`)

| Lambda / Module | Trigger | Responsibility |
| :--- | :--- | :--- |
| `profile_api/handler.py` | API Gateway (Cognito JWT) | Elder CRUD, city geocoding/timezone resolution, consent recording, elder access link generation (SHA-256 hash stored) and revocation. |
| `orchestrator/handler.py` + `service.py` | API Gateway (`X-Elder-Token`) | Elder session bootstrap, multi-turn check-in orchestration (≤6 turns), RAG memory retrieval/storage, trend calculation, weather lookup, Bedrock invocation + strict Pydantic validation, post-model deterministic safety engine, Polly/S3 audio synthesis, SNS escalation, and abandoned-session recording. |
| `dashboard_api/handler.py` | API Gateway (Cognito JWT) | 14-day check-in timeline, deterministic trend + weather view, alert list with full decision traces, memory feed, and owner-verified alert acknowledgement (`POST /alerts/{id}/ack`). |
| `sweeper/handler.py` | EventBridge (`rate(1 hour)`) | Evaluates elapsed scheduled check-in slots in each elder's local timezone (respecting `festive_mode`), escalates 1st/2nd/3rd/end-of-day misses idempotently, and clears missed state after a completed check-in. |
| `scheduled_nudge/handler.py` | EventBridge (`rate(30 minutes)`) | Sends timezone-aware reminders when an elder's scheduled check-in window arrives and today's check-in has not yet been completed. |

## 4. Three-Layer AI Context & RAG Pipeline

1. **Authoritative Medical Profile**: Injected verbatim into every Bedrock system prompt (`common/prompts.py`) so medicine names, doses, conditions, and allergies are never lost to fuzzy retrieval.
2. **Check-In Memory (RAG)**: On check-in completion, the validated summary + tags are embedded with Amazon Titan Text Embeddings V2 (512 dimensions, L2-normalized, packed as 2,048-byte little-endian `float32`) and written to DynamoDB `Memory`. On the next check-in, the orchestrator queries the latest 60 memories for that `elder_id` only, computes exact cosine similarity in Python (`common/embeddings.py`, `common/memory.py`), and passes top-3 semantic matches plus the most recent check-in into Bedrock while recording retrieved IDs in the decision trace.
3. **Deterministic Trend Statistics (`common/trends.py`)**: Computed purely in Python over the elder's timezone-converted check-in history (adherence streak, 7d vs. prior 7d symptom counts, 14d new symptoms, 3d vs. 4d response delay trend, 7d low-mood share, missed check-ins).

## 5. Risk Assessment & Alert Lifecycle

1. Bedrock returns strict JSON validated by `ModelOutputContract` (`common/models.py`, `common/validation.py`), dropping any medicine not present in the elder's profile and enforcing the 40-word `next_reply` limit. Invalid output or Bedrock errors retry once before falling back to a safe rule-only reply.
2. `evaluate_safety_rules()` (`common/redflags.py`) runs deterministically after validation:
   - Clause-level red-flag analysis across English, Devanagari Hindi, and Romanised Hindi (filtering negations, historical mentions, and third-person mentions).
   - Combination rules: missed BP medication + dizziness → ≥`moderate`; outdoor temp <5°C + explicitly unheated room (`room_warm is False`) + any symptom → raise risk by one level.
   - Monotonic aggregation: `final_risk = max(model_risk, red_flag_risk, combination_risk)`.
3. `dispatch_alert()` (`common/escalation.py`) enforces idempotency, selects recipients per risk tier, publishes to SNS with retry-once semantics, records `publication_status` separately from inbox delivery confirmation, and persists failed alerts with `status="failed"` so they remain visible on the dashboard.
4. `local_server.py` routes local HTTP requests directly to the exact same Lambda handler functions using `LocalSQLiteDatabaseAdapter` when `AWS_MODE=mock`.
