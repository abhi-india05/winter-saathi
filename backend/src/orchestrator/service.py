from __future__ import annotations

from typing import Any

from common.agent import LLMAdapter, build_safe_fallback_contract, get_llm_adapter
from common.database import DatabaseAdapter, get_database
from common.embeddings import EmbeddingAdapter, get_embedding_adapter
from common.errors import ExternalServiceError, ValidationError
from common.escalation import dispatch_alert
from common.ids import new_session_id
from common.logging_config import get_logger
from common.memory import retrieve_relevant_memories, store_memory
from common.models import (
    AlertKind,
    CheckInAbandonRequest,
    CheckInRecord,
    CheckInTurnRequest,
    ConversationTurn,
    ElderProfile,
    ModelOutputContract,
)
from common.notifications import NotificationAdapter, get_notification_adapter
from common.prompts import build_conversation_messages, build_system_prompt
from common.redflags import detect_red_flags, evaluate_safety_rules
from common.speech import SpeechAdapter, get_speech_adapter
from common.time_utils import days_ago_utc_iso, utc_now_iso
from common.trends import compute_trends
from common.validation import validate_model_output
from common.weather import WeatherAdapter, get_weather_adapter
from orchestrator.schemas import CheckInTurnResponse

MAX_ELDER_TURNS = 6
logger = get_logger("winter_saathi.orchestrator")


def _build_opening_greeting(elder: ElderProfile, language: str) -> str:
    first_name = elder.name.split()[0]
    med = elder.medicines[0] if elder.medicines else None
    if language == "hi-IN":
        if med:
            return f"Namaste {first_name} ji. Aaj subah ki {med.purpose} wali goli, {med.name}, li aapne?"
        return f"Namaste {first_name} ji. Aaj aap kaisa mehsoos kar rahi hain?"
    if med:
        return f"Hello {first_name} ji. Did you take your {med.name} ({med.purpose}) medicine today?"
    return f"Hello {first_name} ji. How are you feeling today?"


def _find_resumable_session(
    elder_id: str, session_id: str | None, db: DatabaseAdapter
) -> CheckInRecord | None:
    if not session_id:
        return None
    recent = db.get_recent_checkins(elder_id=elder_id, limit=3)
    for item in recent:
        if item.session_id == session_id and item.status == "in_progress":
            return item
    return None


def _ensure_critical_112_instruction(reply_text: str, language: str, primary_contact: str) -> str:
    if "112" in reply_text:
        return reply_text
    if language == "hi-IN":
        return f"Yeh zaroori hai. Kripya baith jaiye aur 112 par call kijiye. Maine {primary_contact} ko bata diya hai."
    return f"This is urgent. Please sit down and call 112 right now. I am alerting {primary_contact} immediately."


def _determine_alert_kind(rule_flags: list[str]) -> AlertKind:
    if any(f.startswith("red_flag_") for f in rule_flags):
        return "red_flag"
    if any(f.startswith("combo_") for f in rule_flags):
        return "combination"
    return "symptom"


def process_checkin_turn(
    request: CheckInTurnRequest,
    elder: ElderProfile,
    correlation_id: str,
    db: DatabaseAdapter | None = None,
    llm: LLMAdapter | None = None,
    embedder: EmbeddingAdapter | None = None,
    weather_client: WeatherAdapter | None = None,
    speech_client: SpeechAdapter | None = None,
    notifier: NotificationAdapter | None = None,
) -> CheckInTurnResponse:
    database = db or get_database()
    llm_client = llm or get_llm_adapter()
    emb_client = embedder or get_embedding_adapter()
    weather_adapter = weather_client or get_weather_adapter()
    speech_adapter = speech_client or get_speech_adapter()
    notification_adapter = notifier or get_notification_adapter()

    language = request.language_override or elder.language
    now_iso = utc_now_iso()

    existing_session = _find_resumable_session(elder.elder_id, request.session_id, database)
    if existing_session is None:
        session_id = request.session_id or new_session_id()
        checkin = CheckInRecord(
            elder_id=elder.elder_id,
            ts=now_iso,
            session_id=session_id,
            status="in_progress",
            turns=[],
            extracted={},
            model_risk="low",
            risk_level="low",
            rule_flags=[],
            reasons=[],
            response_delay_sec=request.response_delay_sec,
            version=1,
        )
        expected_version = 0
    else:
        checkin = existing_session
        expected_version = checkin.version
        if checkin.response_delay_sec is None and request.response_delay_sec is not None:
            checkin.response_delay_sec = request.response_delay_sec

    if request.is_opening and not request.text.strip():
        history_start = days_ago_utc_iso(16)
        recent_checkins = database.list_checkins_range(elder_id=elder.elder_id, start_ts=history_start, limit=100)
        trends = compute_trends(elder=elder, checkins=recent_checkins)
        weather = weather_adapter.get_weather(elder.city, elder.lat, elder.lon)

        opening_query_parts = [f"daily check-in in {elder.city}"]
        if weather.available and weather.temp_c is not None and weather.temp_c <= 10.0:
            opening_query_parts.append("cold weather room warmth")
        if elder.conditions:
            opening_query_parts.append(f"conditions: {', '.join(elder.conditions)}")
        if elder.medicines:
            opening_query_parts.append(f"medicines: {', '.join(m.name for m in elder.medicines)}")
        retrieved_memories = retrieve_relevant_memories(
            elder_id=elder.elder_id,
            query_text=" | ".join(opening_query_parts),
            db=database,
            embedder=emb_client,
        )

        system_prompt = build_system_prompt(
            elder=elder,
            weather=weather,
            trends=trends,
            memories=retrieved_memories,
            language=language,
        )
        messages = build_conversation_messages(
            turns=list(checkin.turns),
            latest_elder_text="",
            turn_number=0,
            max_turns=MAX_ELDER_TURNS,
            is_opening=True,
        )

        greeting = ""
        used_opening_fallback = False
        try:
            raw_opening = llm_client.generate_turn(
                system_prompt=system_prompt,
                messages=messages,
                elder=elder,
                weather=weather,
                trends=trends,
                memories=retrieved_memories,
                existing_extracted=checkin.extracted,
                latest_text="",
                turn_number=0,
                language=language,
            )
            opening_contract, _ = validate_model_output(raw_opening, elder)
            greeting = opening_contract.next_reply
        except (ValidationError, ExternalServiceError, Exception) as exc:
            used_opening_fallback = True
            logger.warning(
                "llm_opening_turn_failed",
                correlation_id=correlation_id,
                elder_id=elder.elder_id,
                error_type=type(exc).__name__,
            )
            greeting = _build_opening_greeting(elder, language)

        checkin.turns.append(ConversationTurn(role="agent", text=greeting, ts=now_iso))
        if expected_version > 0:
            checkin.version += 1
        database.put_checkin(checkin, expected_version=expected_version)

        tts = speech_adapter.synthesize(
            elder_id=elder.elder_id,
            session_id=checkin.session_id,
            turn_index=len(checkin.turns),
            text=greeting,
            language=language,
        )
        return CheckInTurnResponse(
            elder_id=elder.elder_id,
            session_id=checkin.session_id,
            checkin_ts=checkin.ts,
            turn_number=0,
            max_turns=MAX_ELDER_TURNS,
            reply_text=greeting,
            audio_url=tts.audio_url,
            tts_provider=tts.provider,
            done=False,
            risk_level="low",
            model_risk="low",
            trace={
                "opening_turn": True,
                "used_fallback": used_opening_fallback,
                "retrieved_memories": [m.to_trace_dict() for m in retrieved_memories],
                "weather": weather.model_dump(),
            },
        )

    elder_text = request.text.strip()
    if not elder_text:
        raise ValidationError("Transcript text cannot be empty on a conversation turn.")

    history_start = days_ago_utc_iso(16)
    recent_checkins = database.list_checkins_range(elder_id=elder.elder_id, start_ts=history_start, limit=100)
    trends = compute_trends(elder=elder, checkins=recent_checkins)

    weather = weather_adapter.get_weather(elder.city, elder.lat, elder.lon)

    memory_query = elder_text
    if elder.conditions:
        memory_query = f"{elder_text} | conditions: {', '.join(elder.conditions)}"
    retrieved_memories = retrieve_relevant_memories(
        elder_id=elder.elder_id,
        query_text=memory_query,
        db=database,
        embedder=emb_client,
    )

    prior_turns = list(checkin.turns)
    elder_turn_count = sum(1 for t in prior_turns if t.role == "elder") + 1

    system_prompt = build_system_prompt(
        elder=elder,
        weather=weather,
        trends=trends,
        memories=retrieved_memories,
        language=language,
    )
    messages = build_conversation_messages(
        turns=prior_turns,
        latest_elder_text=elder_text,
        turn_number=elder_turn_count,
        max_turns=MAX_ELDER_TURNS,
    )

    primary_contact = (
        sorted(elder.contacts, key=lambda c: c.priority)[0].name if elder.contacts else "your family"
    )

    contract: ModelOutputContract | None = None
    dropped_meds: list[str] = []
    llm_attempts = 0
    used_fallback = False
    llm_error_note: str | None = None

    for attempt in (1, 2):
        llm_attempts = attempt
        try:
            raw_reply = llm_client.generate_turn(
                system_prompt=system_prompt,
                messages=messages,
                elder=elder,
                weather=weather,
                trends=trends,
                memories=retrieved_memories,
                existing_extracted=checkin.extracted,
                latest_text=elder_text,
                turn_number=elder_turn_count,
                language=language,
            )
            contract, dropped_meds = validate_model_output(raw_reply, elder)
            break
        except (ValidationError, ExternalServiceError, Exception) as exc:
            llm_error_note = str(exc)
            logger.warning(
                "llm_turn_attempt_failed",
                correlation_id=correlation_id,
                elder_id=elder.elder_id,
                attempt=attempt,
                error_type=type(exc).__name__,
            )

    if contract is None:
        used_fallback = True
        pre_flags, _, _, _ = detect_red_flags(elder_text)
        contract = build_safe_fallback_contract(
            language=language,
            has_red_flag=bool(pre_flags),
            primary_contact=primary_contact,
        )

    session_elder_texts = [t.text for t in prior_turns if t.role == "elder"] + [elder_text]
    safety = evaluate_safety_rules(
        transcript=elder_text,
        contract=contract,
        elder=elder,
        weather=weather,
        session_elder_texts=session_elder_texts,
    )

    final_risk = safety.final_risk
    reply_text = contract.next_reply
    conversation_complete = contract.conversation_complete or elder_turn_count >= MAX_ELDER_TURNS

    if final_risk == "critical":
        conversation_complete = True
        reply_text = _ensure_critical_112_instruction(reply_text, language, primary_contact)

    memory_summary = contract.memory_summary.strip()
    memory_tags = list(contract.memory_tags)
    if conversation_complete and not memory_summary:
        reason_str = "; ".join(safety.reasons[:3]) if safety.reasons else "Routine daily check-in completed."
        memory_summary = f"Check-in completed with {final_risk} risk: {reason_str}"
    if conversation_complete and not memory_tags:
        memory_tags = [s.name.lower().replace(" ", "_") for s in contract.symptoms] or ["daily_checkin"]
        if any(f.startswith("red_flag_") for f in safety.rule_flags):
            memory_tags.append("red_flag")

    checkin.turns.append(ConversationTurn(role="elder", text=elder_text, ts=now_iso))
    checkin.turns.append(ConversationTurn(role="agent", text=reply_text, ts=utc_now_iso()))

    checkin.extracted = contract.model_dump()
    checkin.model_risk = safety.model_risk
    checkin.risk_level = final_risk
    checkin.rule_flags = safety.rule_flags
    checkin.reasons = safety.reasons
    checkin.status = "complete" if conversation_complete else "in_progress"

    trace: dict[str, Any] = {
        "profile_facts": {
            "name": elder.name,
            "age": elder.age,
            "city": elder.city,
            "conditions": elder.conditions,
            "medicines": [
                {"name": m.name, "dose": m.dose, "time": m.time, "purpose": m.purpose}
                for m in elder.medicines
            ],
        },
        "extracted_facts": {
            "symptoms": [s.model_dump() for s in contract.symptoms],
            "medicines": [m.model_dump() for m in contract.medicines],
            "mood": contract.mood,
            "room_warm": contract.room_warm,
            "dropped_unknown_medicines": dropped_meds,
        },
        "memory_ids": [m.record.ts for m in retrieved_memories],
        "memories_retrieved": [m.to_trace_dict() for m in retrieved_memories],
        "trend": trends.model_dump(),
        "weather": weather.model_dump(),
        "safety_evaluation": {
            "model_risk": safety.model_risk,
            "red_flag_risk": safety.red_flag_risk,
            "combination_risk": safety.combination_risk,
            "final_risk": safety.final_risk,
            "rule_flags": safety.rule_flags,
            "suppressed_mentions": safety.suppressed_mentions,
            "llm_attempts": llm_attempts,
            "used_fallback": used_fallback,
            "llm_error": llm_error_note if used_fallback else None,
        },
        "trigger_excerpts": [
            {"role": t.role, "text": t.text, "ts": t.ts}
            for t in checkin.turns[-4:]
        ],
    }
    checkin.trace = trace

    alert_record = None
    if conversation_complete and final_risk in {"moderate", "high", "critical"}:
        alert_kind = _determine_alert_kind(safety.rule_flags)
        alert_record = dispatch_alert(
            elder=elder,
            risk_level=final_risk,
            kind=alert_kind,
            reasons=safety.reasons or [f"Check-in assessed as {final_risk} risk."],
            trace=trace,
            idempotency_key=f"checkin:{elder.elder_id}:{checkin.session_id}:{final_risk}",
            db=database,
            notifier=notification_adapter,
        )
        if alert_record is not None:
            checkin.alert_id = alert_record.alert_id
            checkin.trace["notification_attempt"] = alert_record.trace.get("notification_attempt")

    if expected_version > 0:
        checkin.version += 1
    database.put_checkin(checkin, expected_version=expected_version)

    if conversation_complete:
        store_memory(
            elder_id=elder.elder_id,
            ts=checkin.ts,
            summary=memory_summary,
            tags=memory_tags,
            risk_level=final_risk,
            db=database,
            embedder=emb_client,
        )

    tts = speech_adapter.synthesize(
        elder_id=elder.elder_id,
        session_id=checkin.session_id,
        turn_index=len(checkin.turns),
        text=reply_text,
        language=language,
    )

    logger.info(
        "checkin_turn_processed",
        correlation_id=correlation_id,
        elder_id=elder.elder_id,
        session_id=checkin.session_id,
        turn_number=elder_turn_count,
        done=conversation_complete,
        model_risk=safety.model_risk,
        final_risk=final_risk,
        rule_flags=safety.rule_flags,
        alert_id=checkin.alert_id,
        used_fallback=used_fallback,
    )

    return CheckInTurnResponse(
        elder_id=elder.elder_id,
        session_id=checkin.session_id,
        checkin_ts=checkin.ts,
        turn_number=elder_turn_count,
        max_turns=MAX_ELDER_TURNS,
        reply_text=reply_text,
        audio_url=tts.audio_url,
        tts_provider=tts.provider,
        done=conversation_complete,
        risk_level=final_risk,
        model_risk=safety.model_risk,
        rule_flags=safety.rule_flags,
        reasons=safety.reasons,
        call_emergency_112=(final_risk == "critical"),
        family_notified=bool(alert_record and alert_record.status == "sent"),
        alert_id=alert_record.alert_id if alert_record else None,
        alert_status=alert_record.status if alert_record else None,
        trace=checkin.trace,
    )


def abandon_checkin(
    request: CheckInAbandonRequest,
    elder: ElderProfile,
    correlation_id: str,
    db: DatabaseAdapter | None = None,
) -> dict[str, Any]:
    database = db or get_database()
    existing = _find_resumable_session(elder.elder_id, request.session_id, database)
    now_iso = utc_now_iso()
    if existing is None:
        checkin = CheckInRecord(
            elder_id=elder.elder_id,
            ts=now_iso,
            session_id=request.session_id or new_session_id(),
            status="abandoned",
            risk_level="low",
            reasons=[f"Check-in abandoned: {request.reason}"],
            version=1,
        )
        database.put_checkin(checkin, expected_version=0)
    else:
        expected_v = existing.version
        existing.status = "abandoned"
        existing.reasons.append(f"Check-in abandoned: {request.reason}")
        existing.version += 1
        database.put_checkin(existing, expected_version=expected_v)
        checkin = existing

    logger.info(
        "checkin_abandoned",
        correlation_id=correlation_id,
        elder_id=elder.elder_id,
        session_id=checkin.session_id,
        reason=request.reason,
    )
    return {
        "elder_id": elder.elder_id,
        "session_id": checkin.session_id,
        "status": checkin.status,
        "checkin_ts": checkin.ts,
    }
