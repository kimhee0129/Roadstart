"""Trace what was supplied, cited and actually applied across real task boundaries."""

import sqlite3

import pytest
from stub_router import StubRouter
from test_roadstart import client, seed
from test_tasks import call

from roadstart.db import Database


class Cite(StubRouter):
    def chat(self, instruction, data, operation):
        assert "cited_ids" in instruction
        assert "secret observation" not in str(data)
        assert "previous-session" not in str(data)
        return {
            "ranking": [
                {
                    "id": "mcp:probe",
                    "reason": "Check the local adapter.",
                    # Includes duplicate, malformed and other-tool evidence.
                    "cited_ids": [True, "2", 1, 1, 3, 123456, [1]],
                    "confidence": 77,
                },
                {"id": "mcp:backup", "reason": "Can export", "cited_ids": "3"},
            ]
        }


@pytest.fixture()
def api(tmp_path):
    db = Database(tmp_path / "reuse.db")
    seed(db, "probe", "backup")
    with client(db, Cite) as cl:
        yield cl


def note(api, task, tool="probe", session="previous-session", **extra):
    return (
        api.post(
            "/api/evaluations",
            json={
                "session_id": session,
                "task_id": task,
                "tool_id": f"mcp:{tool}",
                "context": "Export",
                "feedback": "secret observation",
                "guidance": "Check the local adapter.",
                **extra,
            },
        )
        .raise_for_status()
        .json()["id"]
    )


ARGS = ["--session", "now", "--task", "export"]
USE = ["use", "mcp:probe", *ARGS]


def attempt(api, **extra):
    return api.post(
        "/api/use",
        json={
            "session_id": "now",
            "task_id": "export",
            "tool_id": "mcp:probe",
            **extra,
        },
    )


def test_cli_cites_only_supplied_prior_evidence_and_records_explicit_use(api):
    assert note(api, "first") == 1
    assert note(api, "second") == 2
    assert note(api, "third", tool="backup") == 3
    # Same-task notes can inform a retry but cannot prove historical reuse.
    current = note(api, "export", session="now")
    answer = call(api, "recommend", "probe", *ARGS)
    refs = {c["id"]: set(c["experience_ids"]) for c in answer["trace"]["candidates"]}
    assert refs == {"mcp:probe": {1, 2}, "mcp:backup": {3}}
    assert [r["cited_ids"] for r in answer["ranking"]] == [[1], []]
    assert {s["id"] for s in answer["sources"]} == {1, 2, 3}
    assert "secret observation" not in str(answer)
    assert call(api, "stats")["reuse"] == {
        "supplied": 1,
        "cited": 1,
        "applied": 0,
        "successful": 0,
    }
    for invalid in (3, current, 123456):
        assert attempt(api, applied_ids=[invalid]).status_code == 400
    for invalid in (True, "1", -1, 2**64):
        assert attempt(api, applied_ids=[invalid]).status_code == 422
    assert call(api, "stats")["uses"] == 0
    first = call(api, *USE, "--applied", "1", "--applied", "2", "--applied", "2")
    assert first["applied_ids"] == [1, 2]
    assert call(api, "stats")["reuse"]["successful"] == 0
    updated = call(api, *USE, "--outcome", "success")
    assert updated["applied_ids"] == [1, 2]
    assert updated["review"] == "none"
    stats = call(api, "stats")
    assert stats["reuse"] == {"supplied": 1, "cited": 1, "applied": 1, "successful": 1}
    assert stats["latest_reuse"]["source"]["session_id"] == "previous-session"
    rec = call(api, "session", "now")["recommendations"][0]
    assert rec["sources"] == answer["sources"]
    assert rec["uses"][0]["applied_ids"] == [1, 2]


def test_retries_do_not_retroactively_supply_or_erase_first_use_evidence(api):
    original = note(api, "first")
    call(api, "recommend", "probe", *ARGS)
    call(api, *USE, "--applied", str(original))
    new = note(api, "late")
    call(api, "recommend", "probe again", *ARGS)
    assert attempt(api, applied_ids=[new]).status_code == 400
    assert call(api, *USE)["experience_ids"] == [original]
    call(api, "forget", str(new))
    call(api, "forget", str(original))
    replacement = note(api, "replacement")
    assert replacement > new
    assert attempt(api, applied_ids=[original]).status_code == 400
    assert call(api, "stats")["latest_reuse"] is None
    rec = call(api, "session", "now")["recommendations"][0]
    assert rec["sources"] == []
    assert rec["uses"][0]["applied_ids"] == [original]


def test_preference_is_available_without_exposing_original_or_task_feedback(api):
    pref = note(
        api,
        "before",
        author="user",
        scope="preference",
        guidance="",
        feedback="Run headless",
        original_feedback="private-language",
    )
    note(api, "private", author="user", guidance="", feedback="private-task")
    answer = call(api, "recommend", "probe", *ARGS)
    assert "private" not in str(answer)
    assert answer["sources"][0]["guidance"] == "Run headless"
    assert attempt(api, applied_ids=[pref], outcome="partial").is_success
    assert attempt(api, linked_id=pref).status_code == 400


def test_failure_review_and_resolution_are_independent(api):
    prior = note(api, "first")
    assert attempt(api, outcome="failure", resolved_by="mcp:backup").status_code == 400
    call(
        api,
        "use",
        "mcp:backup",
        "--session",
        "elsewhere",
        "--task",
        "export",
        "--outcome",
        "success",
    )
    assert attempt(api, outcome="partial", resolved_by="mcp:backup").status_code == 400
    backup = ["use", "mcp:backup", *ARGS]
    call(api, *backup, "--outcome", "success")
    pending = call(api, *USE, "--outcome", "partial", "--resolved-by", "mcp:backup")
    assert pending["review"] == "pending" and pending["review_hint"]
    assert pending["resolved_by"] == "mcp:backup"
    assert call(api, "stats")["pending_reviews"][0]["task_id"] == "export"
    assert attempt(api, linked_id=prior, no_lesson=True).status_code == 400
    linked = call(api, *USE, "--link", str(prior))
    assert linked["review"] == "linked" and linked["applied_ids"] == []
    assert "review_hint" not in linked
    stats = call(api, "stats")
    assert stats["reviews"] == {
        "total": 1,
        "pending": 0,
        "linked": 1,
        "evaluated": 0,
        "skipped": 0,
    }
    assert not stats["pending_reviews"]
    assert not stats["reuse"]["applied"]
    task = call(api, "session", "now")["unranked_tasks"][0]
    assert task["sources"][0]["id"] == prior
    call(api, "forget", str(prior))
    assert call(api, *USE)["review"] == "pending"
    assert call(api, *USE, "--no-lesson")["review"] == "skipped"
    call(api, *backup, "--outcome", "failure")
    assert call(api, *USE)["resolved_by"] is None
    note(api, "export", session="now", guidance="")
    assert call(api, *USE)["review"] == "skipped"
    evaluated = note(api, "export", session="now")
    assert call(api, *USE)["evaluation_id"] == evaluated
    assert call(api, "stats")["reviews"]["evaluated"] == 1
    assert call(api, *USE, "--outcome", "success")["review"] == "none"
    assert attempt(api, no_lesson=True).status_code == 400


def test_edit_without_replacement_guidance_reopens_review(api):
    prior = note(api, "first")
    result = call(api, *USE, "--outcome", "failure", "--link", str(prior))
    assert result["review"] == "linked"
    call(api, "edit", str(prior), "Observation only")
    assert call(api, "stats")["reviews"]["pending"] == 1
    assert call(api, *USE)["linked_id"] is None


def test_late_recommendation_cannot_reclassify_a_use(api):
    prior = note(api, "first")
    call(api, *USE, "--outcome", "success")
    call(api, "recommend", "probe", *ARGS)
    assert attempt(api, applied_ids=[prior]).status_code == 400
    updated = call(api, *USE)
    assert updated["recommended"] is None
    assert updated["experience_ids"] == updated["cited_ids"] == []
    assert not call(api, "stats")["reuse"]["applied"]


def test_upgrade_preserves_v2_identity_and_does_not_guess_old_evidence(tmp_path):
    path = tmp_path / "v2.db"
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE sessions(id TEXT PRIMARY KEY, project TEXT NOT NULL, updated TEXT NOT NULL);
        INSERT INTO sessions VALUES ('s','project','2026-01-01');
        CREATE TABLE evaluations(
          id INTEGER PRIMARY KEY, session_id TEXT, tool_id TEXT, context TEXT,
          author TEXT, scope TEXT, feedback TEXT, updated TEXT, guidance TEXT,
          original_feedback TEXT, task_id TEXT, bug_note TEXT
        );
        INSERT INTO evaluations VALUES (18,'s','mcp:probe','export','agent','task',
          'initial','2026-01-01','old remedy','','first','transient');
        CREATE TABLE tool_uses(
            session_id TEXT, task_id TEXT, tool_id TEXT, outcome TEXT, trial INTEGER,
            notes TEXT, recommended INTEGER, created TEXT, updated TEXT,
            PRIMARY KEY(session_id,task_id,tool_id)
        );
        INSERT INTO tool_uses VALUES ('s','last','mcp:probe','partial',0,'old remedy',1,
            '2026-01-02','2026-01-02');
    """)
    con.close()
    Database(path)
    db = Database(path)
    seed(db, "probe")
    with client(db) as api:
        old = call(api, "evaluations")[0]
        assert old["id"] == 18 and old["task_id"] == "first"
        assert old["guidance"] == "old remedy" and old["bug_note"] == "transient"
        stats = call(api, "stats")
        assert stats["uses"] == stats["reviews"]["pending"] == 1
        assert stats["recent"][0]["applied_ids"] == []
        assert not any(stats["reuse"].values())
        assert not db.rows("PRAGMA foreign_key_check")
