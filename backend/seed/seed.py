from __future__ import annotations

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_SRC_DIR = _BACKEND_DIR / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from common.auth import generate_elder_token
from common.config import get_settings
from common.database import LocalSQLiteDatabaseAdapter, get_database
from common.embeddings import get_embedding_adapter
from common.memory import store_memory
from common.models import AlertRecipient, AlertRecord, CheckInRecord, ConversationTurn, ElderProfile
from common.time_utils import to_iso_utc, utc_now

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "kamala_devi.json"


def seed_kamala_devi(
    owner_user_id: str | None = None,
    reset: bool = False,
    generate_link: bool = True,
) -> dict[str, object]:
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    db = get_database()
    embedder = get_embedding_adapter()

    if reset and isinstance(db, LocalSQLiteDatabaseAdapter):
        db.clear_all()

    now = utc_now()
    now_iso = to_iso_utc(now)

    elder_raw = dict(data["elder"])
    if owner_user_id:
        elder_raw["owner_user_id"] = owner_user_id

    raw_token: str | None = None
    if generate_link:
        raw_token, token_hash, token_expires = generate_elder_token()
        elder_raw["elder_token_hash"] = token_hash
        elder_raw["token_expires_at"] = token_expires

    elder_raw["created_at"] = to_iso_utc(now - timedelta(days=8))
    elder_raw["updated_at"] = now_iso

    elder = ElderProfile.model_validate(elder_raw)
    db.put_elder(elder)

    seeded_checkins = 0
    seeded_memories = 0
    seeded_alerts = 0

    for idx, day in enumerate(data["history_days"], start=1):
        day_dt = (now - timedelta(days=int(day["days_ago"]))).replace(
            hour=int(day["hour_utc"]),
            minute=int(day["minute_utc"]),
            second=10,
            microsecond=0,
        )
        ts_iso = to_iso_utc(day_dt)
        session_id = f"ses_01JFSEEDKAMALA00000000000{idx}"

        turns = [
            ConversationTurn(
                role=t["role"],
                text=t["text"],
                ts=to_iso_utc(day_dt + timedelta(seconds=i * 18)),
            )
            for i, t in enumerate(day["turns"])
        ]

        trace = {
            "profile_facts": {
                "name": elder.name,
                "age": elder.age,
                "city": elder.city,
                "conditions": elder.conditions,
                "medicines": [m.model_dump() for m in elder.medicines],
            },
            "extracted_facts": day["extracted"],
            "weather": {
                "city": elder.city,
                "available": True,
                "temp_c": 4.0,
                "condition": "Cold Wave & Dense Fog",
                "aqi": 285,
                "aqi_category": "Very Unhealthy",
                "observed_at": ts_iso,
                "source": "synthetic-seed",
            },
            "safety_evaluation": {
                "model_risk": day["model_risk"],
                "final_risk": day["risk_level"],
                "rule_flags": day["rule_flags"],
            },
            "trigger_excerpts": [t.model_dump() for t in turns],
        }

        alert_id: str | None = None
        if "seed_alert" in day:
            sa = day["seed_alert"]
            alert_id = sa["alert_id"]
            primary = elder.contacts[0]
            alert = AlertRecord(
                elder_id=elder.elder_id,
                ts=ts_iso,
                alert_id=alert_id,
                risk_level=sa["risk_level"],
                kind=sa["kind"],
                recipients=[
                    AlertRecipient(
                        name=primary.name,
                        channel="email",
                        address=primary.email,
                        role=primary.role,
                    )
                ],
                message=f"Winter Saathi {sa['risk_level'].upper()} alert for {elder.name}: "
                + "; ".join(day["reasons"]),
                reasons=day["reasons"],
                trace=trace,
                status=sa["status"],
                publication_status="seeded_synthetic",
                sns_message_id=f"seed-msg-{idx}",
                idempotency_key=f"seed:{elder.elder_id}:day-{day['days_ago']}",
            )
            db.put_alert(alert)
            seeded_alerts += 1

        checkin = CheckInRecord(
            elder_id=elder.elder_id,
            ts=ts_iso,
            session_id=session_id,
            status=day["status"],
            turns=turns,
            extracted=day["extracted"],
            model_risk=day["model_risk"],
            risk_level=day["risk_level"],
            rule_flags=day["rule_flags"],
            reasons=day["reasons"],
            response_delay_sec=float(day["response_delay_sec"]),
            alert_id=alert_id,
            trace=trace,
            version=1,
        )
        db.put_checkin(checkin)
        seeded_checkins += 1

        store_memory(
            elder_id=elder.elder_id,
            ts=ts_iso,
            summary=day["memory_summary"],
            tags=day["memory_tags"],
            risk_level=day["risk_level"],
            db=db,
            embedder=embedder,
        )
        seeded_memories += 1

    settings = get_settings()
    elder_url = (
        f"{settings.frontend_base_url.rstrip('/')}/elder/{elder.elder_id}?token={raw_token}"
        if raw_token
        else None
    )
    return {
        "elder_id": elder.elder_id,
        "owner_user_id": elder.owner_user_id,
        "checkins_seeded": seeded_checkins,
        "memories_seeded": seeded_memories,
        "alerts_seeded": seeded_alerts,
        "elder_url": elder_url,
        "elder_token": raw_token,
        "aws_mode": settings.aws_mode,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Winter Saathi synthetic demo data (Kamala Devi).")
    parser.add_argument("--user", default="c3f1-demo", help="Owner Cognito sub or demo user id")
    parser.add_argument("--reset", action="store_true", help="Clear local SQLite database before seeding")
    parser.add_argument("--no-link", action="store_true", help="Do not rotate/generate elder access link")
    args = parser.parse_args()

    result = seed_kamala_devi(
        owner_user_id=args.user,
        reset=args.reset,
        generate_link=not args.no_link,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "elder_token"}, indent=2))


if __name__ == "__main__":
    main()
