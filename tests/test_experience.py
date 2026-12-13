import sqlite3

import pytest

from roadstart import catalog, codex, experience, history
from roadstart.db import Database, now


@pytest.fixture()
def database(tmp_path):
    database = Database(tmp_path / "tasks.db")
    with database.connect() as db:
        for name in ("gold", "silver", "bronze"):
            catalog.put(db, codex.item("cli", name, name, "Tool", {}), now())
    return database


def evaluate(database, **changes):
    return history.evaluate(
        database,
        **{
            "session_id": "thread",
            "project": "Test",
            "tool_id": "cli:gold",
            "context": "Check files",
            "author": "agent",
            "scope": "task",
            "feedback": "Read the project index",
            "task_id": "task-1",
            **changes,
        },
    )["id"]


def test_legacy_tasks_keep_entries_but_cannot_overstate_confidence(tmp_path):
    path = tmp_path / "old.db"
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE sessions(id TEXT PRIMARY KEY, project TEXT NOT NULL, updated TEXT NOT NULL);
        CREATE TABLE evaluations(
          id INTEGER PRIMARY KEY, session_id TEXT, tool_id TEXT, context TEXT,
          author TEXT, scope TEXT, feedback TEXT, updated TEXT,
          UNIQUE(session_id,tool_id,context,author,scope)
        );
        INSERT INTO sessions VALUES ('s','Workspace','2026-01-01');
        INSERT INTO evaluations VALUES
          (21,'s','cli:a','A','agent','task','Observation 1','2026-01-01'),
          (22,'s','cli:a','B','agent','task','Observation 2','2026-01-02'),
          (23,'s','cli:a','C','agent','task','Observation 3','2026-01-03'),
          (24,'s','cli:a','A','user','preference','Keep this','2026-01-04'),
          (25,'s','cli:roadstart','A','agent','task','Old','2026-01-04');
    """)
    db.close()
    Database(path)
    migrated = Database(path)
    assert [
        r["id"] for r in migrated.rows("SELECT id FROM evaluations ORDER BY id")
    ] == [21, 22, 23, 24, 25]
    with migrated.connect() as db:
        assert experience.evidence(db)["cli:a"]["evaluation_count"] == 1
        assert "cli:roadstart" not in experience.evidence(db)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_one_agent_evaluation_per_task_regardless_of_context(database):
    initial = evaluate(database, context="Setup")
    updated = evaluate(
        database,
        context="Check files",
        task_id=" task-1 ",
        bug_note="Possibly version-specific",
    )
    assert updated == initial
    evaluate(database, task_id="task-2")
    evaluate(database, task_id="task-3")
    evaluate(database, author="user", scope="preference", feedback="I prefer this")
    evaluate(database, author="user", scope="preference", feedback="Updated preference")
    with database.connect() as db:
        assert experience.evidence(db)["cli:gold"]["evaluation_count"] == 3
    notes = history.experiences(database)
    assert len(notes) == 4
    assert (
        next(n for n in notes if n["id"] == initial)["bug_note"]
        == "Possibly version-specific"
    )
    assert [n["feedback"] for n in notes if n["author"] == "user"] == [
        "Updated preference"
    ]
    with pytest.raises(ValueError):
        evaluate(database, author="user", bug_note="No user inferences")
    history.change_experience(database, initial, feedback="Fixed")
    assert database.rows("SELECT bug_note FROM evaluations WHERE id=?", (initial,)) == [
        {"bug_note": ""}
    ]


def test_legacy_callers_reuse_current_recommendation_or_one_unlinked_task(database):
    original = evaluate(database, task_id=None)
    assert original == evaluate(database, task_id="", context="Changed")
    with database.connect() as db:
        db.execute(
            """INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated,task_id)
               VALUES ('thread','recent','Recent','[]','openrouter',?,'linked')""",
            (now(),),
        )
    linked = evaluate(database, task_id="")
    assert linked != original
    assert linked == evaluate(database, task_id="linked", context="Changed again")
