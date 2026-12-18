"""Local setup progress derived from the selected folder and real Codex tasks."""

import json
from pathlib import Path

from .db import encode
from .skill_scope import catalog_roots


def track_request(db, session_id, task_id, cwd):
    # Names collide across checkouts. Do not infer a folder from a project name.
    key = "task:" + task_id
    if cwd and Path(cwd).is_absolute():
        db.execute(
            "INSERT OR REPLACE INTO task_workspaces VALUES (?,?,?)",
            (session_id, key, str(Path(cwd).resolve())),
        )
    else:
        db.execute(
            "DELETE FROM task_workspaces WHERE session_id=? AND query_key=?",
            (session_id, key),
        )


def record_sync(db, cwd, stamp, counts, warnings):
    # Keep the warning tally, never archive arbitrary messages from the client.
    db.execute(
        "INSERT OR REPLACE INTO project_sync VALUES (?,?,?,?)",
        (cwd, stamp, encode(counts), len(warnings)),
    )


def progress(db):
    """Never count dashboard previews or join by task_id across conversations."""
    roots = {p for p in catalog_roots(db).values() if p}
    projects = []
    for row in db.execute("SELECT * FROM project_sync ORDER BY updated DESC"):
        roots.add(Path(row["cwd"]))
        project = {**row, "counts": json.loads(row["counts"])}
        projects.append(project)
        # Prefer a linked task to a newer recommendation still awaiting a use.
        task = db.execute(
            """
            SELECT r.session_id, r.task_id, r.updated,
                   EXISTS(SELECT 1 FROM tool_uses u
                          WHERE u.session_id=r.session_id AND u.task_id=r.task_id) AS linked
            FROM task_workspaces w JOIN recommendations r USING(session_id,query_key)
            WHERE w.cwd=? AND r.session_id NOT LIKE 'web-%'
              AND r.mode='openrouter' AND json_array_length(r.ranking)>0
            ORDER BY linked DESC, r.updated DESC LIMIT 1
            """,
            (row["cwd"],),
        ).fetchone()
        project["task"] = dict(task) if task else None
    return sorted(map(str, roots)), {"projects": projects}
