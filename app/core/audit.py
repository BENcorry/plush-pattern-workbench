"""操作审计日志（FR-60 / AC-60）。每次写操作必须调用。"""
from __future__ import annotations

import json
import sqlite3

from .db import now_iso


def log(conn: sqlite3.Connection, actor: str, action: str,
        target_type: str, target_id: int | None = None,
        detail: dict | None = None) -> None:
    conn.execute(
        "INSERT INTO audit_log(actor,action,target_type,target_id,detail_json,created_at) "
        "VALUES(?,?,?,?,?,?)",
        (actor, action, target_type, target_id,
         json.dumps(detail or {}, ensure_ascii=False), now_iso()),
    )
