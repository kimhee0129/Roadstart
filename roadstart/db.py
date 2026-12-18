import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .config import data_dir


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS tools (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
    description TEXT NOT NULL, source TEXT NOT NULL, native TEXT NOT NULL,
    search_text TEXT NOT NULL, updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS tool_kind ON tools(kind);
CREATE TABLE IF NOT EXISTS catalog_translations (
    tool_id TEXT PRIMARY KEY REFERENCES tools(id) ON DELETE CASCADE,
    source_hash TEXT NOT NULL, description TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS documents USING fts5(
    tool_id UNINDEXED, name, body, tokenize='unicode61'
);
CREATE TABLE IF NOT EXISTS vectors (
    tool_id TEXT NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
    model TEXT NOT NULL, digest TEXT NOT NULL, vector BLOB NOT NULL,
    PRIMARY KEY(tool_id,model)
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, project TEXT NOT NULL, updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recommendations (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    query_key TEXT NOT NULL, query TEXT NOT NULL, ranking TEXT NOT NULL,
    mode TEXT NOT NULL, updated TEXT NOT NULL, PRIMARY KEY(session_id,query_key)
);
CREATE TABLE IF NOT EXISTS project_sync (
    cwd TEXT PRIMARY KEY COLLATE NOCASE, updated TEXT NOT NULL,
    counts TEXT NOT NULL, warning_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS user_ratings (
    session_id TEXT NOT NULL, task_id TEXT NOT NULL, tool_id TEXT NOT NULL,
    stars INTEGER NOT NULL CHECK(typeof(stars)='integer' AND stars BETWEEN 1 AND 5),
    updated TEXT NOT NULL, PRIMARY KEY(session_id,task_id,tool_id),
    FOREIGN KEY(session_id,task_id,tool_id)
    REFERENCES tool_uses(session_id,task_id,tool_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS task_workspaces (
    session_id TEXT NOT NULL, query_key TEXT NOT NULL, cwd TEXT NOT NULL COLLATE NOCASE,
    PRIMARY KEY(session_id,query_key),
    FOREIGN KEY(session_id,query_key) REFERENCES recommendations(session_id,query_key)
    ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS task_workspaces_cwd ON task_workspaces(cwd);
CREATE TABLE IF NOT EXISTS task_workflow_overrides (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL, key TEXT NOT NULL, stage TEXT NOT NULL,
    PRIMARY KEY(session_id,task_id)
);
CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    tool_id TEXT NOT NULL, context TEXT NOT NULL, author TEXT NOT NULL, scope TEXT NOT NULL,
    feedback TEXT NOT NULL, updated TEXT NOT NULL,
    UNIQUE(session_id,tool_id,context,author,scope)
);
CREATE INDEX IF NOT EXISTS evaluations_tool ON evaluations(tool_id,updated);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY, model TEXT NOT NULL, operation TEXT NOT NULL,
    tokens INTEGER NOT NULL, cost REAL, created TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: Path | None = None):
        from . import experience, management, trials

        self.path = path or data_dir() / "roadstart.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            rec_columns = {
                r["name"] for r in db.execute("PRAGMA table_info(recommendations)")
            }
            if "task_id" not in rec_columns:
                db.execute(
                    "ALTER TABLE recommendations ADD COLUMN task_id TEXT NOT NULL DEFAULT ''"
                )
            if "trace" not in rec_columns:
                db.execute("ALTER TABLE recommendations ADD COLUMN trace TEXT")
            if "receipt" not in {
                r["name"] for r in db.execute("PRAGMA table_info(usage)")
            }:
                db.execute("ALTER TABLE usage ADD COLUMN receipt TEXT")
            if "guidance" not in {
                r["name"] for r in db.execute("PRAGMA table_info(evaluations)")
            }:
                db.execute(
                    "ALTER TABLE evaluations ADD COLUMN guidance TEXT NOT NULL DEFAULT ''"
                )
            if "original_feedback" not in {
                r["name"] for r in db.execute("PRAGMA table_info(evaluations)")
            }:
                db.execute(
                    "ALTER TABLE evaluations ADD COLUMN original_feedback TEXT NOT NULL DEFAULT ''"
                )
            management.initialize(db)
            experience.initialize(db)
            trials.initialize(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def rows(self, sql, args=()):
        with self.connect() as db:
            return [dict(row) for row in db.execute(sql, args)]

    def settings(self):
        return {row["key"]: row["value"] for row in self.rows("SELECT * FROM settings")}

    def set_settings(self, values):
        with self.connect() as db:
            db.executemany(
                "INSERT OR REPLACE INTO settings VALUES (?,?)", values.items()
            )


def touch_session(db, session_id, project, stamp):
    db.execute(
        """
        INSERT INTO sessions VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET
        project=coalesce(nullif(excluded.project,''),sessions.project), updated=excluded.updated
    """,
        (session_id, project, stamp),
    )
