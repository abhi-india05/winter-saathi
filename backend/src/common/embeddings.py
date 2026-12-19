from __future__ import annotations

import hashlib
import json
import math
import re
import struct
from typing import Protocol

from common.aws_clients import get_boto_client
from common.config import get_settings
from common.errors import ExternalServiceError, ValidationError

EMBEDDING_DIMENSIONS = 512
EMBEDDING_BYTE_LENGTH = EMBEDDING_DIMENSIONS * 4


def normalize_vector(vec: list[float]) -> list[float]:
    if len(vec) != EMBEDDING_DIMENSIONS:
        raise ValidationError(
            f"Expected {EMBEDDING_DIMENSIONS}-dimensional embedding, received {len(vec)}."
        )
    norm_sq = sum(x * x for x in vec)
    if norm_sq <= 0.0 or not math.isfinite(norm_sq):
        raise ValidationError("Embedding vector must have a finite positive L2 norm.")
    norm = math.sqrt(norm_sq)
    return [float(x / norm) for x in vec]


def pack_embedding(vec: list[float]) -> bytes:
    normalized = normalize_vector(vec)
    return struct.pack(f"<{EMBEDDING_DIMENSIONS}f", *normalized)


def unpack_embedding(blob: bytes) -> list[float]:
    if not isinstance(blob, (bytes, bytearray)) or len(blob) != EMBEDDING_BYTE_LENGTH:
        raise ValidationError(
            f"Invalid embedding binary payload: expected {EMBEDDING_BYTE_LENGTH} bytes."
        )
    return list(struct.unpack(f"<{EMBEDDING_DIMENSIONS}f", blob))


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != EMBEDDING_DIMENSIONS or len(b) != EMBEDDING_DIMENSIONS:
        raise ValidationError("Embedding dimension mismatch during cosine similarity.")
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


class EmbeddingAdapter(Protocol):
    def embed(self, text: str) -> list[float]: ...


class BedrockTitanEmbeddingAdapter:
    def embed(self, text: str) -> list[float]:
        settings = get_settings()
        client = get_boto_client("bedrock-runtime", settings.aws_region)
        body = json.dumps({
            "inputText": text.strip()[:4000],
            "dimensions": EMBEDDING_DIMENSIONS,
            "normalize": True,
        })
        try:
            response = client.invoke_model(
                modelId=settings.embedding_model_id,
                body=body,
                contentType="application/json",
                accept="application/json",
            )
            payload = json.loads(response["body"].read().decode("utf-8"))
        except Exception as exc:
            raise ExternalServiceError(f"Titan embedding invocation failed: {exc}") from exc

        vector = payload.get("embedding")
        if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS:
            raise ExternalServiceError("Unexpected embedding response shape from Bedrock Titan.")
        return normalize_vector([float(x) for x in vector])


_CONCEPT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "dizziness": ("dizziness", "dizzy", "chakkar", "चक्कर", "lightheaded", "vertigo"),
    "chest": ("chest", "seena", "seene", "सीना", "सीने", "bhaari", "heaviness", "tightness"),
    "bp_med": ("amlodipine", "bp", "blood pressure", "goli", "tablet"),
    "missed_med": ("missed", "bhool", "bhul", "skipped", "forgot", "nahi li", "missed_medicine", "nahi, aaj bhool", "missing"),
    "breathing": ("cough", "khansi", "खांसी", "breath", "saans", "सांस", "inhaler", "salbutamol", "copd"),
    "cold_room": ("cold", "thanda", "thand", "ठंड", "room", "kamra", "heater", "warm", "garam"),
    "mood": ("mood", "low", "sad", "udaas", "lonely", "akela", "tired", "thakan", "slow"),
    "pain": ("knee", "ghutna", "pain", "dard", "दर्द", "ache", "fall", "gir"),
}


class LocalDeterministicEmbeddingAdapter:
    def embed(self, text: str) -> list[float]:
        lower = text.lower()
        vec = [0.0] * EMBEDDING_DIMENSIONS

        for idx, (_concept, keywords) in enumerate(_CONCEPT_SYNONYMS.items()):
            hits = sum(1 for kw in keywords if kw in lower)
            if hits > 0:
                weight = min(3.0, 1.5 + 0.5 * hits)
                vec[idx * 4] += weight
                vec[idx * 4 + 1] += weight * 0.7

        tokens = re.findall(r"[a-zA-Z0-9\u0900-\u097f]+", lower)
        if not tokens:
            vec[0] = 1.0
            return normalize_vector(vec)

        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            slot = 64 + (int.from_bytes(digest[:4], "little") % (EMBEDDING_DIMENSIONS - 64))
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[slot] += sign

        if sum(x * x for x in vec) == 0.0:
            vec[0] = 1.0
        return normalize_vector(vec)


_EMBEDDING_ADAPTER: EmbeddingAdapter | None = None


def get_embedding_adapter() -> EmbeddingAdapter:
    global _EMBEDDING_ADAPTER
    if _EMBEDDING_ADAPTER is None:
        settings = get_settings()
        if settings.is_mock:
            _EMBEDDING_ADAPTER = LocalDeterministicEmbeddingAdapter()
        else:
            _EMBEDDING_ADAPTER = BedrockTitanEmbeddingAdapter()
    return _EMBEDDING_ADAPTER


def set_embedding_adapter_override(adapter: EmbeddingAdapter | None) -> None:
    global _EMBEDDING_ADAPTER
    _EMBEDDING_ADAPTER = adapter
