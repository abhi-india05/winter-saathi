from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from common.models import RiskLevel


class CheckInTurnResponse(BaseModel):
    elder_id: str
    session_id: str
    checkin_ts: str
    turn_number: int
    max_turns: int = 6
    reply_text: str
    audio_url: str | None = None
    tts_provider: str = "browser_fallback"
    done: bool
    risk_level: RiskLevel
    model_risk: RiskLevel
    rule_flags: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    call_emergency_112: bool = False
    family_notified: bool = False
    alert_id: str | None = None
    alert_status: str | None = None
    trace: dict[str, Any] = Field(default_factory=dict)
