from __future__ import annotations

import json
import sqlite3
import threading
from decimal import Decimal
from typing import Any, Protocol

from common.aws_clients import get_boto_resource
from common.config import get_settings
from common.errors import ConflictError
from common.models import AlertRecord, CheckInRecord, ElderProfile, MemoryRecord


def _to_dynamodb(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_dynamodb(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_to_dynamodb(v) for v in obj]
    return obj


def _from_dynamodb(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        if obj % 1 == 0:
            return int(obj)
        return float(obj)
    if isinstance(obj, dict):
        return {k: _from_dynamodb(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_from_dynamodb(v) for v in obj]
    if hasattr(obj, "value") and isinstance(obj.value, (bytes, bytearray)):
        return bytes(obj.value)
    return obj


class DatabaseAdapter(Protocol):
    def put_elder(self, elder: ElderProfile) -> None: ...
    def get_elder(self, elder_id: str) -> ElderProfile | None: ...
    def list_elders_by_owner(self, owner_user_id: str) -> list[ElderProfile]: ...
    def list_all_elders(self) -> list[ElderProfile]: ...

    def put_checkin(self, checkin: CheckInRecord, expected_version: int | None = None) -> None: ...
    def get_recent_checkins(self, elder_id: str, limit: int = 3) -> list[CheckInRecord]: ...
    def list_checkins_range(
        self, elder_id: str, start_ts: str | None = None, end_ts: str | None = None, limit: int = 100
    ) -> list[CheckInRecord]: ...

    def put_memory(self, memory: MemoryRecord) -> None: ...
    def list_memories(self, elder_id: str, limit: int = 60) -> list[MemoryRecord]: ...

    def put_alert(self, alert: AlertRecord) -> None: ...
    def list_alerts(self, elder_id: str, limit: int = 50) -> list[AlertRecord]: ...
    def get_alert_by_id(self, alert_id: str) -> AlertRecord | None: ...
    def update_alert(self, alert: AlertRecord) -> None: ...


class DynamoDBAdapter:
    def __init__(self) -> None:
        settings = get_settings()
        ddb = get_boto_resource("dynamodb", settings.aws_region)
        self._elders = ddb.Table(settings.elders_table)
        self._checkins = ddb.Table(settings.checkins_table)
        self._memory = ddb.Table(settings.memory_table)
        self._alerts = ddb.Table(settings.alerts_table)

    def put_elder(self, elder: ElderProfile) -> None:
        self._elders.put_item(Item=_to_dynamodb(elder.model_dump()))

    def get_elder(self, elder_id: str) -> ElderProfile | None:
        resp = self._elders.get_item(Key={"elder_id": elder_id})
        item = resp.get("Item")
        if not item:
            return None
        return ElderProfile.model_validate(_from_dynamodb(item))

    def list_elders_by_owner(self, owner_user_id: str) -> list[ElderProfile]:
        from boto3.dynamodb.conditions import Key  # type: ignore[import-not-found]

        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "IndexName": "owner-index",
            "KeyConditionExpression": Key("owner_user_id").eq(owner_user_id),
        }
        while True:
            resp = self._elders.query(**kwargs)
            items.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return [ElderProfile.model_validate(_from_dynamodb(i)) for i in items]

    def list_all_elders(self) -> list[ElderProfile]:
        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {}
        while True:
            resp = self._elders.scan(**kwargs)
            items.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return [ElderProfile.model_validate(_from_dynamodb(i)) for i in items]

    def put_checkin(self, checkin: CheckInRecord, expected_version: int | None = None) -> None:
        from boto3.dynamodb.conditions import Attr  # type: ignore[import-not-found]
        from botocore.exceptions import ClientError  # type: ignore[import-not-found]

        item = _to_dynamodb(checkin.model_dump())
        kwargs: dict[str, Any] = {"Item": item}
        if expected_version is not None:
            if expected_version == 0:
                kwargs["ConditionExpression"] = Attr("elder_id").not_exists()
            else:
                kwargs["ConditionExpression"] = Attr("version").eq(expected_version)
        try:
            self._checkins.put_item(**kwargs)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise ConflictError("Concurrent check-in update detected. Please retry.") from exc
            raise

    def get_recent_checkins(self, elder_id: str, limit: int = 3) -> list[CheckInRecord]:
        from boto3.dynamodb.conditions import Key  # type: ignore[import-not-found]

        resp = self._checkins.query(
            KeyConditionExpression=Key("elder_id").eq(elder_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [CheckInRecord.model_validate(_from_dynamodb(i)) for i in resp.get("Items", [])]

    def list_checkins_range(
        self, elder_id: str, start_ts: str | None = None, end_ts: str | None = None, limit: int = 100
    ) -> list[CheckInRecord]:
        from boto3.dynamodb.conditions import Key  # type: ignore[import-not-found]

        key_cond = Key("elder_id").eq(elder_id)
        if start_ts and end_ts:
            key_cond = key_cond & Key("ts").between(start_ts, end_ts)
        elif start_ts:
            key_cond = key_cond & Key("ts").gte(start_ts)
        elif end_ts:
            key_cond = key_cond & Key("ts").lte(end_ts)

        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": key_cond,
            "ScanIndexForward": False,
            "Limit": limit,
        }
        while len(items) < limit:
            resp = self._checkins.query(**kwargs)
            items.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp or len(items) >= limit:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return [CheckInRecord.model_validate(_from_dynamodb(i)) for i in items[:limit]]

    def put_memory(self, memory: MemoryRecord) -> None:
        from boto3.dynamodb.types import Binary  # type: ignore[import-not-found]

        data = memory.model_dump()
        emb = data.pop("embedding", None)
        item = _to_dynamodb(data)
        if emb is not None:
            item["embedding"] = Binary(emb)
        self._memory.put_item(Item=item)

    def list_memories(self, elder_id: str, limit: int = 60) -> list[MemoryRecord]:
        from boto3.dynamodb.conditions import Key  # type: ignore[import-not-found]

        resp = self._memory.query(
            KeyConditionExpression=Key("elder_id").eq(elder_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [MemoryRecord.model_validate(_from_dynamodb(i)) for i in resp.get("Items", [])]

    def put_alert(self, alert: AlertRecord) -> None:
        self._alerts.put_item(Item=_to_dynamodb(alert.model_dump()))

    def list_alerts(self, elder_id: str, limit: int = 50) -> list[AlertRecord]:
        from boto3.dynamodb.conditions import Key  # type: ignore[import-not-found]

        resp = self._alerts.query(
            KeyConditionExpression=Key("elder_id").eq(elder_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [AlertRecord.model_validate(_from_dynamodb(i)) for i in resp.get("Items", [])]

    def get_alert_by_id(self, alert_id: str) -> AlertRecord | None:
        from boto3.dynamodb.conditions import Key  # type: ignore[import-not-found]

        resp = self._alerts.query(
            IndexName="alert-id-index",
            KeyConditionExpression=Key("alert_id").eq(alert_id),
            Limit=1,
        )
        items = resp.get("Items", [])
        if not items:
            return None
        return AlertRecord.model_validate(_from_dynamodb(items[0]))

    def update_alert(self, alert: AlertRecord) -> None:
        self._alerts.put_item(Item=_to_dynamodb(alert.model_dump()))


class LocalSQLiteDatabaseAdapter:
    def __init__(self, db_path: str | None = None) -> None:
        self._db_path = db_path or get_settings().local_db_path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS elders (
                    elder_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_elders_owner ON elders(owner_user_id);

                CREATE TABLE IF NOT EXISTS checkins (
                    elder_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (elder_id, ts)
                );

                CREATE TABLE IF NOT EXISTS memory (
                    elder_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    embedding BLOB,
                    PRIMARY KEY (elder_id, ts)
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    elder_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    alert_id TEXT NOT NULL UNIQUE,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (elder_id, ts)
                );
                CREATE INDEX IF NOT EXISTS idx_alerts_alert_id ON alerts(alert_id);

                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
                """
            )
            self._conn.commit()

    def clear_all(self) -> None:
        with self._lock:
            self._conn.executescript(
                "DELETE FROM elders; DELETE FROM checkins; DELETE FROM memory; DELETE FROM alerts; DELETE FROM users;"
            )
            self._conn.commit()

    def put_elder(self, elder: ElderProfile) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO elders (elder_id, owner_user_id, payload) VALUES (?, ?, ?)",
                (elder.elder_id, elder.owner_user_id, elder.model_dump_json()),
            )
            self._conn.commit()

    def get_elder(self, elder_id: str) -> ElderProfile | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM elders WHERE elder_id = ?", (elder_id,)
            ).fetchone()
            if not row:
                return None
            return ElderProfile.model_validate_json(row["payload"])

    def list_elders_by_owner(self, owner_user_id: str) -> list[ElderProfile]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM elders WHERE owner_user_id = ? ORDER BY elder_id ASC",
                (owner_user_id,),
            ).fetchall()
            return [ElderProfile.model_validate_json(r["payload"]) for r in rows]

    def list_all_elders(self) -> list[ElderProfile]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM elders ORDER BY elder_id ASC").fetchall()
            return [ElderProfile.model_validate_json(r["payload"]) for r in rows]

    def put_checkin(self, checkin: CheckInRecord, expected_version: int | None = None) -> None:
        with self._lock:
            existing = self._conn.execute(
                "SELECT version FROM checkins WHERE elder_id = ? AND ts = ?",
                (checkin.elder_id, checkin.ts),
            ).fetchone()
            if expected_version is not None:
                if expected_version == 0 and existing is not None:
                    raise ConflictError("Check-in record already exists.")
                if expected_version > 0 and (
                    existing is None or int(existing["version"]) != expected_version
                ):
                    raise ConflictError("Concurrent check-in update detected. Please retry.")
            self._conn.execute(
                """
                INSERT OR REPLACE INTO checkins (elder_id, ts, session_id, version, payload)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    checkin.elder_id,
                    checkin.ts,
                    checkin.session_id,
                    checkin.version,
                    checkin.model_dump_json(),
                ),
            )
            self._conn.commit()

    def get_recent_checkins(self, elder_id: str, limit: int = 3) -> list[CheckInRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM checkins WHERE elder_id = ? ORDER BY ts DESC LIMIT ?",
                (elder_id, limit),
            ).fetchall()
            return [CheckInRecord.model_validate_json(r["payload"]) for r in rows]

    def list_checkins_range(
        self, elder_id: str, start_ts: str | None = None, end_ts: str | None = None, limit: int = 100
    ) -> list[CheckInRecord]:
        with self._lock:
            clauses = ["elder_id = ?"]
            params: list[Any] = [elder_id]
            if start_ts:
                clauses.append("ts >= ?")
                params.append(start_ts)
            if end_ts:
                clauses.append("ts <= ?")
                params.append(end_ts)
            params.append(limit)
            sql = f"SELECT payload FROM checkins WHERE {' AND '.join(clauses)} ORDER BY ts DESC LIMIT ?"
            rows = self._conn.execute(sql, tuple(params)).fetchall()
            return [CheckInRecord.model_validate_json(r["payload"]) for r in rows]

    def put_memory(self, memory: MemoryRecord) -> None:
        with self._lock:
            data = memory.model_dump(exclude={"embedding"})
            self._conn.execute(
                """
                INSERT OR REPLACE INTO memory (elder_id, ts, payload, embedding)
                VALUES (?, ?, ?, ?)
                """,
                (memory.elder_id, memory.ts, json.dumps(data, ensure_ascii=False), memory.embedding),
            )
            self._conn.commit()

    def list_memories(self, elder_id: str, limit: int = 60) -> list[MemoryRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload, embedding FROM memory WHERE elder_id = ? ORDER BY ts DESC LIMIT ?",
                (elder_id, limit),
            ).fetchall()
            results: list[MemoryRecord] = []
            for r in rows:
                data = json.loads(r["payload"])
                data["embedding"] = bytes(r["embedding"]) if r["embedding"] is not None else None
                results.append(MemoryRecord.model_validate(data))
            return results

    def put_alert(self, alert: AlertRecord) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO alerts (elder_id, ts, alert_id, payload)
                VALUES (?, ?, ?, ?)
                """,
                (alert.elder_id, alert.ts, alert.alert_id, alert.model_dump_json()),
            )
            self._conn.commit()

    def list_alerts(self, elder_id: str, limit: int = 50) -> list[AlertRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM alerts WHERE elder_id = ? ORDER BY ts DESC LIMIT ?",
                (elder_id, limit),
            ).fetchall()
            return [AlertRecord.model_validate_json(r["payload"]) for r in rows]

    def get_alert_by_id(self, alert_id: str) -> AlertRecord | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM alerts WHERE alert_id = ?", (alert_id,)
            ).fetchone()
            if not row:
                return None
            return AlertRecord.model_validate_json(row["payload"])

    def update_alert(self, alert: AlertRecord) -> None:
        self.put_alert(alert)

    def create_user(
        self, *, user_id: str, email: str, name: str, password_hash: str, created_at: str
    ) -> dict[str, str]:
        normalized_email = email.strip().lower()
        with self._lock:
            existing = self._conn.execute(
                "SELECT user_id FROM users WHERE email = ?", (normalized_email,)
            ).fetchone()
            if existing is not None:
                raise ConflictError("An account with this email already exists.")
            self._conn.execute(
                """
                INSERT INTO users (user_id, email, name, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, normalized_email, name.strip(), password_hash, created_at),
            )
            self._conn.commit()
        return {"user_id": user_id, "email": normalized_email, "name": name.strip()}

    def get_user_by_email(self, email: str) -> dict[str, str] | None:
        normalized_email = email.strip().lower()
        with self._lock:
            row = self._conn.execute(
                "SELECT user_id, email, name, password_hash, created_at FROM users WHERE email = ?",
                (normalized_email,),
            ).fetchone()
            if not row:
                return None
            return {
                "user_id": str(row["user_id"]),
                "email": str(row["email"]),
                "name": str(row["name"]),
                "password_hash": str(row["password_hash"]),
                "created_at": str(row["created_at"]),
            }


_DB_INSTANCE: DatabaseAdapter | None = None


def get_database() -> DatabaseAdapter:
    global _DB_INSTANCE
    if _DB_INSTANCE is None:
        settings = get_settings()
        if settings.is_mock:
            _DB_INSTANCE = LocalSQLiteDatabaseAdapter(settings.local_db_path)
        else:
            _DB_INSTANCE = DynamoDBAdapter()
    return _DB_INSTANCE


def set_database_override(db: DatabaseAdapter | None) -> None:
    global _DB_INSTANCE
    _DB_INSTANCE = db
