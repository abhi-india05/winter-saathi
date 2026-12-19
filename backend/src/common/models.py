from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LanguageCode = Literal["hi-IN", "en-IN"]
SeverityLevel = Literal["mild", "moderate", "severe"]
MedicationStatus = Literal["taken", "missed", "unknown"]
MoodLevel = Literal["low", "ok", "good"]
RiskLevel = Literal["low", "moderate", "high", "critical"]
EscalationTarget = Literal["family", "volunteer", "emergency"]
ContactRole = Literal["family", "volunteer"]
CheckInStatus = Literal["in_progress", "complete", "abandoned", "missed"]
AlertKind = Literal["symptom", "red_flag", "missed_checkin", "combination"]
AlertStatus = Literal["sent", "failed", "acknowledged"]

RISK_ORDER: dict[RiskLevel, int] = {
    "low": 0,
    "moderate": 1,
    "high": 2,
    "critical": 3,
}
ORDER_TO_RISK: dict[int, RiskLevel] = {v: k for k, v in RISK_ORDER.items()}


def max_risk(*levels: RiskLevel) -> RiskLevel:
    highest = 0
    for lvl in levels:
        highest = max(highest, RISK_ORDER[lvl])
    return ORDER_TO_RISK[highest]


def raise_risk_by_one(level: RiskLevel) -> RiskLevel:
    return ORDER_TO_RISK[min(3, RISK_ORDER[level] + 1)]


class Medicine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    med_id: str = ""
    name: str = Field(..., min_length=1, max_length=120)
    dose: str = Field(..., min_length=1, max_length=80)
    time: str = Field(..., min_length=1, max_length=40)
    purpose: str = Field(..., min_length=1, max_length=160)


class EmergencyContact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=100)
    relation: str = Field(..., min_length=1, max_length=60)
    email: str = Field(..., min_length=3, max_length=160)
    phone: str = Field(default="", max_length=30)
    priority: int = Field(default=1, ge=1, le=10)
    role: ContactRole = "family"

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if "@" not in val or "." not in val.split("@")[-1]:
            raise ValueError("Invalid email address")
        return val


class ConsentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    given: bool = True
    given_by: str = Field(..., min_length=1, max_length=120)
    given_at: str = Field(..., min_length=10, max_length=40)
    scope: str = Field(
        default="daily_voice_wellbeing_checkin_and_family_alerts",
        min_length=3,
        max_length=240,
    )


class ElderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=120)
    age: int = Field(..., ge=50, le=120)
    language: LanguageCode = "hi-IN"
    city: str = Field(..., min_length=1, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    conditions: list[str] = Field(default_factory=list, max_length=30)
    medicines: list[Medicine] = Field(default_factory=list, max_length=30)
    allergies: list[str] = Field(default_factory=list, max_length=30)
    contacts: list[EmergencyContact] = Field(..., min_length=1, max_length=10)
    consent: ConsentRecord
    checkin_times: list[str] = Field(default_factory=lambda: ["09:00"], min_length=1, max_length=6)
    festive_mode: bool = False

    @field_validator("consent")
    @classmethod
    def consent_must_be_given(cls, v: ConsentRecord) -> ConsentRecord:
        if not v.given:
            raise ValueError("Elder consent must be confirmed before onboarding.")
        return v

    @field_validator("checkin_times")
    @classmethod
    def validate_times(cls, v: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in v:
            parts = item.strip().split(":")
            if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
                raise ValueError(f"Invalid check-in time '{item}'. Expected HH:MM.")
            h, m = int(parts[0]), int(parts[1])
            if not (0 <= h <= 23 and 0 <= m <= 59):
                raise ValueError(f"Out of range check-in time '{item}'.")
            cleaned.append(f"{h:02d}:{m:02d}")
        return sorted(set(cleaned))


class ElderUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    age: int | None = Field(default=None, ge=50, le=120)
    language: LanguageCode | None = None
    city: str | None = Field(default=None, min_length=1, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    conditions: list[str] | None = Field(default=None, max_length=30)
    medicines: list[Medicine] | None = Field(default=None, max_length=30)
    allergies: list[str] | None = Field(default=None, max_length=30)
    contacts: list[EmergencyContact] | None = Field(default=None, min_length=1, max_length=10)
    consent: ConsentRecord | None = None
    checkin_times: list[str] | None = Field(default=None, min_length=1, max_length=6)
    festive_mode: bool | None = None


class ElderProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    elder_id: str
    owner_user_id: str
    name: str
    age: int
    language: LanguageCode
    city: str
    lat: float | None = None
    lon: float | None = None
    timezone: str = "Asia/Kolkata"
    conditions: list[str] = Field(default_factory=list)
    medicines: list[Medicine] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    contacts: list[EmergencyContact] = Field(default_factory=list)
    consent: ConsentRecord
    elder_token_hash: str | None = None
    token_expires_at: str | None = None
    checkin_times: list[str] = Field(default_factory=lambda: ["09:00"])
    festive_mode: bool = False
    created_at: str
    updated_at: str

    def public_dict(self) -> dict[str, Any]:
        data = self.model_dump()
        data.pop("elder_token_hash", None)
        data["has_active_elder_link"] = bool(self.elder_token_hash and self.token_expires_at)
        return data


class ExtractedSymptom(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=80)
    severity: SeverityLevel
    new: bool = True


class ExtractedMedicine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=120)
    status: MedicationStatus


class EscalationInstruction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    needed: bool = False
    to: EscalationTarget = "family"
    message: str = Field(default="", max_length=400)


class ModelOutputContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symptoms: list[ExtractedSymptom] = Field(default_factory=list)
    medicines: list[ExtractedMedicine] = Field(default_factory=list)
    mood: MoodLevel = "ok"
    room_warm: bool | None = None
    risk_level: RiskLevel = "low"
    reasons: list[str] = Field(default_factory=list)
    next_reply: str = Field(..., min_length=1, max_length=400)
    conversation_complete: bool = False
    escalate: EscalationInstruction = Field(default_factory=EscalationInstruction)
    memory_summary: str = Field(default="", max_length=500)
    memory_tags: list[str] = Field(default_factory=list)

    @field_validator("next_reply")
    @classmethod
    def check_word_limit(cls, v: str) -> str:
        cleaned = " ".join(v.strip().split())
        if not cleaned:
            raise ValueError("next_reply cannot be blank")
        words = cleaned.split(" ")
        if len(words) > 40:
            raise ValueError(f"next_reply exceeds 40-word limit ({len(words)} words)")
        return cleaned

    @field_validator("memory_tags")
    @classmethod
    def normalize_tags(cls, v: list[str]) -> list[str]:
        return [t.strip().lower().replace(" ", "_") for t in v if t.strip()][:12]


class ConversationTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["elder", "agent"]
    text: str
    ts: str


class WeatherContext(BaseModel):
    model_config = ConfigDict(extra="ignore")

    city: str
    available: bool = False
    temp_c: float | None = None
    condition: str | None = None
    aqi: int | None = None
    aqi_category: str | None = None
    observed_at: str | None = None
    source: str = "open-meteo"
    error: str | None = None


class TrendStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    adherence_streak: int = 0
    symptom_count_last_7d: int = 0
    symptom_count_prev_7d: int = 0
    symptom_delta_7d: int = 0
    new_symptoms_14d: list[str] = Field(default_factory=list)
    response_delay_last_3d_avg: float | None = None
    response_delay_prev_4d_avg: float | None = None
    response_delay_trend: Literal["increasing", "stable", "decreasing", "insufficient_data"] = (
        "insufficient_data"
    )
    mood_low_share_7d: float = 0.0
    mood_trend: Literal["declining", "stable", "improving", "insufficient_data"] = (
        "insufficient_data"
    )
    missed_checkins_7d: int = 0
    consecutive_missed_checkins: int = 0
    computed_at: str = ""


class CheckInTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    elder_id: str = Field(..., min_length=3, max_length=64)
    session_id: str | None = Field(default=None, max_length=64)
    text: str = Field(default="", max_length=1500)
    response_delay_sec: float | None = Field(default=None, ge=0.0, le=3600.0)
    language_override: LanguageCode | None = None
    is_opening: bool = False


class CheckInAbandonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    elder_id: str = Field(..., min_length=3, max_length=64)
    session_id: str | None = Field(default=None, max_length=64)
    reason: str = Field(default="elder_silent_timeout", max_length=120)


class CheckInRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    elder_id: str
    ts: str
    session_id: str
    status: CheckInStatus
    turns: list[ConversationTurn] = Field(default_factory=list)
    extracted: dict[str, Any] = Field(default_factory=dict)
    model_risk: RiskLevel = "low"
    risk_level: RiskLevel = "low"
    rule_flags: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    response_delay_sec: float | None = None
    alert_id: str | None = None
    trace: dict[str, Any] = Field(default_factory=dict)
    version: int = 1


class MemoryRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    elder_id: str
    ts: str
    summary: str
    tags: list[str] = Field(default_factory=list)
    risk_level: RiskLevel = "low"
    embedding: bytes | None = None

    def public_dict(self) -> dict[str, Any]:
        return {
            "elder_id": self.elder_id,
            "ts": self.ts,
            "summary": self.summary,
            "tags": self.tags,
            "risk_level": self.risk_level,
        }


class AlertRecipient(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    channel: Literal["email", "sms", "dashboard"] = "email"
    address: str
    role: ContactRole = "family"


class AlertRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    elder_id: str
    ts: str
    alert_id: str
    risk_level: RiskLevel
    kind: AlertKind
    recipients: list[AlertRecipient] = Field(default_factory=list)
    message: str
    reasons: list[str] = Field(default_factory=list)
    trace: dict[str, Any] = Field(default_factory=dict)
    status: AlertStatus = "sent"
    publication_status: str = "not_attempted"
    sns_message_id: str | None = None
    idempotency_key: str | None = None
    acknowledged_by: str | None = None
    acknowledged_at: str | None = None
