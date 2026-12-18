"""A trial suggestion, a user's decision and an actual tool use are distinct facts."""

import json
from typing import Literal, get_args

from .db import now
from .messages import tr

Decision = Literal["offered", "approved", "running", "deferred", "declined"]
_NEXT = {
    "candidate": ["offered", "deferred", "declined"],
    "offered": ["approved", "deferred", "declined"],
    "approved": ["running", "deferred", "declined"],
    "running": ["deferred", "declined"],
    "deferred": ["offered", "declined"],
    "declined": [],
}


def initialize(db):
    # A recommendation can be replaced on retry. Retain the first suggestion
    # for each task/tool, even when a later ranking no longer mentions it.
    first = not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='trial_candidates'"
    ).fetchone()
    db.execute("""
        CREATE TABLE IF NOT EXISTS trial_candidates (
            session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            task_id TEXT NOT NULL, tool_id TEXT NOT NULL, query TEXT NOT NULL,
            name TEXT NOT NULL, reason TEXT NOT NULL, created TEXT NOT NULL,
            PRIMARY KEY(session_id,task_id,tool_id)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS trial_events (
            id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, task_id TEXT NOT NULL,
            tool_id TEXT NOT NULL, status TEXT NOT NULL, notes TEXT NOT NULL,
            created TEXT NOT NULL,
            FOREIGN KEY(session_id,task_id,tool_id)
            REFERENCES trial_candidates(session_id,task_id,tool_id) ON DELETE CASCADE
        )
    """)
    db.execute("""
        CREATE INDEX IF NOT EXISTS trial_task ON trial_events(session_id,task_id,tool_id)
    """)
    if first:
        # Import only explicit model flags. Nothing here proves an offer,
        # consent or execution. Older recommendations may lack a task identity.
        for row in db.execute("""
            SELECT session_id,task_id,query,ranking,updated FROM recommendations
            WHERE task_id<>'' AND json_valid(ranking) AND ranking LIKE '%"trial"%'
            ORDER BY updated,rowid
        """):
            session, task, query, ranking, stamp = row
            capture(db, session, task, query, json.loads(ranking), stamp)


def capture(db, session_id, task_id, query, ranking, stamp):
    if not isinstance(ranking, list):
        return
    for pick in ranking:
        if not isinstance(pick, dict) or pick.get("trial") is not True:
            continue
        ident = pick.get("id")
        if not isinstance(ident, str) or not ident.strip():
            continue
        name, reason = pick.get("name"), pick.get("reason")
        db.execute(
            """INSERT INTO trial_candidates
               (session_id,task_id,tool_id,query,name,reason,created)
               VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
            (
                session_id,
                task_id,
                ident,
                query,
                name if isinstance(name, str) and name else ident,
                reason if isinstance(reason, str) else "",
                stamp,
            ),
        )


def declined(db, session_id, task_id, project, goal):
    """Respect a refusal on retries and on the same goal in the same project."""
    rows = db.execute(
        """SELECT c.* FROM trial_candidates c
           JOIN trial_events e USING(session_id,task_id,tool_id)
           JOIN sessions s ON s.id=c.session_id
           WHERE e.status='declined' AND (c.session_id=? OR s.project=?)""",
        (session_id, project),
    )
    return {
        row["tool_id"]
        for row in rows
        if (row["session_id"], row["task_id"]) == (session_id, task_id)
        or " ".join(row["query"].casefold().split()) == goal
    }


def _event(status, created, notes="", outcome=None):
    return {"status": status, "created": created, "notes": notes, "outcome": outcome}


def _items(db, key=None):
    where = " WHERE k.session_id=? AND k.task_id=? AND k.tool_id=?" if key else ""
    rows = db.execute(
        """
        WITH keys AS (
            SELECT session_id,task_id,tool_id FROM trial_candidates
            UNION SELECT session_id,task_id,tool_id FROM tool_uses WHERE trial=1
        )
        SELECT k.*, s.project, coalesce(c.name,t.name,k.tool_id) AS name,
               coalesce(c.reason,'') AS reason, c.created AS suggested_at,
               coalesce(c.query,(SELECT query FROM recommendations r
                 WHERE r.session_id=k.session_id AND r.task_id=k.task_id
                 ORDER BY r.updated DESC,r.rowid DESC LIMIT 1),'') AS query,
               u.trial,u.outcome,u.notes,u.updated
        FROM keys k JOIN sessions s ON s.id=k.session_id
        LEFT JOIN tools t ON t.id=k.tool_id
        LEFT JOIN trial_candidates c USING(session_id,task_id,tool_id)
        LEFT JOIN tool_uses u USING(session_id,task_id,tool_id)
        """
        + where,
        key or (),
    )
    events = {}
    for event in db.execute(
        "SELECT * FROM trial_events k" + where + " ORDER BY id", key or ()
    ):
        identity = (event["session_id"], event["task_id"], event["tool_id"])
        events.setdefault(identity, []).append(
            _event(event["status"], event["created"], event["notes"])
        )
    for row in rows:
        item = dict(row)
        identity = (row["session_id"], row["task_id"], row["tool_id"])
        history = events.get(identity, [])
        suggested = item.pop("suggested_at")
        if suggested is not None:
            history.insert(0, _event("candidate", suggested))
        if row["trial"]:
            # A repeated use updates one result. Never infer who approved it.
            history.append(
                _event("completed", row["updated"], row["notes"], row["outcome"])
            )
        latest = history[-1]
        item.update(
            events=history,
            suggested=suggested is not None,
            trial=bool(row["trial"]),
            normal_use=row["trial"] == 0,
            status=latest["status"],
            updated=max(row["updated"] or "", latest["created"]),
            notes=row["notes"] if row["trial"] is not None else latest["notes"],
            allowed_statuses=[]
            if row["trial"] is not None
            else _NEXT[latest["status"]],
        )
        yield item


def tracker(database):
    with database.connect() as db:
        db.execute("BEGIN")
        return sorted(_items(db), key=lambda item: item["updated"], reverse=True)


def record(database, *, session_id, task_id, tool_id, status, notes=""):
    key = (session_id, " ".join(task_id.split()), tool_id)
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        item = next(_items(db, key), None)
        if not item or not item["suggested"]:
            raise KeyError(key)
        if status not in item["allowed_statuses"]:
            if (
                status in get_args(Decision)
                and item["outcome"] is None
                and (status, notes) == (item["status"], item["notes"])
            ):
                return item
            raise ValueError(
                tr(
                    "현재 실험 상태에서 변경할 수 없습니다.",
                    "Invalid trial transition.",
                )
            )
        db.execute(
            """INSERT INTO trial_events(session_id,task_id,tool_id,status,notes,created)
               VALUES (?,?,?,?,?,?)""",
            (*key, status, notes, now()),
        )
        return next(_items(db, key))
