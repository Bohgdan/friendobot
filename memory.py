import json
import os
import sqlite3
from datetime import datetime

DB_PATH = os.getenv("DB_PATH", "mentor.db")


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def init_db():
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS profile (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                role      TEXT    NOT NULL,
                content   TEXT    NOT NULL,
                ts        TEXT    NOT NULL
            )
        """)
        conn.commit()


def get_profile() -> dict:
    with _conn() as conn:
        row = conn.execute(
            "SELECT value FROM profile WHERE key = 'data'"
        ).fetchone()
    return json.loads(row[0]) if row else {}


def save_profile(profile: dict):
    with _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO profile (key, value) VALUES ('data', ?)",
            (json.dumps(profile, ensure_ascii=False),),
        )
        conn.commit()


def add_message(role: str, content: str):
    with _conn() as conn:
        conn.execute(
            "INSERT INTO messages (role, content, ts) VALUES (?, ?, ?)",
            (role, content, datetime.now().isoformat()),
        )
        conn.commit()


def get_recent_messages(limit: int = 8) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    # возвращаем в хронологическом порядке
    return [{"role": r[0], "content": r[1]} for r in reversed(rows)]


def clear_history():
    with _conn() as conn:
        conn.execute("DELETE FROM messages")
        conn.commit()
