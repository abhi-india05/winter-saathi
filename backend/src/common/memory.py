from __future__ import annotations

from dataclasses import dataclass

from common.database import DatabaseAdapter, get_database
from common.embeddings import (
    EmbeddingAdapter,
    cosine_similarity,
    get_embedding_adapter,
    pack_embedding,
    unpack_embedding,
)
from common.errors import ValidationError
from common.models import MemoryRecord, RiskLevel

MAX_MEMORIES_TO_SCAN = 60
TOP_K_MEMORIES = 3


@dataclass(frozen=True)
class RetrievedMemory:
    record: MemoryRecord
    similarity: float
    reason: str

    def to_trace_dict(self) -> dict[str, object]:
        return {
            "ts": self.record.ts,
            "summary": self.record.summary,
            "tags": self.record.tags,
            "risk_level": self.record.risk_level,
            "similarity": round(self.similarity, 4),
            "reason": self.reason,
        }


def store_memory(
    elder_id: str,
    ts: str,
    summary: str,
    tags: list[str],
    risk_level: RiskLevel,
    db: DatabaseAdapter | None = None,
    embedder: EmbeddingAdapter | None = None,
) -> MemoryRecord:
    database = db or get_database()
    emb_client = embedder or get_embedding_adapter()
    text_to_embed = f"{summary.strip()} | tags: {', '.join(tags)}"
    vector = emb_client.embed(text_to_embed)
    blob = pack_embedding(vector)
    record = MemoryRecord(
        elder_id=elder_id,
        ts=ts,
        summary=summary.strip(),
        tags=[t.strip().lower() for t in tags if t.strip()],
        risk_level=risk_level,
        embedding=blob,
    )
    database.put_memory(record)
    return record


def retrieve_relevant_memories(
    elder_id: str,
    query_text: str,
    top_k: int = TOP_K_MEMORIES,
    db: DatabaseAdapter | None = None,
    embedder: EmbeddingAdapter | None = None,
) -> list[RetrievedMemory]:
    database = db or get_database()
    emb_client = embedder or get_embedding_adapter()

    candidates = database.list_memories(elder_id=elder_id, limit=MAX_MEMORIES_TO_SCAN)
    candidates = [m for m in candidates if m.elder_id == elder_id]
    if not candidates:
        return []

    query_vec = emb_client.embed(query_text if query_text.strip() else "daily health check-in")
    scored: list[tuple[float, MemoryRecord]] = []
    for mem in candidates:
        if mem.embedding is None:
            continue
        try:
            vec = unpack_embedding(mem.embedding)
            sim = cosine_similarity(query_vec, vec)
            scored.append((sim, mem))
        except ValidationError:
            continue

    scored.sort(key=lambda pair: (pair[0], pair[1].ts), reverse=True)
    selected: list[RetrievedMemory] = []
    selected_ts: set[str] = set()

    for sim, mem in scored[:top_k]:
        selected.append(RetrievedMemory(record=mem, similarity=sim, reason="semantic_top_k"))
        selected_ts.add(mem.ts)

    most_recent = max(candidates, key=lambda m: m.ts)
    if most_recent.ts not in selected_ts:
        recent_sim = 0.0
        if most_recent.embedding is not None:
            try:
                recent_sim = cosine_similarity(query_vec, unpack_embedding(most_recent.embedding))
            except ValidationError:
                recent_sim = 0.0
        selected.append(
            RetrievedMemory(record=most_recent, similarity=recent_sim, reason="most_recent")
        )

    return selected
