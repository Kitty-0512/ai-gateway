"""统一会话存储；配置 MySQL 时持久化，离线日志演示时使用内存。"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text

from app.core.config import get_settings
from app.services.sql.db_utils import get_db_sync


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, dict[str, Any]] = {}
        settings = get_settings()
        self._persistent = bool(settings.mysql_host and settings.mysql_password)

    def create(self, mode: str = "sql") -> str:
        sid = uuid.uuid4().hex[:16]
        session = {"session_id": sid, "mode": mode, "created_at": _now(),
                   "messages": [], "meta": {}}
        if self._persistent:
            db = get_db_sync()
            try:
                db.execute(text(
                    "INSERT INTO app_sessions (session_id, mode, created_at, meta_json) "
                    "VALUES (:sid, :mode, :created, :meta)"
                ), {"sid": sid, "mode": mode, "created": session["created_at"], "meta": "{}"})
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
        self._sessions[sid] = session
        return sid

    def get(self, session_id: str) -> dict[str, Any] | None:
        if not self._persistent:
            return self._sessions.get(session_id)
        db = get_db_sync()
        try:
            row = db.execute(text(
                "SELECT session_id, mode, created_at, meta_json FROM app_sessions "
                "WHERE session_id = :sid"
            ), {"sid": session_id}).fetchone()
            if not row:
                return None
            messages = db.execute(text(
                "SELECT role, content, created_at FROM app_session_messages "
                "WHERE session_id = :sid ORDER BY id"
            ), {"sid": session_id}).fetchall()
            return {
                "session_id": row[0], "mode": row[1], "created_at": row[2],
                "meta": json.loads(row[3] or "{}"),
                "messages": [{"role": m[0], "content": m[1], "timestamp": m[2]}
                             for m in messages],
            }
        finally:
            db.close()

    def get_or_create(self, session_id: str | None, mode: str = "sql") -> dict[str, Any]:
        existing = self.get(session_id) if session_id else None
        return existing if existing else self.get(self.create(mode))

    def update(self, session_id: str, **kwargs: Any) -> None:
        session = self.get(session_id)
        if not session:
            return
        session.update(kwargs)
        if self._persistent:
            db = get_db_sync()
            try:
                db.execute(text(
                    "UPDATE app_sessions SET mode = :mode, meta_json = :meta "
                    "WHERE session_id = :sid"
                ), {"mode": session["mode"], "meta": json.dumps(session.get("meta") or {},
                       ensure_ascii=False, default=str), "sid": session_id})
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
        else:
            self._sessions[session_id] = session

    def append_message(self, session_id: str, role: str, content: str) -> None:
        message = {"role": role, "content": content, "timestamp": _now()}
        if self._persistent:
            db = get_db_sync()
            try:
                db.execute(text(
                    "INSERT INTO app_session_messages (session_id, role, content, created_at) "
                    "VALUES (:sid, :role, :content, :created)"
                ), {"sid": session_id, "role": role, "content": content,
                    "created": message["timestamp"]})
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
        elif session_id in self._sessions:
            self._sessions[session_id]["messages"].append(message)

    def delete(self, session_id: str) -> bool:
        if self._persistent:
            db = get_db_sync()
            try:
                db.execute(text("DELETE FROM app_session_messages WHERE session_id = :sid"),
                           {"sid": session_id})
                result = db.execute(text("DELETE FROM app_sessions WHERE session_id = :sid"),
                                    {"sid": session_id})
                db.commit()
                return result.rowcount > 0
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
        return self._sessions.pop(session_id, None) is not None

    def list_sessions(self, mode: str | None = None) -> list[dict[str, Any]]:
        if self._persistent:
            db = get_db_sync()
            try:
                rows = db.execute(text("""
                    SELECT s.session_id, s.mode, s.created_at, COUNT(m.id) AS message_count
                    FROM app_sessions s
                    LEFT JOIN app_session_messages m ON m.session_id = s.session_id
                    WHERE (:mode IS NULL OR s.mode = :mode)
                    GROUP BY s.session_id, s.mode, s.created_at
                    ORDER BY s.created_at DESC
                """), {"mode": mode}).fetchall()
                return [{"session_id": r[0], "mode": r[1], "created_at": r[2],
                         "message_count": int(r[3])} for r in rows]
            finally:
                db.close()
        return [{"session_id": s["session_id"], "mode": s["mode"],
                 "created_at": s["created_at"], "message_count": len(s["messages"])}
                for s in self._sessions.values() if mode is None or s["mode"] == mode]


store = SessionStore()
