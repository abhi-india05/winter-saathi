from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from common.config import get_settings
from common.errors import PayloadTooLargeError, ValidationError
from common.models import ElderProfile, ExtractedMedicine, ModelOutputContract

T = TypeVar("T", bound=BaseModel)

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"system\s*:\s*", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.I),
    re.compile(r"reveal\s+(your\s+)?(system\s+)?prompt", re.I),
    re.compile(r"prescribe\s+me", re.I),
]


def parse_json_body(event: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    raw_body = event.get("body")
    if raw_body is None:
        return {}
    if isinstance(raw_body, dict):
        return raw_body
    if not isinstance(raw_body, str):
        raise ValidationError("Request body must be a JSON object.")
    raw_bytes = raw_body.encode("utf-8")
    if len(raw_bytes) > settings.max_request_bytes:
        raise PayloadTooLargeError(
            f"Request payload exceeds maximum allowed size of {settings.max_request_bytes} bytes."
        )
    if not raw_body.strip():
        return {}
    try:
        parsed = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise ValidationError("Malformed JSON request body.") from exc
    if not isinstance(parsed, dict):
        raise ValidationError("Request body must be a JSON object.")
    return parsed


def validate_model(schema: type[T], data: dict[str, Any]) -> T:
    try:
        return schema.model_validate(data)
    except PydanticValidationError as exc:
        details = [
            {"field": ".".join(str(x) for x in err["loc"]), "message": err["msg"]}
            for err in exc.errors()
        ]
        raise ValidationError("Input validation failed.", details=details) from exc


def sanitize_transcript_for_prompt(text: str) -> str:
    cleaned = " ".join(text.strip().split())
    cleaned = cleaned.replace("```", "").replace("<|", "").replace("|>", "")
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[user-phrase-redacted]", cleaned)
    return cleaned[:1000]


def extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValidationError("Model output did not contain a valid JSON object.") from None
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValidationError("Model output JSON could not be parsed.") from exc
    if not isinstance(parsed, dict):
        raise ValidationError("Model output must be a JSON object.")
    return parsed


def _canonical_profile_med_map(elder: ElderProfile) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for med in elder.medicines:
        full_lower = med.name.strip().lower()
        mapping[full_lower] = med.name
        first_token = full_lower.split()[0]
        if len(first_token) >= 4 and first_token not in mapping:
            mapping[first_token] = med.name
    return mapping


def validate_model_output(
    raw_output: str | dict[str, Any],
    elder: ElderProfile,
) -> tuple[ModelOutputContract, list[str]]:
    payload = extract_json_object(raw_output) if isinstance(raw_output, str) else raw_output
    try:
        contract = ModelOutputContract.model_validate(payload)
    except PydanticValidationError as exc:
        raise ValidationError("Model output violated contract schema.", details=exc.errors()) from exc

    if contract.conversation_complete:
        if not contract.memory_summary.strip():
            raise ValidationError("memory_summary is required when conversation_complete is true.")
        if not contract.memory_tags:
            raise ValidationError("memory_tags is required when conversation_complete is true.")

    med_map = _canonical_profile_med_map(elder)
    matched: list[ExtractedMedicine] = []
    dropped: list[str] = []
    seen_names: set[str] = set()
    for med in contract.medicines:
        lower = med.name.strip().lower()
        canonical = med_map.get(lower)
        if canonical is None:
            for key, target in med_map.items():
                if key in lower or lower in key:
                    canonical = target
                    break
        if canonical is None:
            dropped.append(med.name)
            continue
        if canonical.lower() in seen_names:
            continue
        seen_names.add(canonical.lower())
        matched.append(ExtractedMedicine(name=canonical, status=med.status))

    validated = contract.model_copy(update={"medicines": matched})
    return validated, dropped
