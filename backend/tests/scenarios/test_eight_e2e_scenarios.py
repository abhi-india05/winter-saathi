from __future__ import annotations

import unittest
from datetime import UTC, datetime

from seed.seed import seed_kamala_devi

from common.agent import set_llm_adapter_override
from common.models import CheckInRecord, CheckInTurnRequest, WeatherContext
from common.notifications import LocalMockNotificationAdapter, set_notification_adapter_override
from common.time_utils import to_iso_utc
from common.weather import set_weather_adapter_override
from orchestrator.service import process_checkin_turn
from sweeper.handler import run_sweeper
from tests.conftest import cleanup_test_env, make_test_env


class _FailingBedrockAdapter:
    def __init__(self) -> None:
        self.calls = 0

    def generate_turn(self, *args, **kwargs) -> str:
        self.calls += 1
        raise RuntimeError("Simulated Bedrock throttling / service unavailable")


class _FixedWeatherAdapter:
    def __init__(self, ctx: WeatherContext) -> None:
        self._ctx = ctx

    def get_weather(self, city: str, lat: float | None, lon: float | None) -> WeatherContext:
        return self._ctx


class TestEightRequiredScenarios(unittest.TestCase):
    def setUp(self) -> None:
        self.db, self.notifier, self.db_path = make_test_env()
        seeded = seed_kamala_devi(owner_user_id="c3f1-demo", reset=True, generate_link=True)
        self.elder = self.db.get_elder(str(seeded["elder_id"]))
        assert self.elder is not None

    def tearDown(self) -> None:
        cleanup_test_env(self.db_path)

    def test_scenario_1_normal_day(self) -> None:
        resp = process_checkin_turn(
            CheckInTurnRequest(
                elder_id=self.elder.elder_id,
                text="Haan amlodipine le li, tabiyat bilkul theek hai, kamra garam hai aur mood accha hai.",
                response_delay_sec=3.0,
            ),
            elder=self.elder,
            correlation_id="scen-1",
            db=self.db,
            notifier=self.notifier,
        )
        self.assertTrue(resp.done)
        self.assertEqual(resp.risk_level, "low")
        self.assertIsNone(resp.alert_id)
        self.assertEqual(len(self.notifier.sent_messages), 0)

    def test_scenario_2_missed_bp_medication_plus_dizziness(self) -> None:
        t1 = process_checkin_turn(
            CheckInTurnRequest(
                elder_id=self.elder.elder_id,
                text="Nahi, aaj amlodipine bhool gayi aur chakkar aa rahe hain.",
                response_delay_sec=5.0,
            ),
            elder=self.elder,
            correlation_id="scen-2a",
            db=self.db,
            notifier=self.notifier,
        )
        t2 = process_checkin_turn(
            CheckInTurnRequest(
                elder_id=self.elder.elder_id,
                session_id=t1.session_id,
                text="Kamra garam hai par thoda kamzor lag raha hai.",
            ),
            elder=self.elder,
            correlation_id="scen-2b",
            db=self.db,
            notifier=self.notifier,
        )
        self.assertIn("combo_missed_bp_med_plus_dizziness", t2.rule_flags)
        self.assertIn(t2.risk_level, ("moderate", "high", "critical"))
        self.assertTrue(t2.done)
        self.assertIsNotNone(t2.alert_id)

    def test_scenario_3_chest_heaviness_demo_story(self) -> None:
        t1 = process_checkin_turn(
            CheckInTurnRequest(
                elder_id=self.elder.elder_id,
                text="Nahi, aaj bhool gayi.",
                response_delay_sec=4.5,
            ),
            elder=self.elder,
            correlation_id="scen-3a",
            db=self.db,
            notifier=self.notifier,
        )
        self.assertFalse(t1.done)
        recalled_summaries = [m["summary"].lower() for m in t1.trace.get("memories_retrieved", [])]
        self.assertTrue(any("dizziness" in s for s in recalled_summaries))
        self.assertIn("chakkar", t1.reply_text.lower())

        t2 = process_checkin_turn(
            CheckInTurnRequest(
                elder_id=self.elder.elder_id,
                session_id=t1.session_id,
                text="Chakkar toh nahi, par seena bhaari lag raha hai.",
            ),
            elder=self.elder,
            correlation_id="scen-3b",
            db=self.db,
            notifier=self.notifier,
        )
        self.assertTrue(t2.done)
        self.assertEqual(t2.risk_level, "critical")
        self.assertIn("red_flag_chest_pain_or_heaviness", t2.rule_flags)
        self.assertTrue(t2.call_emergency_112)
        self.assertIn("112", t2.reply_text)
        self.assertIsNotNone(t2.alert_id)
        self.assertEqual(len(self.notifier.sent_messages), 1)
        recip_names = [r["name"] for r in self.notifier.sent_messages[0]["recipients"]]
        self.assertIn("Rohan Sharma", recip_names)
        self.assertIn("Meera Devi", recip_names)

    def test_scenario_4_three_missed_checkins_and_recovery(self) -> None:
        festive_elder = self.elder.model_copy(update={"festive_mode": True})
        self.db.put_elder(festive_elder)

        r1 = run_sweeper(now=datetime(2026, 12, 25, 4, 45, 0, tzinfo=UTC), db=self.db, notifier=self.notifier)
        self.assertEqual(r1["results"][0]["action"], "stage_1_reminder")

        r1_dup = run_sweeper(now=datetime(2026, 12, 25, 5, 15, 0, tzinfo=UTC), db=self.db, notifier=self.notifier)
        self.assertEqual(r1["results"][0]["alert_id"], r1_dup["results"][0]["alert_id"])

        r2 = run_sweeper(now=datetime(2026, 12, 25, 9, 45, 0, tzinfo=UTC), db=self.db, notifier=self.notifier)
        self.assertEqual(r2["results"][0]["action"], "stage_2_moderate")
        self.assertEqual(r2["results"][0]["risk_level"], "moderate")

        r3 = run_sweeper(now=datetime(2026, 12, 25, 15, 15, 0, tzinfo=UTC), db=self.db, notifier=self.notifier)
        self.assertEqual(r3["results"][0]["action"], "stage_3_high")
        self.assertEqual(r3["results"][0]["risk_level"], "high")

        self.db.put_checkin(
            CheckInRecord(
                elder_id=festive_elder.elder_id,
                ts=to_iso_utc(datetime(2026, 12, 25, 15, 30, 0, tzinfo=UTC)),
                session_id="ses_recovery",
                status="complete",
                risk_level="low",
            )
        )
        r4 = run_sweeper(now=datetime(2026, 12, 25, 16, 0, 0, tzinfo=UTC), db=self.db, notifier=self.notifier)
        self.assertEqual(r4["results"][0]["action"], "cleared")

    def test_scenario_5_cold_room_with_new_cough(self) -> None:
        set_weather_adapter_override(
            _FixedWeatherAdapter(WeatherContext(city="Delhi", available=True, temp_c=3.5, condition="Cold Wave", aqi=290))
        )
        t1 = process_checkin_turn(
            CheckInTurnRequest(
                elder_id=self.elder.elder_id,
                text="Haan amlodipine le li, par nayi khansi hai aur kamra bahut thanda hai.",
            ),
            elder=self.elder,
            correlation_id="scen-5",
            db=self.db,
            notifier=self.notifier,
        )
        self.assertIn("combo_cold_wave_unheated_room_with_symptom", t1.rule_flags)
        self.assertEqual(t1.risk_level, "moderate")
        self.assertEqual(t1.trace["weather"]["temp_c"], 3.5)
        self.assertFalse(t1.trace["extracted_facts"]["room_warm"])

    def test_scenario_6_ambiguous_hindi_english_mixed_response(self) -> None:
        resp = process_checkin_turn(
            CheckInTurnRequest(elder_id=self.elder.elder_id, text="Pata nahi beta, thoda ajeeb sa feeling off hai."),
            elder=self.elder,
            correlation_id="scen-6",
            db=self.db,
            notifier=self.notifier,
        )
        self.assertFalse(resp.done)
        self.assertEqual(resp.risk_level, "low")
        self.assertFalse(resp.call_emergency_112)
        self.assertIn("?", resp.reply_text)

    def test_scenario_7_bedrock_unavailable_retry_and_redflag_fallback(self) -> None:
        failing_llm = _FailingBedrockAdapter()
        set_llm_adapter_override(failing_llm)

        resp = process_checkin_turn(
            CheckInTurnRequest(elder_id=self.elder.elder_id, text="Seena bhaari lag raha hai aur dard hai."),
            elder=self.elder,
            correlation_id="scen-7",
            db=self.db,
            llm=failing_llm,
            notifier=self.notifier,
        )
        self.assertEqual(failing_llm.calls, 2)
        self.assertTrue(resp.trace["safety_evaluation"]["used_fallback"])
        self.assertEqual(resp.risk_level, "critical")
        self.assertTrue(resp.call_emergency_112)
        self.assertIn("112", resp.reply_text)

    def test_scenario_8_sns_failure_persists_failed_alert(self) -> None:
        failing_notifier = LocalMockNotificationAdapter(should_fail=True)
        set_notification_adapter_override(failing_notifier)

        resp = process_checkin_turn(
            CheckInTurnRequest(elder_id=self.elder.elder_id, text="Seena bhaari lag raha hai."),
            elder=self.elder,
            correlation_id="scen-8",
            db=self.db,
            notifier=failing_notifier,
        )
        self.assertEqual(failing_notifier.attempt_count, 2)
        self.assertFalse(resp.family_notified)
        self.assertEqual(resp.alert_status, "failed")
        self.assertIsNotNone(resp.alert_id)

        saved = self.db.get_alert_by_id(str(resp.alert_id))
        self.assertIsNotNone(saved)
        self.assertEqual(saved.status, "failed")
        self.assertEqual(saved.publication_status, "failed")
