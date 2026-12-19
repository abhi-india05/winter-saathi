from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from typing import Any


def _req(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def run_smoke_test(base_url: str) -> None:
    base = base_url.rstrip("/")
    status, health = _req("GET", f"{base}/health")
    assert status == 200 and health["data"]["status"] == "healthy", f"Health check failed: {health}"

    status, login = _req(
        "POST",
        f"{base}/auth/mock-login",
        {"email": "demo@example.com", "password": "WinterSaathiDemo!2026"},
    )
    assert status == 200, f"Mock login failed: {login}"
    jwt_token = login["data"]["access_token"]
    auth_hdr = {"Authorization": f"Bearer {jwt_token}"}

    status, elders_resp = _req("GET", f"{base}/elders", headers=auth_hdr)
    assert status == 200 and len(elders_resp["data"]["elders"]) >= 1, f"List elders failed: {elders_resp}"
    elder_id = elders_resp["data"]["elders"][0]["elder_id"]

    status, link_resp = _req("POST", f"{base}/elders/{elder_id}/elder-link", headers=auth_hdr)
    assert status == 200 and "token=" in link_resp["data"]["relative_path"], f"Link generation failed: {link_resp}"
    elder_token = link_resp["data"]["relative_path"].split("token=", 1)[1]
    elder_hdr = {"X-Elder-Token": elder_token}

    status, bootstrap = _req("GET", f"{base}/elder/session?elder_id={elder_id}", headers=elder_hdr)
    assert status == 200 and bootstrap["data"]["elder_id"] == elder_id, f"Session bootstrap failed: {bootstrap}"

    status, t0 = _req("POST", f"{base}/checkins/turn", {"elder_id": elder_id, "is_opening": True}, headers=elder_hdr)
    assert status == 200 and not t0["data"]["done"], f"Opening turn failed: {t0}"
    session_id = t0["data"]["session_id"]

    status, t1 = _req(
        "POST",
        f"{base}/checkins/turn",
        {"elder_id": elder_id, "session_id": session_id, "text": "Nahi, aaj bhool gayi.", "response_delay_sec": 4.2},
        headers=elder_hdr,
    )
    assert status == 200 and not t1["data"]["done"], f"Turn 1 failed: {t1}"

    status, t2 = _req(
        "POST",
        f"{base}/checkins/turn",
        {"elder_id": elder_id, "session_id": session_id, "text": "Chakkar toh nahi, par seena bhaari lag raha hai."},
        headers=elder_hdr,
    )
    assert status == 200, f"Turn 2 failed: {t2}"
    assert t2["data"]["risk_level"] == "critical", f"Expected critical risk: {t2}"
    assert t2["data"]["call_emergency_112"] is True
    assert "112" in t2["data"]["reply_text"]
    alert_id = t2["data"]["alert_id"]
    assert alert_id, "Expected alert_id on critical check-in"

    status, alerts_resp = _req("GET", f"{base}/elders/{elder_id}/alerts", headers=auth_hdr)
    assert status == 200 and any(a["alert_id"] == alert_id for a in alerts_resp["data"]["alerts"])

    status, ack_resp = _req("POST", f"{base}/alerts/{alert_id}/ack", headers=auth_hdr)
    assert status == 200 and ack_resp["data"]["status"] == "acknowledged"

    print(f"Smoke test PASSED against {base} (elder={elder_id}, alert={alert_id}).")


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    run_smoke_test(url)
