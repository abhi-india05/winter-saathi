from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path

SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

os.environ["AWS_MODE"] = "mock"
os.environ["APP_ENV"] = "test"

from common.agent import LocalDeterministicLLMAdapter, set_llm_adapter_override
from common.config import reset_settings_cache
from common.database import LocalSQLiteDatabaseAdapter, set_database_override
from common.embeddings import LocalDeterministicEmbeddingAdapter, set_embedding_adapter_override
from common.models import ConsentRecord, ElderProfile, EmergencyContact, Medicine
from common.notifications import LocalMockNotificationAdapter, set_notification_adapter_override
from common.speech import LocalMockSpeechAdapter, set_speech_adapter_override
from common.time_utils import utc_now_iso
from common.weather import LocalMockWeatherAdapter, set_weather_adapter_override


def make_test_env() -> tuple[LocalSQLiteDatabaseAdapter, LocalMockNotificationAdapter, str]:
    reset_settings_cache()
    fd, path = tempfile.mkstemp(prefix="ws_test_", suffix=".sqlite")
    os.close(fd)
    db = LocalSQLiteDatabaseAdapter(path)
    notifier = LocalMockNotificationAdapter()
    set_database_override(db)
    set_llm_adapter_override(LocalDeterministicLLMAdapter())
    set_embedding_adapter_override(LocalDeterministicEmbeddingAdapter())
    set_weather_adapter_override(LocalMockWeatherAdapter())
    set_speech_adapter_override(LocalMockSpeechAdapter())
    set_notification_adapter_override(notifier)
    return db, notifier, path


def cleanup_test_env(path: str) -> None:
    set_database_override(None)
    set_llm_adapter_override(None)
    set_embedding_adapter_override(None)
    set_weather_adapter_override(None)
    set_speech_adapter_override(None)
    set_notification_adapter_override(None)
    if os.path.exists(path):
        with contextlib.suppress(OSError):
            os.remove(path)


def sample_kamala_elder(owner_user_id: str = "c3f1-demo", elder_id: str = "eld_01TESTKAMALA") -> ElderProfile:
    now = utc_now_iso()
    return ElderProfile(
        elder_id=elder_id,
        owner_user_id=owner_user_id,
        name="Kamala Devi",
        age=74,
        language="hi-IN",
        city="Delhi",
        lat=28.6139,
        lon=77.2090,
        timezone="Asia/Kolkata",
        conditions=["hypertension", "mild COPD"],
        medicines=[
            Medicine(med_id="m1", name="amlodipine", dose="5 mg", time="08:00", purpose="blood pressure"),
            Medicine(med_id="m2", name="salbutamol inhaler", dose="2 puffs", time="as needed", purpose="breathing"),
        ],
        allergies=["penicillin"],
        contacts=[
            EmergencyContact(name="Rohan Sharma", relation="son", email="rohan@example.com", phone="+91-9000000001", priority=1, role="family"),
            EmergencyContact(name="Priya Sharma", relation="daughter", email="priya@example.com", phone="+91-9000000003", priority=2, role="family"),
            EmergencyContact(name="Meera Devi", relation="ASHA volunteer", email="meera@example.com", phone="+91-9000000002", priority=3, role="volunteer"),
        ],
        consent=ConsentRecord(given=True, given_by="Kamala Devi", given_at=now, scope="daily_voice_wellbeing_checkin_and_family_alerts"),
        checkin_times=["09:00"],
        festive_mode=False,
        created_at=now,
        updated_at=now,
    )
