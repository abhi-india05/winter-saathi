from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Literal, Protocol, cast

from common.aws_clients import get_boto_client
from common.config import get_settings
from common.errors import ExternalServiceError
from common.memory import RetrievedMemory
from common.models import (
    ElderProfile,
    EscalationInstruction,
    ExtractedMedicine,
    ExtractedSymptom,
    ModelOutputContract,
    MoodLevel,
    RiskLevel,
    TrendStats,
    WeatherContext,
)
from common.redflags import detect_red_flags


class LLMAdapter(Protocol):
    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str: ...


class BedrockClaudeAdapter:
    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str:
        settings = get_settings()
        client = get_boto_client("bedrock-runtime", settings.aws_region)

        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 500,
            "temperature": 0.2,
            "system": system_prompt,
            "messages": messages,
        }
        invoke_kwargs: dict[str, Any] = {
            "modelId": settings.bedrock_model_id,
            "body": json.dumps(request_body),
            "contentType": "application/json",
            "accept": "application/json",
        }
        if settings.guardrail_id:
            invoke_kwargs["guardrailIdentifier"] = settings.guardrail_id
            invoke_kwargs["guardrailVersion"] = settings.guardrail_version or "DRAFT"

        try:
            response = client.invoke_model(**invoke_kwargs)
            raw = json.loads(response["body"].read().decode("utf-8"))
        except Exception as exc:
            raise ExternalServiceError(f"Bedrock invocation failed: {exc}") from exc

        content_blocks = raw.get("content") or []
        text_parts = [
            str(block.get("text", ""))
            for block in content_blocks
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if not text_parts:
            raise ExternalServiceError("Bedrock returned empty content.")
        return "\n".join(text_parts).strip()


def _http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw_body = resp.read().decode("utf-8")
            parsed = json.loads(raw_body)
            if not isinstance(parsed, dict):
                raise ExternalServiceError("LLM endpoint returned non-object JSON.")
            return parsed
    except urllib.error.HTTPError as exc:
        err_detail = exc.read().decode("utf-8", errors="ignore")[:300]
        raise ExternalServiceError(f"LLM HTTP {exc.code}: {err_detail}") from exc
    except Exception as exc:
        raise ExternalServiceError(f"LLM request failed: {exc}") from exc


class OpenAILLMAdapter:
    """OpenAI / OpenAI-compatible chat completions adapter."""

    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str:
        settings = get_settings()
        if not settings.openai_api_key:
            raise ExternalServiceError("OPENAI_API_KEY is not configured.")
        full_messages = [{"role": "system", "content": system_prompt}, *messages]
        payload: dict[str, Any] = {
            "model": settings.openai_model,
            "temperature": 0.3,
            "max_tokens": 500,
            "response_format": {"type": "json_object"},
            "messages": full_messages,
        }
        raw = _http_post_json(
            f"{settings.openai_base_url}/chat/completions",
            payload,
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.openai_api_key}",
            },
        )
        choices = raw.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            raise ExternalServiceError("OpenAI returned no choices.")
        content = str((choices[0].get("message") or {}).get("content") or "").strip()
        if not content:
            raise ExternalServiceError("OpenAI returned empty content.")
        return content


class GeminiLLMAdapter:
    """Google Gemini generateContent adapter."""

    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str:
        settings = get_settings()
        if not settings.gemini_api_key:
            raise ExternalServiceError("GEMINI_API_KEY is not configured.")
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
        ]
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 500,
                "responseMimeType": "application/json",
            },
        }
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        raw = _http_post_json(url, payload, {"Content-Type": "application/json"})
        candidates = raw.get("candidates") or []
        if not candidates or not isinstance(candidates[0], dict):
            raise ExternalServiceError("Gemini returned no candidates.")
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text_parts = [str(p.get("text", "")) for p in parts if isinstance(p, dict)]
        content = "\n".join(text_parts).strip()
        if not content:
            raise ExternalServiceError("Gemini returned empty content.")
        return content


class AnthropicLLMAdapter:
    """Direct Anthropic Messages API adapter."""

    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise ExternalServiceError("ANTHROPIC_API_KEY is not configured.")
        payload: dict[str, Any] = {
            "model": settings.anthropic_model,
            "max_tokens": 500,
            "temperature": 0.3,
            "system": system_prompt,
            "messages": messages,
        }
        raw = _http_post_json(
            "https://api.anthropic.com/v1/messages",
            payload,
            {
                "Content-Type": "application/json",
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        blocks = raw.get("content") or []
        text_parts = [
            str(b.get("text", ""))
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "text"
        ]
        content = "\n".join(text_parts).strip()
        if not content:
            raise ExternalServiceError("Anthropic returned empty content.")
        return content


class OllamaLLMAdapter:
    """Local Ollama chat adapter for open-weight models."""

    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str:
        settings = get_settings()
        if not settings.ollama_model:
            raise ExternalServiceError("OLLAMA_MODEL is not configured.")
        payload: dict[str, Any] = {
            "model": settings.ollama_model,
            "stream": False,
            "format": "json",
            "messages": [{"role": "system", "content": system_prompt}, *messages],
        }
        raw = _http_post_json(
            f"{settings.ollama_base_url}/api/chat",
            payload,
            {"Content-Type": "application/json"},
        )
        content = str((raw.get("message") or {}).get("content") or "").strip()
        if not content:
            raise ExternalServiceError("Ollama returned empty content.")
        return content


def _merge_extracted(
    existing: dict[str, Any],
    elder: ElderProfile,
    latest_text: str,
) -> tuple[
    list[ExtractedSymptom],
    list[ExtractedMedicine],
    MoodLevel,
    bool | None,
]:
    lower = latest_text.lower()
    symptoms_by_name: dict[str, ExtractedSymptom] = {}
    for s in existing.get("symptoms") or []:
        if isinstance(s, dict) and s.get("name"):
            symptoms_by_name[str(s["name"]).lower()] = ExtractedSymptom.model_validate(s)

    meds_by_name: dict[str, ExtractedMedicine] = {}
    for m in existing.get("medicines") or []:
        if isinstance(m, dict) and m.get("name"):
            meds_by_name[str(m["name"]).lower()] = ExtractedMedicine.model_validate(m)

    _MOOD_VALUES = ("low", "ok", "good")
    mood: MoodLevel = "ok"
    existing_mood = str(existing.get("mood") or "ok")
    if existing_mood in _MOOD_VALUES:
        mood = cast(MoodLevel, existing_mood)
    room_warm: bool | None = existing.get("room_warm")

    primary_med = elder.medicines[0].name if elder.medicines else None
    missed_cue = bool(
        re.search(r"\b(missed|forgot|skipped|nahi li|nahin li|bhool|bhul|nahi khayi|didn't take)\b|भूल|नहीं ली", lower)
    )
    taken_cue = bool(
        re.search(r"\b(taken|took|had my|liya|le li|le liya|kha li|haan|yes|all medicines|sab goli)\b|ले ली|हाँ", lower)
    )

    mentioned_any_med = False
    for med in elder.medicines:
        med_key = med.name.lower()
        first_tok = med_key.split()[0]
        if med_key in lower or first_tok in lower or (
            ("bp" in med.purpose.lower() or "pressure" in med.purpose.lower())
            and re.search(r"\b(bp|blood pressure|goli|tablet)\b", lower)
        ):
            mentioned_any_med = True
            if missed_cue:
                meds_by_name[med_key] = ExtractedMedicine(name=med.name, status="missed")
            elif taken_cue:
                meds_by_name[med_key] = ExtractedMedicine(name=med.name, status="taken")

    if not mentioned_any_med and primary_med:
        if missed_cue and not meds_by_name:
            meds_by_name[primary_med.lower()] = ExtractedMedicine(name=primary_med, status="missed")
        elif taken_cue and not meds_by_name:
            meds_by_name[primary_med.lower()] = ExtractedMedicine(name=primary_med, status="taken")

    def _mentioned_positively(pattern: str) -> bool:
        m = re.search(pattern, lower)
        if not m:
            return False
        window_after = lower[m.end() : m.end() + 24]
        window_before = lower[max(0, m.start() - 20) : m.start()]
        if re.search(r"^\s*(?:toh\s+)?(?:nahi|nahin|नहीं)\b", window_after):
            return False
        return not re.search(r"\b(?:no|not|without|nahi|nahin)\s*$", window_before)

    symptom_catalog: list[tuple[str, str, Literal["mild", "moderate", "severe"]]] = [
        ("chest heaviness", r"(?:seena\s*bhaari|seene?\s*mein\s*(?:dard|bhaari)|chest\s*(?:heaviness|pain|tightness)|सीना\s*भारी)", "severe"),
        ("dizziness", r"(?:dizziness|dizzy|chakkar|चक्कर|lightheaded)", "moderate"),
        ("cough", r"(?:cough|khansi|खांसी)", "mild"),
        ("knee pain", r"(?:knee\s*pain|ghutne?\s*(?:mein|me)?\s*dard)", "mild"),
        ("breathlessness", r"(?:saans|breathless|short\s*of\s*breath)", "moderate"),
        ("headache", r"(?:headache|sir\s*dard)", "mild"),
    ]
    for sym_name, pat, sev in symptom_catalog:
        if _mentioned_positively(pat):
            symptoms_by_name[sym_name] = ExtractedSymptom(name=sym_name, severity=sev, new=True)

    if re.search(r"(?:room\s*(?:is\s*)?(?:cold|chilly|not\s*warm|unheated)|kamra\s+(?:\w+\s+){0,2}(?:thanda|garam\s*nahi)|heater\s*(?:nahi|off|band)|बहुत\s*ठंड|कमरा\s*ठंडा|thand\s*lag\s*rahi)", lower):
        room_warm = False
    elif re.search(r"(?:room\s*(?:is\s*)?(?:warm|cozy|heated)|kamra\s*garam|heater\s*(?:on|chalu)|कमरा\s*गर्म)", lower):
        room_warm = True

    if re.search(r"(?:low|sad|lonely|udaas|akela|tired|thakan|not\s*good|theek\s*nahi|उदास)", lower):
        mood = "low"
    elif re.search(r"(?:good|great|happy|fine|theek\s*hoon|accha|achha|bilkul\s*theek|बढ़िया|ठीक\s*हूं)", lower):
        mood = "good"

    return list(symptoms_by_name.values()), list(meds_by_name.values()), mood, room_warm


class LocalDeterministicLLMAdapter:
    """Deterministic local development LLM adapter (AWS_MODE=mock only)."""

    def generate_turn(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        elder: ElderProfile,
        weather: WeatherContext,
        trends: TrendStats,
        memories: list[RetrievedMemory],
        existing_extracted: dict[str, Any],
        latest_text: str,
        turn_number: int,
        language: str,
    ) -> str:
        symptoms, meds, mood, room_warm = _merge_extracted(existing_extracted, elder, latest_text)
        lower = latest_text.lower()
        first_name = elder.name.split()[0]
        is_hi = language == "hi-IN"

        if turn_number == 0:
            recent_mem = memories[0] if memories else None
            if recent_mem and recent_mem.record.risk_level in {"moderate", "high", "critical"}:
                reply = (
                    f"Namaste {first_name} ji. Pichhle check-in ke baad aaj aap kaisa mehsoos kar rahi hain?"
                    if is_hi
                    else f"Hello {first_name} ji. Following up on your last check-in, how are you feeling today?"
                )
            elif weather.available and weather.temp_c is not None and weather.temp_c <= 10.0:
                reply = (
                    f"Namaste {first_name} ji. Aaj {elder.city} mein kaafi thand hai, kya aapka kamra garam hai?"
                    if is_hi
                    else f"Hello {first_name} ji. It is chilly in {elder.city} today—is your room warm and comfortable?"
                )
            elif elder.medicines:
                med0 = elder.medicines[0]
                reply = (
                    f"Namaste {first_name} ji. Aaj subah ki {med0.purpose} wali goli, {med0.name}, li aapne?"
                    if is_hi
                    else f"Hello {first_name} ji. Did you take your {med0.name} ({med0.purpose}) medicine today?"
                )
            else:
                reply = (
                    f"Namaste {first_name} ji. Aaj aap kaisa mehsoos kar rahi hain?"
                    if is_hi
                    else f"Hello {first_name} ji. How are you feeling today?"
                )
            contract = ModelOutputContract(
                symptoms=[],
                medicines=[],
                mood="ok",
                room_warm=None,
                risk_level="low",
                reasons=[],
                next_reply=reply,
                conversation_complete=False,
                escalate=EscalationInstruction(needed=False, to="family", message=""),
                memory_summary="",
                memory_tags=[],
            )
            return contract.model_dump_json()

        primary_contact = sorted(elder.contacts, key=lambda c: c.priority)[0].name if elder.contacts else "family"

        fired_flags, fired_reasons, _, needs_clarification = detect_red_flags(latest_text)
        if fired_flags:
            reply = (
                f"Yeh zaroori hai. Kripya baith jaiye aur 112 par call kijiye. Maine {primary_contact} ko bata diya hai."
                if is_hi
                else f"This is urgent. Please sit down and call 112 now. I am alerting {primary_contact} right away."
            )
            summary = f"Reported {fired_reasons[0].lower()} during check-in."
            tags = ["red_flag"] + [s.name.replace(" ", "_") for s in symptoms[:3]]
            if any(m.status == "missed" for m in meds):
                tags.append("missed_medicine")
            contract = ModelOutputContract(
                symptoms=symptoms,
                medicines=meds,
                mood="low" if mood == "ok" else mood,
                room_warm=room_warm,
                risk_level="critical",
                reasons=fired_reasons,
                next_reply=reply,
                conversation_complete=True,
                escalate=EscalationInstruction(
                    needed=True,
                    to="emergency",
                    message=f"{elder.name} reported a red-flag symptom and was instructed to call 112.",
                ),
                memory_summary=summary,
                memory_tags=tags,
            )
            return contract.model_dump_json()

        ambiguous = needs_clarification or bool(
            re.search(r"\b(ajeeb|pata nahi|weird|something off|kuch theek nahi|confused maybe|thoda ajeeb)\b", lower)
            and not symptoms
            and not meds
        )
        if ambiguous and turn_number < 6:
            reply = (
                "Kripya thoda aur batayein, kya aapko koi dard, chakkar ya saans ki dikkat ho rahi hai?"
                if is_hi
                else "Could you tell me a little more? Are you feeling any pain, dizziness, or breathing trouble?"
            )
            contract = ModelOutputContract(
                symptoms=symptoms,
                medicines=meds,
                mood=mood,
                room_warm=room_warm,
                risk_level="low",
                reasons=["Unclear response; requested gentle clarification."],
                next_reply=reply,
                conversation_complete=False,
                escalate=EscalationInstruction(needed=False, to="family", message=""),
                memory_summary="",
                memory_tags=[],
            )
            return contract.model_dump_json()

        recalled_dizziness = any(
            "dizziness" in m.record.summary.lower() or "dizziness" in m.record.tags
            for m in memories
        )

        has_med_info = len(meds) > 0
        has_symptom_or_fine = len(symptoms) > 0 or bool(
            re.search(r"\b(fine|theek|no pain|no symptoms|sab theek|good|accha|achha|koi dikkat nahi)\b", lower)
        )
        all_normal_one_shot = bool(
            re.search(r"\b(fine|sab theek|all good|feeling good|doing well)\b", lower)
            and has_med_info
            and room_warm is not None
        )

        done = all_normal_one_shot or turn_number >= 5 or (
            has_med_info and has_symptom_or_fine and room_warm is not None and turn_number >= 2
        )

        risk: RiskLevel = "low"
        reasons: list[str] = []
        if any(m.status == "missed" for m in meds):
            reasons.append("Scheduled medicine missed today")
        if symptoms:
            reasons.append(f"Reported symptom: {', '.join(s.name for s in symptoms)}")
        if room_warm is False:
            reasons.append("Room reported as cold/unheated")
        if any(m.status == "missed" for m in meds) and any(s.name == "dizziness" for s in symptoms) or len(symptoms) >= 2 or (symptoms and mood == "low"):
            risk = "moderate"

        reply = ""
        if not done:
            if not has_med_info and elder.medicines:
                med0 = elder.medicines[0]
                reply = (
                    f"Namaste {first_name} ji. Aaj subah ki {med0.name} goli li aapne?"
                    if is_hi
                    else f"Hello {first_name} ji. Did you take your {med0.name} medicine today?"
                )
            elif not has_symptom_or_fine:
                if recalled_dizziness:
                    reply = (
                        "Koi baat nahi. Do din pehle aapko chakkar aaye the. Aaj kaisa lag raha hai?"
                        if is_hi
                        else "That is okay. You felt dizzy two days ago. How are you feeling today?"
                    )
                else:
                    reply = (
                        "Aaj tabiyat kaisi hai? Koi takleef, khansi ya chakkar toh nahi?"
                        if is_hi
                        else "How are you feeling today? Any cough, dizziness, or discomfort?"
                    )
            elif room_warm is None:
                reply = (
                    "Bahar kaafi thand hai. Kya aapka kamra aaj garam hai?"
                    if is_hi
                    else "It is cold outside today. Is your room warm and comfortable?"
                )
            else:
                done = True

        if done:
            reply = (
                f"Dhanyavaad {first_name} ji. Apna khayal rakhiye aur garam rahiye."
                if is_hi
                else f"Thank you {first_name} ji. Please stay warm and take good care today."
            )
            sym_text = ", ".join(s.name for s in symptoms) if symptoms else "no symptoms"
            med_text = (
                ", ".join(f"{m.name} ({m.status})" for m in meds)
                if meds
                else "medicines not explicitly confirmed"
            )
            room_text = (
                "room was warm"
                if room_warm is True
                else ("room was cold" if room_warm is False else "room warmth unknown")
            )
            summary = f"Reported {sym_text}; {med_text}; {room_text}; mood {mood}."
            tags = [s.name.replace(" ", "_") for s in symptoms]
            if any(m.status == "missed" for m in meds):
                tags.append("missed_medicine")
            if room_warm is False:
                tags.append("cold_room")
            if not tags:
                tags.append("normal_checkin")

            contract = ModelOutputContract(
                symptoms=symptoms,
                medicines=meds,
                mood=mood,
                room_warm=room_warm,
                risk_level=risk,
                reasons=reasons,
                next_reply=reply,
                conversation_complete=True,
                escalate=EscalationInstruction(
                    needed=risk != "low",
                    to="family",
                    message="; ".join(reasons) if reasons else "",
                ),
                memory_summary=summary,
                memory_tags=tags,
            )
            return contract.model_dump_json()

        contract = ModelOutputContract(
            symptoms=symptoms,
            medicines=meds,
            mood=mood,
            room_warm=room_warm,
            risk_level=risk,
            reasons=reasons,
            next_reply=reply,
            conversation_complete=False,
            escalate=EscalationInstruction(needed=False, to="family", message=""),
            memory_summary="",
            memory_tags=[],
        )
        return contract.model_dump_json()


def build_safe_fallback_contract(language: str, has_red_flag: bool, primary_contact: str) -> ModelOutputContract:
    is_hi = language == "hi-IN"
    if has_red_flag:
        reply = (
            f"Yeh zaroori hai. Kripya baith jaiye aur 112 par call kijiye. Maine {primary_contact} ko bata diya hai."
            if is_hi
            else f"This is urgent. Please sit down and call 112 immediately. I have notified {primary_contact}."
        )
        return ModelOutputContract(
            symptoms=[],
            medicines=[],
            mood="low",
            room_warm=None,
            risk_level="critical",
            reasons=["Model unavailable; deterministic safety engine detected red flag."],
            next_reply=reply,
            conversation_complete=True,
            escalate=EscalationInstruction(
                needed=True,
                to="emergency",
                message="Deterministic safety fallback triggered critical alert.",
            ),
            memory_summary="Check-in completed via safety fallback due to red-flag symptom.",
            memory_tags=["safety_fallback", "red_flag"],
        )

    reply = (
        "Maaf kijiye, mujhe thoda waqt laga. Kya aap theek hain? Koi takleef toh nahi hai?"
        if is_hi
        else "I am sorry for the delay. Are you feeling okay right now? Any discomfort?"
    )
    return ModelOutputContract(
        symptoms=[],
        medicines=[],
        mood="ok",
        room_warm=None,
        risk_level="low",
        reasons=["Model unavailable; used safe deterministic fallback reply."],
        next_reply=reply,
        conversation_complete=False,
        escalate=EscalationInstruction(needed=False, to="family", message=""),
        memory_summary="",
        memory_tags=[],
    )


_LLM_ADAPTER: LLMAdapter | None = None


def get_llm_adapter() -> LLMAdapter:
    global _LLM_ADAPTER
    if _LLM_ADAPTER is None:
        settings = get_settings()
        provider = settings.llm_provider
        if provider == "bedrock":
            _LLM_ADAPTER = BedrockClaudeAdapter()
        elif provider == "openai":
            _LLM_ADAPTER = OpenAILLMAdapter()
        elif provider == "gemini":
            _LLM_ADAPTER = GeminiLLMAdapter()
        elif provider == "anthropic":
            _LLM_ADAPTER = AnthropicLLMAdapter()
        elif provider == "ollama":
            _LLM_ADAPTER = OllamaLLMAdapter()
        elif provider == "mock":
            _LLM_ADAPTER = LocalDeterministicLLMAdapter()
        else:
            # auto: prefer real LLM provider whenever configured
            if not settings.is_mock:
                _LLM_ADAPTER = BedrockClaudeAdapter()
            elif settings.openai_api_key:
                _LLM_ADAPTER = OpenAILLMAdapter()
            elif settings.gemini_api_key:
                _LLM_ADAPTER = GeminiLLMAdapter()
            elif settings.anthropic_api_key:
                _LLM_ADAPTER = AnthropicLLMAdapter()
            elif settings.ollama_model:
                _LLM_ADAPTER = OllamaLLMAdapter()
            else:
                _LLM_ADAPTER = LocalDeterministicLLMAdapter()
    return _LLM_ADAPTER


def set_llm_adapter_override(adapter: LLMAdapter | None) -> None:
    global _LLM_ADAPTER
    _LLM_ADAPTER = adapter
