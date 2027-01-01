"""Postgres (DATABASE_URL, e.g. Neon) online; SQLite locally. One connection per request."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL:
    import psycopg
    from psycopg.rows import dict_row
    IntegrityError = psycopg.IntegrityError
else:
    IntegrityError = sqlite3.IntegrityError

DB_PATH = os.getenv("DB_PATH", str(Path(__file__).resolve().parent.parent / "collab.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('student','faculty','company')),
  name TEXT NOT NULL,
  organisation TEXT NOT NULL DEFAULT '',
  headline TEXT NOT NULL DEFAULT '',
  bio TEXT NOT NULL DEFAULT '',
  skills TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS opportunities (
  id INTEGER PRIMARY KEY,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('internship','project','research','training')),
  audience TEXT NOT NULL CHECK (audience IN ('student','faculty','company','any')),
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  required_skills TEXT NOT NULL DEFAULT '[]',
  preferred_skills TEXT NOT NULL DEFAULT '[]',
  location TEXT NOT NULL DEFAULT '',
  compensation TEXT NOT NULL DEFAULT '',
  deadline TEXT,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','closed')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY,
  opportunity_id INTEGER NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  applicant_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  origin TEXT NOT NULL CHECK (origin IN ('application','invitation')),
  status TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (opportunity_id, applicant_id)
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  actor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  status TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS proposals (
  id INTEGER PRIMARY KEY,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  source_text TEXT NOT NULL,
  draft TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS embeddings (
  key TEXT PRIMARY KEY,
  vector TEXT NOT NULL
);
"""

JSON_FIELDS = ("skills", "required_skills", "preferred_skills")


class _Postgres:
    """Lets the same "?" queries run on Postgres."""

    def __init__(self):
        # prepare_threshold=None keeps Neon's pooled connection string working.
        self.conn = psycopg.connect(DATABASE_URL, autocommit=True, row_factory=dict_row,
                                    prepare_threshold=None, connect_timeout=15)

    def execute(self, sql, params=()):
        return self.conn.execute(sql.replace("?", "%s"), params)

    def close(self):
        self.conn.close()


def _sqlite():
    conn = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connect(write: bool = False):
    """Autocommit connection; write=True wraps the block in one transaction."""
    conn = _Postgres() if DATABASE_URL else _sqlite()
    try:
        if write:
            conn.execute("BEGIN" if DATABASE_URL else "BEGIN IMMEDIATE")
        yield conn
        if write:
            conn.execute("COMMIT")
    except BaseException:
        if write:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass  # keep the original error
        raise
    finally:
        conn.close()


def init() -> None:
    schema = SCHEMA
    if DATABASE_URL:
        schema = schema.replace("id INTEGER PRIMARY KEY", "id SERIAL PRIMARY KEY")
    with connect() as conn:
        if not DATABASE_URL:
            conn.execute("PRAGMA journal_mode = WAL")
        for statement in schema.split(";"):
            if statement.strip():
                conn.execute(statement)
        if DATABASE_URL:  # databases created before companies could be an audience
            row = conn.execute("SELECT pg_get_constraintdef(oid) AS d FROM pg_constraint "
                               "WHERE conname = 'opportunities_audience_check'").fetchone()
            if row and "company" not in row["d"]:
                conn.execute("ALTER TABLE opportunities DROP CONSTRAINT opportunities_audience_check, "
                             "ADD CONSTRAINT opportunities_audience_check "
                             "CHECK (audience IN ('student','faculty','company','any'))")


def row_dict(row) -> dict:
    data = dict(row)
    for field in JSON_FIELDS:
        if field in data:
            data[field] = json.loads(data[field])
    data.pop("password_hash", None)
    return data
