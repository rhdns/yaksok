"""약속 저장소. 약속 하나 = JSON 문서 하나.

- DATABASE_URL 이 있으면 PostgreSQL(예: Neon 무료)에 저장한다. 무료 서버는 잠들 때 파일이 지워지므로 공개 주소에서는 이것을 쓴다.
- 없으면 data/yaksok.db (SQLite) 에 저장한다(내 PC에서 돌릴 때).
여럿이 동시에 답해도 섞이지 않도록 고칠 때는 update(id, fn) 로 읽고-고치고-쓰기를 한 번에 한다
(PostgreSQL 은 SELECT ... FOR UPDATE 로 줄을 잠근다).
"""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
DB = Path(os.getenv("YAKSOK_DB", ROOT / "data" / "yaksok.db"))
PG_URL = os.getenv("DATABASE_URL", "").strip()
_lock = threading.RLock()


def new_id(n: int = 6) -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


# ---------- PostgreSQL ----------
_pg_ready = False


def _pg():
    global _pg_ready
    import psycopg
    conn = psycopg.connect(PG_URL, autocommit=False, connect_timeout=10)
    if not _pg_ready:
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS meetings (id TEXT PRIMARY KEY, doc TEXT NOT NULL, updated DOUBLE PRECISION)")
        conn.commit()
        _pg_ready = True
    return conn


# ---------- SQLite ----------
def _sq():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS meetings (id TEXT PRIMARY KEY, doc TEXT NOT NULL, updated REAL)")
    return c


def get(mid: str) -> dict | None:
    if PG_URL:
        with _pg() as conn, conn.cursor() as cur:
            cur.execute("SELECT doc FROM meetings WHERE id=%s", (mid,))
            row = cur.fetchone()
    else:
        with _lock, _sq() as c:
            row = c.execute("SELECT doc FROM meetings WHERE id=?", (mid,)).fetchone()
    return json.loads(row[0]) if row else None


def put(doc: dict) -> None:
    data = json.dumps(doc, ensure_ascii=False)
    if PG_URL:
        with _pg() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO meetings (id, doc, updated) VALUES (%s,%s,%s) "
                        "ON CONFLICT (id) DO UPDATE SET doc=EXCLUDED.doc, updated=EXCLUDED.updated",
                        (doc["id"], data, time.time()))
        return
    with _lock, _sq() as c:
        c.execute("INSERT OR REPLACE INTO meetings (id, doc, updated) VALUES (?,?,?)", (doc["id"], data, time.time()))


def update(mid: str, fn: Callable[[dict], None]) -> dict:
    if PG_URL:
        with _pg() as conn, conn.cursor() as cur:
            cur.execute("SELECT doc FROM meetings WHERE id=%s FOR UPDATE", (mid,))
            row = cur.fetchone()
            if not row:
                raise KeyError(mid)
            doc = json.loads(row[0])
            fn(doc)
            cur.execute("UPDATE meetings SET doc=%s, updated=%s WHERE id=%s",
                        (json.dumps(doc, ensure_ascii=False), time.time(), mid))
        return doc
    with _lock:
        doc = get(mid)
        if doc is None:
            raise KeyError(mid)
        fn(doc)
        put(doc)
        return doc


def all_ids() -> list[str]:
    if PG_URL:
        with _pg() as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM meetings ORDER BY updated DESC")
            return [r[0] for r in cur.fetchall()]
    with _lock, _sq() as c:
        return [r[0] for r in c.execute("SELECT id FROM meetings ORDER BY updated DESC")]
