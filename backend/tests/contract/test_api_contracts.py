from __future__ import annotations

import json
import unittest

from common.auth import create_dev_mock_token
from profile_api.handler import lambda_handler as profile_handler
from tests.conftest import cleanup_test_env, make_test_env


class TestAPIContractsAndSecurityHeaders(unittest.TestCase):
    def setUp(self) -> None:
        self.db, self.notifier, self.db_path = make_test_env()
        self.hdr = {"Authorization": f"Bearer {create_dev_mock_token('u1', 'demo@example.com')}"}

    def tearDown(self) -> None:
        cleanup_test_env(self.db_path)

    def test_security_headers_and_error_envelope(self) -> None:
        event = {
            "version": "2.0",
            "rawPath": "/elders",
            "headers": {"X-Correlation-Id": "req_contract_001"},
            "body": "",
            "requestContext": {"http": {"method": "GET", "path": "/elders"}},
        }
        resp = profile_handler(event)
        self.assertEqual(resp["statusCode"], 401)
        headers = resp["headers"]
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertNotEqual(headers["Access-Control-Allow-Origin"], "*")
        self.assertEqual(headers["X-Correlation-Id"], "req_contract_001")

        body = json.loads(resp["body"])
        self.assertFalse(body["ok"])
        self.assertEqual(body["error"]["code"], "UNAUTHORIZED")

    def test_payload_size_limit_rejected(self) -> None:
        huge = json.dumps({"name": "A" * 80000})
        event = {
            "version": "2.0",
            "rawPath": "/elders",
            "headers": self.hdr,
            "body": huge,
            "requestContext": {"http": {"method": "POST", "path": "/elders"}},
        }
        resp = profile_handler(event)
        self.assertEqual(resp["statusCode"], 413)
