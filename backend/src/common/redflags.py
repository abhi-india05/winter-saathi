from __future__ import annotations

import re
from dataclasses import dataclass, field

from common.models import (
    ElderProfile,
    ModelOutputContract,
    RiskLevel,
    WeatherContext,
    max_risk,
    raise_risk_by_one,
)

_CLAUSE_SPLIT_RE = re.compile(
    r"(?:[,;.\n!?।]+|\b(?:but|however|although|yet|lekin|magar|phir bhi)\b|लेकिन|मगर)",
    re.IGNORECASE,
)

_NEGATION_RE = re.compile(
    r"(?:\b(?:no|not|never|don't|dont|do not|didn't|didnt|without|none|nahi|nahin|naheen|na|mat|bilkul nahi|toh nahi)\b|नहीं|नही|बिलकुल नहीं)",
    re.IGNORECASE,
)

_HISTORICAL_RE = re.compile(
    r"(?:\b(?:last year|years ago|months ago|weeks ago|used to|in 20\d\d|pichle saal|saal pehle|mahine pehle|pehle hota tha|bachpan mein|long ago)\b|पिछले साल|साल पहले|पहले होता था)",
    re.IGNORECASE,
)

_PRESENT_RE = re.compile(
    r"(?:\b(?:today|now|right now|currently|still|aaj|abhi|is waqt|lag raha|lag rahi|ho raha|ho rahi|aa raha|aa rahi|feeling|having)\b|आज|अभी|लग रहा|लग रही|हो रहा|हो रही)",
    re.IGNORECASE,
)

_THIRD_PERSON_RE = re.compile(
    r"(?:\b(?:my neighbour|my neighbor|neighbour|neighbor|padosi|my friend|mera dost|meri saheli|my son|my daughter|mere bete|meri beti|my husband|my wife|unhe|unko|usko|unki|uski|someone else|relative|rishtedar)\b|पड़ोसी|मेरे दोस्त|मेरे बेटे|मेरी बेटी|उन्हें|उसको)",
    re.IGNORECASE,
)

_FIRST_PERSON_RE = re.compile(
    r"(?:\b(?:i |i'm|im |i have|my (?!neighbour|neighbor|friend|son|daughter|husband|wife|brother|sister|relative)|me |mujhe|mera (?!dost|beta)|mere (?!bete|dost)|meri (?!beti|saheli)|main |apne|khud)\b|मुझे|मैं)",
    re.IGNORECASE,
)

_UNCERTAINTY_RE = re.compile(
    r"(?:\b(?:maybe|not sure|shayad|pata nahi|probably|might be|just heard|watched on tv|news mein)\b|शायद|पता नहीं)",
    re.IGNORECASE,
)

_RED_FLAG_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "red_flag_chest_pain_or_heaviness",
        "Reported active chest pain or chest heaviness",
        re.compile(
            r"(?:chest\s*(?:pain|heaviness|tightness|pressure|ache)|"
            r"heavy\s*(?:feeling\s+in\s+)?chest|"
            r"seene?\s*(?:mein|me|m)?\s*(?:dard|bhaari|bhari|bharipan|jakdan|jalan)|"
            r"seena\s*(?:bhaari|bhari|tight|dard)|"
            r"chhati\s*(?:mein|me)?\s*(?:dard|bhaari|bhari)|"
            r"सीने\s*में\s*(?:दर्द|भारीपन|जकड़न)|सीना\s*भारी|छाती\s*में\s*दर्द)",
            re.IGNORECASE,
        ),
    ),
    (
        "red_flag_severe_breathlessness",
        "Reported severe breathlessness or inability to breathe",
        re.compile(
            r"(?:severe\s+breathlessness|cannot\s+breathe|can't\s+breathe|cant\s+breathe|"
            r"unable\s+to\s+breathe|gasping\s+for\s+air|short\s+of\s+breath\s+badly|"
            r"saans\s*(?:nahi|nahin|bilkul\s+nahi|lene\s+mein\s+bahut\s+dikkat|phool\s+rahi\s+bahut|ruk\s+rahi)|"
            r"dam\s*ghut\s*raha|"
            r"सांस\s*(?:नहीं\s*आ\s*रही|लेने\s*में\s*तकलीफ|फूल\s*रही)|दम\s*घुट\s*रहा)",
            re.IGNORECASE,
        ),
    ),
    (
        "red_flag_fainting",
        "Reported fainting or loss of consciousness",
        re.compile(
            r"(?:fainted|passed\s+out|lost\s+consciousness|blacked\s+out|"
            r"behosh|chakkar\s+aake?\s+gir|behoshi|"
            r"बेहोश|चक्कर\s*आकर\s*गिर)",
            re.IGNORECASE,
        ),
    ),
    (
        "red_flag_fall_with_injury",
        "Reported a fall with injury",
        re.compile(
            r"(?:(?:fell|fall|fallen|gir\s+gayi|gir\s+gaya|gir\s+padi|फिसल\s*कर\s*गिर|गिर\s*गई|गिर\s*गया)"
            r".{0,45}"
            r"(?:hurt|injur|bleed|blood|fracture|head|hit|swollen|chot|khoon|sar\s+par|haddi|चोट|खून|सिर)|"
            r"(?:chot|khoon|bleeding|injur|head\s+injury)"
            r".{0,35}"
            r"(?:fell|fall|gir\s+gayi|gir\s+gaya|गिर))",
            re.IGNORECASE,
        ),
    ),
    (
        "red_flag_acute_confusion",
        "Reported sudden confusion or disorientation",
        re.compile(
            r"(?:disoriented|don't\s+know\s+where\s+i\s+am|sudden\s+confusion|very\s+confused|"
            r"behki\s+behki|pata\s+nahi\s+kahan\s+hoon|samajh\s+nahi\s+aa\s+raha\s+kahan|"
            r"पता\s*नहीं\s*कहां\s*हूं|भ्रम\s*हो\s*रहा)",
            re.IGNORECASE,
        ),
    ),
    (
        "red_flag_severe_vomiting",
        "Reported severe or persistent vomiting",
        re.compile(
            r"(?:severe\s+vomiting|vomiting\s+blood|non[- ]?stop\s+vomiting|continuous\s+vomiting|"
            r"lagatar\s+ulti|bahut\s+ulti|khoon\s+ki\s+ulti|baar\s+baar\s+ulti|"
            r"लगातार\s*उल्टी|खून\s*की\s*उल्टी)",
            re.IGNORECASE,
        ),
    ),
]

_BP_MED_KEYWORDS = (
    "blood pressure",
    "hypertension",
    "bp",
    "amlodipine",
    "atenolol",
    "losartan",
    "telmisartan",
    "ramipril",
    "enalapril",
    "metoprolol",
    "olmesartan",
    "nifedipine",
)

_DIZZINESS_KEYWORDS = ("dizziness", "dizzy", "chakkar", "चक्कर", "lightheaded", "vertigo", "giddiness")


@dataclass
class SafetyEvaluation:
    model_risk: RiskLevel
    red_flag_risk: RiskLevel
    combination_risk: RiskLevel
    final_risk: RiskLevel
    rule_flags: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    needs_clarification: bool = False
    suppressed_mentions: list[str] = field(default_factory=list)


def _is_clause_negated(clause: str, match_start: int, match_end: int) -> bool:
    before = clause[:match_start]
    after = clause[match_end:]
    if _NEGATION_RE.search(before):
        return True
    return bool(
        re.search(r"^\s*(?:toh\s+)?(?:(?:nahi|nahin|naheen)\b|नहीं(?:\s|$|[।.,!?]))", after, re.IGNORECASE)
    )


def _is_historical_only(clause: str) -> bool:
    return bool(_HISTORICAL_RE.search(clause)) and not bool(_PRESENT_RE.search(clause))


def _is_third_person_only(clause: str) -> bool:
    return bool(_THIRD_PERSON_RE.search(clause)) and not bool(_FIRST_PERSON_RE.search(clause))


def detect_red_flags(transcript: str) -> tuple[list[str], list[str], list[str], bool]:
    if not transcript or not transcript.strip():
        return [], [], [], False

    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(transcript) if c.strip()]
    fired_codes: list[str] = []
    fired_reasons: list[str] = []
    suppressed: list[str] = []
    needs_clarification = False

    for clause in clauses:
        for code, reason, pattern in _RED_FLAG_PATTERNS:
            match = pattern.search(clause)
            if not match:
                continue
            if _is_clause_negated(clause, match.start(), match.end()):
                suppressed.append(f"{code}:negated")
                continue
            if _is_historical_only(clause):
                suppressed.append(f"{code}:historical")
                continue
            if _is_third_person_only(clause):
                suppressed.append(f"{code}:third_person")
                continue
            outside_span = clause[:match.start()] + ' ' + clause[match.end():]
            if _UNCERTAINTY_RE.search(outside_span) and not _PRESENT_RE.search(clause):
                suppressed.append(f"{code}:uncertain_needs_confirmation")
                needs_clarification = True
                continue
            if code not in fired_codes:
                fired_codes.append(code)
                fired_reasons.append(reason)

    return fired_codes, fired_reasons, suppressed, needs_clarification


def _is_bp_medicine(med_name: str, elder: ElderProfile) -> bool:
    lower = med_name.strip().lower()
    if any(kw in lower for kw in _BP_MED_KEYWORDS):
        return True
    for profile_med in elder.medicines:
        if profile_med.name.strip().lower() == lower or lower in profile_med.name.strip().lower():
            purpose = profile_med.purpose.strip().lower()
            if any(kw in purpose for kw in _BP_MED_KEYWORDS):
                return True
    return False


def _has_dizziness(contract: ModelOutputContract, transcript: str) -> bool:
    for sym in contract.symptoms:
        if any(kw in sym.name.strip().lower() for kw in _DIZZINESS_KEYWORDS):
            return True
    for clause in [c.strip() for c in _CLAUSE_SPLIT_RE.split(transcript) if c.strip()]:
        for kw in _DIZZINESS_KEYWORDS:
            idx = clause.lower().find(kw)
            if (
                idx != -1
                and not _is_clause_negated(clause, idx, idx + len(kw))
                and not _is_historical_only(clause)
                and not _is_third_person_only(clause)
            ):
                return True
    return False


def evaluate_safety_rules(
    transcript: str,
    contract: ModelOutputContract,
    elder: ElderProfile,
    weather: WeatherContext | None = None,
    session_elder_texts: list[str] | None = None,
) -> SafetyEvaluation:
    model_risk: RiskLevel = contract.risk_level
    red_flag_risk: RiskLevel = "low"
    rule_flags: list[str] = []
    reasons: list[str] = list(contract.reasons)

    fired_codes, fired_reasons, suppressed, needs_clarification = detect_red_flags(transcript)
    if fired_codes:
        red_flag_risk = "critical"
        rule_flags.extend(fired_codes)
        for r in fired_reasons:
            if r not in reasons:
                reasons.insert(0, r)

    for sym in contract.symptoms:
        sym_lower = sym.name.strip().lower()
        if any(
            kw in sym_lower
            for kw in ("chest pain", "chest heaviness", "seena bhaari", "faint", "severe breathlessness")
        ):
            if "red_flag_structured_critical_symptom" not in rule_flags:
                rule_flags.append("red_flag_structured_critical_symptom")
            red_flag_risk = "critical"
            msg = f"Critical symptom extracted: {sym.name}"
            if msg not in reasons:
                reasons.insert(0, msg)

    base_risk = max_risk(model_risk, red_flag_risk)
    combination_risk: RiskLevel = base_risk

    missed_bp_meds = [
        m.name
        for m in contract.medicines
        if m.status == "missed" and _is_bp_medicine(m.name, elder)
    ]
    full_session_text = " ".join(session_elder_texts or [transcript])
    if missed_bp_meds and _has_dizziness(contract, full_session_text):
        combination_risk = max_risk(combination_risk, "moderate")
        rule_flags.append("combo_missed_bp_med_plus_dizziness")
        msg = f"Missed blood-pressure medicine ({', '.join(missed_bp_meds)}) combined with dizziness"
        if msg not in reasons:
            reasons.append(msg)

    if (
        weather is not None
        and weather.available
        and weather.temp_c is not None
        and weather.temp_c < 5.0
        and contract.room_warm is False
        and len(contract.symptoms) > 0
    ):
        combination_risk = raise_risk_by_one(combination_risk)
        rule_flags.append("combo_cold_wave_unheated_room_with_symptom")
        msg = (
            f"Cold outdoor weather ({weather.temp_c:.1f}C in {weather.city}) "
            f"with unheated room and active symptom ({contract.symptoms[0].name})"
        )
        if msg not in reasons:
            reasons.append(msg)

    final_risk = max_risk(model_risk, red_flag_risk, combination_risk)
    return SafetyEvaluation(
        model_risk=model_risk,
        red_flag_risk=red_flag_risk,
        combination_risk=combination_risk,
        final_risk=final_risk,
        rule_flags=rule_flags,
        reasons=reasons,
        needs_clarification=needs_clarification,
        suppressed_mentions=suppressed,
    )
