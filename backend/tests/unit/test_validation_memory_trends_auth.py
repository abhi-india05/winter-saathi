from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta

from common.auth import (
    create_dev_mock_token,
    generate_elder_token,
    hash_elder_token,
    verify_dev_mock_token,
    verify_elder_token,
)
from common.embeddings import (
    EMBEDDING_BYTE_LENGTH,
    EMBEDDING_DIMENSIONS,
    LocalDeterministicEmbeddingAdapter,
    cosine_similarity,
    pack_embedding,
    unpack_embedding,
)
from common.errors import UnauthorizedError, ValidationError
from common.escalation import dispatch_alert, select_recipients
from common.memory import retrieve_relevant_memories, store_memory
from common.models import CheckInRecord
from common.time_utils import effective_checkin_times, to_iso_utc, to_local_date
from common.trends import compute_trends
from common.validation import validate_model_output
from sweeper.handler import run_sweeper
from tests.conftest import cleanup_test_env, make_test_env, sample_kamala_elder


class TestValidationMemoryTrendsAuthEscalation(unittest.TestCase):
    def setUp(self) -> None:
        self.db, self.notifier, self.db_path = make_test_env()
        self.elder = sample_kamala_elder()

    def tearDown(self) -> None:
        cleanup_test_env(self.db_path)

    def test_model_json_validation_and_medicine_whitelist(self) -> None:
        payload = {
            "symptoms": [{"name": "dizziness", "severity": "mild", "new": True}],
            "medicines": [
                {"name": "amlodipine", "status": "missed"},
                {"name": "invented_drug_999", "status": "taken"},
            ],
            "mood": "low",
            "room_warm": False,
            "risk_level": "moderate",
            "reasons": ["Missed BP medicine"],
            "next_reply": "Please sit down comfortably.",
            "conversation_complete": True,
            "escalate": {"needed": True, "to": "family", "message": "Dizziness"},
            "memory_summary": "Missed amlodipine and reported mild dizziness.",
            "memory_tags": ["dizziness", "missed_medicine"],
        }
        contract, dropped = validate_model_output(json.dumps(payload), self.elder)
        self.assertEqual([m.name for m in contract.medicines], ["amlodipine"])
        self.assertEqual(dropped, ["invented_drug_999"])

        too_long = dict(payload)
        too_long["next_reply"] = " ".join(["word"] * 45)
        with self.assertRaises(ValidationError):
            validate_model_output(too_long, self.elder)

        bad_sev = dict(payload)
        bad_sev["symptoms"] = [{"name": "cough", "severity": "extreme", "new": True}]
        with self.assertRaises(ValidationError):
            validate_model_output(bad_sev, self.elder)

        missing_mem = dict(payload)
        missing_mem["memory_summary"] = ""
        with self.assertRaises(ValidationError):
            validate_model_output(missing_mem, self.elder)

    def test_embeddings_dimension_and_memory_isolation(self) -> None:
        embedder = LocalDeterministicEmbeddingAdapter()
        v1 = embedder.embed("Reported dizziness after missing amlodipine BP tablet")
        v2 = embedder.embed("Chakkar aa rahe hain aur BP ki goli bhool gayi")
        v3 = embedder.embed("Sat in the sunny garden feeling wonderful")

        self.assertEqual(len(v1), EMBEDDING_DIMENSIONS)
        blob = pack_embedding(v1)
        self.assertEqual(len(blob), EMBEDDING_BYTE_LENGTH)
        unpacked = unpack_embedding(blob)
        self.assertAlmostEqual(cosine_similarity(v1, unpacked), 1.0, places=5)
        self.assertGreater(cosine_similarity(v1, v2), cosine_similarity(v1, v3))

        with self.assertRaises(ValidationError):
            pack_embedding([0.1, 0.2, 0.3])
        with self.assertRaises(ValidationError):
            unpack_embedding(b"too-short")

        store_memory("eld_A", "2026-12-16T04:00:00Z", "Dizziness after missed BP tablet", ["dizziness"], "moderate", db=self.db, embedder=embedder)
        store_memory("eld_B", "2026-12-17T04:00:00Z", "Secret memory for elder B about dizziness", ["dizziness"], "high", db=self.db, embedder=embedder)
        retrieved_a = retrieve_relevant_memories("eld_A", "chakkar dizziness", db=self.db, embedder=embedder)
        self.assertTrue(all(m.record.elder_id == "eld_A" for m in retrieved_a))
        self.assertEqual(len(retrieved_a), 1)

    def test_trends_and_timezone_date_boundaries(self) -> None:
        boundary_utc = datetime(2026, 12, 18, 19, 30, 0, tzinfo=UTC)
        self.assertEqual(to_local_date(boundary_utc, "Asia/Kolkata").isoformat(), "2026-12-19")
        self.assertEqual(to_local_date(boundary_utc, "UTC").isoformat(), "2026-12-18")

        now = datetime(2026, 12, 18, 10, 0, 0, tzinfo=UTC)
        checkins = []
        for offset, med_status, syms, delay, mood in [
            (0, "taken", [{"name": "cough", "severity": "mild", "new": True}], 7.5, "low"),
            (1, "taken", [{"name": "cough", "severity": "mild", "new": False}], 7.0, "low"),
            (2, "taken", [], 6.5, "low"),
            (3, "missed", [], 3.0, "ok"),
            (4, "taken", [], 3.2, "good"),
            (5, "taken", [], 3.1, "good"),
            (8, "taken", [{"name": "knee pain", "severity": "mild", "new": True}], 3.0, "good"),
        ]:
            ts = to_iso_utc(now - timedelta(days=offset))
            checkins.append(
                CheckInRecord(
                    elder_id=self.elder.elder_id,
                    ts=ts,
                    session_id=f"ses_{offset}",
                    status="complete",
                    extracted={"symptoms": syms, "medicines": [{"name": "amlodipine", "status": med_status}], "mood": mood},
                    response_delay_sec=delay,
                )
            )

        stats = compute_trends(self.elder, checkins, now=now)
        self.assertEqual(stats.adherence_streak, 3)
        self.assertEqual(stats.symptom_count_last_7d, 2)
        self.assertEqual(stats.symptom_count_prev_7d, 1)
        self.assertEqual(stats.symptom_delta_7d, 1)
        self.assertEqual(stats.response_delay_trend, "increasing")
        self.assertEqual(stats.mood_trend, "declining")

    def test_elder_token_hashing_expiry_and_revocation(self) -> None:
        raw, token_hash, expires_at = generate_elder_token()
        self.assertNotEqual(raw, token_hash)
        self.assertTrue(token_hash.startswith("sha256:"))
        self.assertEqual(hash_elder_token(raw), token_hash)

        elder_with_link = self.elder.model_copy(update={"elder_token_hash": token_hash, "token_expires_at": expires_at})
        verify_elder_token(raw, elder_with_link)

        with self.assertRaises(UnauthorizedError):
            verify_elder_token("wrong-token", elder_with_link)
        with self.assertRaises(UnauthorizedError):
            verify_elder_token(raw, elder_with_link.model_copy(update={"token_expires_at": "2020-01-01T00:00:00Z"}))
        with self.assertRaises(UnauthorizedError):
            verify_elder_token(raw, elder_with_link.model_copy(update={"elder_token_hash": None, "token_expires_at": None}))

        jwt = create_dev_mock_token("u1", "demo@example.com", expires_in_sec=3600)
        self.assertEqual(verify_dev_mock_token(jwt).user_id, "u1")
        with self.assertRaises(UnauthorizedError):
            verify_dev_mock_token(create_dev_mock_token("u1", "demo@example.com", expires_in_sec=-10))

    def test_escalation_matrix_and_sweeper_idempotency(self) -> None:
        self.assertEqual(len(select_recipients(self.elder, "low")), 0)
        self.assertEqual([r.name for r in select_recipients(self.elder, "moderate")], ["Rohan Sharma"])
        self.assertEqual([r.name for r in select_recipients(self.elder, "high")], ["Rohan Sharma", "Priya Sharma"])
        self.assertEqual([r.name for r in select_recipients(self.elder, "critical")], ["Rohan Sharma", "Priya Sharma", "Meera Devi"])

        a1 = dispatch_alert(self.elder, "high", "symptom", ["Test"], {}, "idem-key-1", db=self.db, notifier=self.notifier)
        a2 = dispatch_alert(self.elder, "high", "symptom", ["Test"], {}, "idem-key-1", db=self.db, notifier=self.notifier)
        self.assertIsNotNone(a1)
        self.assertEqual(a1.alert_id, a2.alert_id)
        self.assertEqual(len(self.notifier.sent_messages), 1)

        self.assertEqual(effective_checkin_times(["09:00"], festive_mode=False), ["09:00"])
        self.assertEqual(effective_checkin_times(["09:00"], festive_mode=True), ["09:00", "14:00", "19:30"])

        self.db.put_elder(self.elder)
        run_time = datetime(2026, 12, 18, 5, 0, 0, tzinfo=UTC)
        r1 = run_sweeper(now=run_time, db=self.db, notifier=self.notifier)
        r2 = run_sweeper(now=run_time, db=self.db, notifier=self.notifier)
        self.assertEqual(r1["results"][0]["alert_id"], r2["results"][0]["alert_id"])
        alerts = [a for a in self.db.list_alerts(self.elder.elder_id) if a.kind == "missed_checkin"]
        self.assertEqual(len(alerts), 1)
