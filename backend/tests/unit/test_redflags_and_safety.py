from __future__ import annotations

import unittest

from common.models import (
    ExtractedMedicine,
    ExtractedSymptom,
    ModelOutputContract,
    WeatherContext,
    max_risk,
    raise_risk_by_one,
)
from common.redflags import detect_red_flags, evaluate_safety_rules
from tests.conftest import sample_kamala_elder


class TestRedFlagsAndSafetyEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.elder = sample_kamala_elder()

    def test_hindi_and_english_red_flags_detected(self) -> None:
        phrases = [
            ("I have severe chest pain right now", "red_flag_chest_pain_or_heaviness"),
            ("Seene mein dard ho raha hai", "red_flag_chest_pain_or_heaviness"),
            ("Chakkar toh nahi, par seena bhaari lag raha hai.", "red_flag_chest_pain_or_heaviness"),
            ("मुझे सीने में दर्द हो रहा है", "red_flag_chest_pain_or_heaviness"),
            ("Saans nahi aa rahi hai abhi", "red_flag_severe_breathlessness"),
            ("Main behosh ho gayi thi subah", "red_flag_fainting"),
            ("I fell down and my head is bleeding", "red_flag_fall_with_injury"),
            ("Bathroom mein gir gayi aur sar par chot lagi", "red_flag_fall_with_injury"),
            ("Lagatar ulti ho rahi hai", "red_flag_severe_vomiting"),
            ("Pata nahi kahan hoon, sab ghoom raha hai", "red_flag_acute_confusion"),
        ]
        for text, expected_code in phrases:
            flags, _, _, _ = detect_red_flags(text)
            self.assertIn(expected_code, flags, f"Expected {expected_code} for '{text}', got {flags}")

    def test_negation_handling_suppresses_false_emergency(self) -> None:
        negated = [
            "No chest pain today, I am feeling completely fine.",
            "Seena bhaari nahi hai, sab theek hai.",
            "I don't have chest tightness.",
            "सीने में दर्द नहीं है आज।",
        ]
        for text in negated:
            flags, _, suppressed, _ = detect_red_flags(text)
            self.assertEqual(flags, [], f"Negated text '{text}' should not fire red flags")
            self.assertTrue(any("negated" in s for s in suppressed), f"Expected negation note for '{text}'")

    def test_historical_symptom_does_not_fire_active_emergency(self) -> None:
        flags, _, suppressed, _ = detect_red_flags(
            "Last year I had chest pain in winter, pichle saal hospital gayi thi."
        )
        self.assertEqual(flags, [])
        self.assertTrue(any("historical" in s for s in suppressed))

    def test_third_person_symptom_does_not_fire_active_emergency(self) -> None:
        flags, _, suppressed, _ = detect_red_flags(
            "My neighbour had chest pain yesterday, padosi ko hospital le gaye."
        )
        self.assertEqual(flags, [])
        self.assertTrue(any("third_person" in s for s in suppressed))

    def test_risk_level_ordering_and_rules_never_lower_risk(self) -> None:
        self.assertEqual(max_risk("low", "moderate"), "moderate")
        self.assertEqual(max_risk("high", "moderate"), "high")
        self.assertEqual(max_risk("critical", "low"), "critical")
        self.assertEqual(raise_risk_by_one("low"), "moderate")
        self.assertEqual(raise_risk_by_one("moderate"), "high")
        self.assertEqual(raise_risk_by_one("high"), "critical")
        self.assertEqual(raise_risk_by_one("critical"), "critical")

        contract = ModelOutputContract(risk_level="high", next_reply="Take rest.")
        res = evaluate_safety_rules("Feeling tired today.", contract, self.elder)
        self.assertEqual(res.final_risk, "high")

    def test_combination_rule_missed_bp_plus_dizziness(self) -> None:
        contract = ModelOutputContract(
            symptoms=[ExtractedSymptom(name="dizziness", severity="mild", new=True)],
            medicines=[ExtractedMedicine(name="amlodipine", status="missed")],
            risk_level="low",
            next_reply="Please sit down and rest.",
        )
        res = evaluate_safety_rules("Forgot amlodipine and feeling dizzy.", contract, self.elder)
        self.assertEqual(res.final_risk, "moderate")
        self.assertIn("combo_missed_bp_med_plus_dizziness", res.rule_flags)

    def test_combination_rule_cold_weather_requires_explicit_unheated_room(self) -> None:
        cold_weather = WeatherContext(city="Delhi", available=True, temp_c=4.0, condition="Fog")
        contract_unknown_room = ModelOutputContract(
            symptoms=[ExtractedSymptom(name="cough", severity="mild", new=True)],
            room_warm=None,
            risk_level="low",
            next_reply="Is your room warm?",
        )
        res1 = evaluate_safety_rules("Thodi khansi hai.", contract_unknown_room, self.elder, cold_weather)
        self.assertEqual(res1.final_risk, "low")
        self.assertNotIn("combo_cold_wave_unheated_room_with_symptom", res1.rule_flags)

        contract_cold_room = contract_unknown_room.model_copy(update={"room_warm": False})
        res2 = evaluate_safety_rules("Khansi hai aur kamra thanda hai.", contract_cold_room, self.elder, cold_weather)
        self.assertEqual(res2.final_risk, "moderate")
        self.assertIn("combo_cold_wave_unheated_room_with_symptom", res2.rule_flags)
