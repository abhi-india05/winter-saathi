from __future__ import annotations

import json
import unittest
from typing import Any

from common.auth import create_dev_mock_token
from dashboard_api.handler import lambda_handler as dashboard_handler
from orchestrator.handler import lambda_handler as orchestrator_handler
from profile_api.handler import lambda_handler as profile_handler
from tests.conftest import cleanup_test_env, make_test_env


def _event(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    query: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "version": "2.0",
        "rawPath": path,
        "headers": headers or {},
        "queryStringParameters": query or {},
        "body": json.dumps(body) if body is not None else "",
        "requestContext": {"http": {"method": method, "path": path}},
    }


class TestAPIIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.db, self.notifier, self.db_path = make_test_env()
        self.owner_token = create_dev_mock_token("owner-rohan", "rohan@example.com")
        self.other_token = create_dev_mock_token("other-user", "stranger@example.com")
        self.owner_hdr = {"Authorization": f"Bearer {self.owner_token}"}
        self.other_hdr = {"Authorization": f"Bearer {self.other_token}"}

    def tearDown(self) -> None:
        cleanup_test_env(self.db_path)

    def test_full_profile_elder_link_checkin_dashboard_and_authz_flow(self) -> None:
        create_payload = {
            "name": "Kamala Devi",
            "age": 74,
            "language": "hi-IN",
            "city": "Delhi",
            "conditions": ["hypertension", "mild COPD"],
            "medicines": [{"name": "amlodipine", "dose": "5 mg", "time": "08:00", "purpose": "blood pressure"}],
            "allergies": ["penicillin"],
            "contacts": [
                {"name": "Rohan", "relation": "son", "email": "rohan@example.com", "phone": "+91-9000000001", "priority": 1, "role": "family"}
            ],
            "consent": {
                "given": True,
                "given_by": "Kamala Devi",
                "given_at": "2026-12-18T04:00:00Z",
                "scope": "daily_voice_wellbeing_checkin_and_family_alerts",
            },
            "checkin_times": ["09:00"],
            "festive_mode": False,
        }
        r = profile_handler(_event("POST", "/elders", create_payload, self.owner_hdr))
        self.assertEqual(r["statusCode"], 201)
        elder = json.loads(r["body"])["data"]
        elder_id = elder["elder_id"]
        self.assertTrue(elder_id.startswith("eld_"))
        self.assertIsNotNone(elder["lat"])
        self.assertNotIn("elder_token_hash", elder)

        r_forbidden = profile_handler(_event("GET", f"/elders/{elder_id}", headers=self.other_hdr))
        self.assertEqual(r_forbidden["statusCode"], 403)

        r_upd = profile_handler(_event("PUT", f"/elders/{elder_id}", {"festive_mode": True}, self.owner_hdr))
        self.assertEqual(r_upd["statusCode"], 200)
        self.assertTrue(json.loads(r_upd["body"])["data"]["festive_mode"])

        r_link = profile_handler(_event("POST", f"/elders/{elder_id}/elder-link", headers=self.owner_hdr))
        self.assertEqual(r_link["statusCode"], 200)
        raw_token = json.loads(r_link["body"])["data"]["relative_path"].split("token=", 1)[1]

        r_bad_tok = orchestrator_handler(
            _event("POST", "/checkins/turn", {"elder_id": elder_id, "text": "Hello"}, {"X-Elder-Token": "invalid"})
        )
        self.assertEqual(r_bad_tok["statusCode"], 401)

        elder_hdr = {"X-Elder-Token": raw_token}
        r_t0 = orchestrator_handler(_event("POST", "/checkins/turn", {"elder_id": elder_id, "is_opening": True}, elder_hdr))
        self.assertEqual(r_t0["statusCode"], 200)
        session_id = json.loads(r_t0["body"])["data"]["session_id"]

        r_t1 = orchestrator_handler(
            _event("POST", "/checkins/turn", {"elder_id": elder_id, "session_id": session_id, "text": "Nahi, aaj amlodipine bhool gayi."}, elder_hdr)
        )
        self.assertEqual(r_t1["statusCode"], 200)
        self.assertFalse(json.loads(r_t1["body"])["data"]["done"])

        r_t2 = orchestrator_handler(
            _event("POST", "/checkins/turn", {"elder_id": elder_id, "session_id": session_id, "text": "Seena bhaari lag raha hai."}, elder_hdr)
        )
        self.assertEqual(r_t2["statusCode"], 200)
        t2_data = json.loads(r_t2["body"])["data"]
        self.assertTrue(t2_data["done"])
        self.assertEqual(t2_data["risk_level"], "critical")
        alert_id = t2_data["alert_id"]
        self.assertIsNotNone(alert_id)

        r_mem = dashboard_handler(_event("GET", f"/elders/{elder_id}/memories", headers=self.owner_hdr))
        self.assertEqual(r_mem["statusCode"], 200)
        self.assertEqual(len(json.loads(r_mem["body"])["data"]["memories"]), 1)

        for ep in ("checkins", "trends", "alerts"):
            rd = dashboard_handler(_event("GET", f"/elders/{elder_id}/{ep}", headers=self.owner_hdr))
            self.assertEqual(rd["statusCode"], 200)

        r_ack_forbid = dashboard_handler(_event("POST", f"/alerts/{alert_id}/ack", headers=self.other_hdr))
        self.assertEqual(r_ack_forbid["statusCode"], 403)

        r_ack_ok = dashboard_handler(_event("POST", f"/alerts/{alert_id}/ack", headers=self.owner_hdr))
        self.assertEqual(r_ack_ok["statusCode"], 200)
        ack_data = json.loads(r_ack_ok["body"])["data"]
        self.assertEqual(ack_data["status"], "acknowledged")
        self.assertEqual(ack_data["acknowledged_by"], "rohan@example.com")

        r_rev = profile_handler(_event("POST", f"/elders/{elder_id}/elder-link/revoke", headers=self.owner_hdr))
        self.assertEqual(r_rev["statusCode"], 200)
        r_after_rev = orchestrator_handler(_event("POST", "/checkins/turn", {"elder_id": elder_id, "text": "Hello"}, elder_hdr))
        self.assertEqual(r_after_rev["statusCode"], 401)
