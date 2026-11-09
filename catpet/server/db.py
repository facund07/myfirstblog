"""SQLite-сховище. Для двох гравців цього більш ніж достатньо."""

import json
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id       INTEGER PRIMARY KEY,
    first_name  TEXT NOT NULL DEFAULT '',
    username    TEXT,
    nickname    TEXT,
    pair_id     INTEGER REFERENCES pairs(id),
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pairs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    invite_code   TEXT UNIQUE NOT NULL,
    pet_name      TEXT,
    pet_birthday  TEXT,            -- YYYY-MM-DD
    pet_gender    TEXT,            -- 'm' | 'f'
    together_since TEXT,           -- YYYY-MM-DD, необов'язково
    coins         INTEGER NOT NULL DEFAULT 50,
    satiety       REAL NOT NULL DEFAULT 70,
    happiness     REAL NOT NULL DEFAULT 70,
    energy        REAL NOT NULL DEFAULT 80,
    sleeping      INTEGER NOT NULL DEFAULT 0,
    last_tick     REAL NOT NULL,   -- unix time
    owned         TEXT NOT NULL,   -- JSON list
    equipped      TEXT NOT NULL,   -- JSON {slot: item_id}
    flags         TEXT NOT NULL DEFAULT '{}',  -- JSON: які нагадування/передбачення вже надіслано
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS meals (
    pair_id  INTEGER NOT NULL,
    day      TEXT NOT NULL,        -- YYYY-MM-DD (локальний час)
    slot     TEXT NOT NULL,        -- 'morning' | 'evening'
    fed_by   INTEGER NOT NULL,
    ts       REAL NOT NULL,
    PRIMARY KEY (pair_id, day, slot)
);

CREATE TABLE IF NOT EXISTS scores (
    pair_id  INTEGER NOT NULL,
    day      TEXT NOT NULL,
    tg_id    INTEGER NOT NULL,
    best     INTEGER NOT NULL DEFAULT 0,
    total    INTEGER NOT NULL DEFAULT 0,
    games    INTEGER NOT NULL DEFAULT 0,
    last_ts  REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (pair_id, day, tg_id)
);

CREATE TABLE IF NOT EXISTS events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    pair_id  INTEGER NOT NULL,
    ts       REAL NOT NULL,
    text     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_pair ON events(pair_id, id DESC);
"""

JSON_COLS = ("owned", "equipped", "flags")


class DB:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.lock = threading.RLock()

    # --- низькорівневі помічники ---
    def one(self, sql, *args):
        with self.lock:
            row = self.conn.execute(sql, args).fetchone()
        return dict(row) if row else None

    def all(self, sql, *args):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def run(self, sql, *args):
        with self.lock:
            return self.conn.execute(sql, args)

    # --- користувачі ---
    def upsert_user(self, tg_id: int, first_name: str, username: str | None):
        self.run(
            """INSERT INTO users (tg_id, first_name, username) VALUES (?, ?, ?)
               ON CONFLICT(tg_id) DO UPDATE SET first_name=excluded.first_name, username=excluded.username""",
            tg_id, first_name or "", username,
        )
        return self.one("SELECT * FROM users WHERE tg_id=?", tg_id)

    def get_user(self, tg_id: int):
        return self.one("SELECT * FROM users WHERE tg_id=?", tg_id)

    def members(self, pair_id: int):
        return self.all("SELECT * FROM users WHERE pair_id=? ORDER BY created_at, tg_id", pair_id)

    # --- пари ---
    def get_pair(self, pair_id: int):
        p = self.one("SELECT * FROM pairs WHERE id=?", pair_id)
        if p:
            for c in JSON_COLS:
                p[c] = json.loads(p[c])
        return p

    def pair_by_code(self, code: str):
        p = self.one("SELECT id FROM pairs WHERE invite_code=?", code.upper().strip())
        return self.get_pair(p["id"]) if p else None

    def all_pairs(self):
        return [self.get_pair(r["id"]) for r in self.all("SELECT id FROM pairs")]

    def create_pair(self, code: str, now: float, owned: list, equipped: dict) -> int:
        cur = self.run(
            "INSERT INTO pairs (invite_code, last_tick, owned, equipped) VALUES (?, ?, ?, ?)",
            code, now, json.dumps(owned), json.dumps(equipped),
        )
        return cur.lastrowid

    def save_pair(self, p: dict, *fields: str):
        sets, vals = [], []
        for f in fields:
            v = p[f]
            if f in JSON_COLS:
                v = json.dumps(v, ensure_ascii=False)
            sets.append(f"{f}=?")
            vals.append(v)
        self.run(f"UPDATE pairs SET {', '.join(sets)} WHERE id=?", *vals, p["id"])

    # --- події (стрічка "що відбувалось") ---
    def add_event(self, pair_id: int, ts: float, text: str):
        self.run("INSERT INTO events (pair_id, ts, text) VALUES (?, ?, ?)", pair_id, ts, text)
        self.run(
            "DELETE FROM events WHERE pair_id=? AND id NOT IN "
            "(SELECT id FROM events WHERE pair_id=? ORDER BY id DESC LIMIT 50)",
            pair_id, pair_id,
        )

    def events(self, pair_id: int, limit: int = 20):
        return self.all("SELECT ts, text FROM events WHERE pair_id=? ORDER BY id DESC LIMIT ?", pair_id, limit)
