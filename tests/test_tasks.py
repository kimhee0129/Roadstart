"""Public CLI and API agree on a task identity across retries and repeated queries."""

from stub_router import StubRouter
from test_roadstart import client, seed

from roadstart.cli import endpoint, parser
from roadstart.db import Database


def call(cl, *args):
    method, path, body = endpoint(parser().parse_args(args))
    return cl.request(method, "/api/" + path, json=body).raise_for_status().json()


def test_workspace_counts_each_record_once_and_fills_missing_days(tmp_path):
    db = Database(tmp_path / "activity.db")
    seed(db, "demo")
    cl = client(db)
    for outcome in ("partial", "success"):
        call(
            cl,
            "use",
            "mcp:demo",
            "--session",
            "today",
            "--task",
            "test",
            "--outcome",
            outcome,
        )
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO sessions VALUES ('old', 'demo', '2001-01-01T00:00:00Z')"
        )
    summary = call(cl, "status")
    assert summary["uses"] == 1
    assert summary["sessions"] == 2
    assert len(summary["activity"]["days"]) == 14
    assert summary["activity"]["sessions"] == [0] * 13 + [1]
    assert summary["activity"]["uses"] == [0] * 13 + [1]
    assert summary["activity"]["evaluations"] == [0] * 14


def test_codex_owns_upgrades(tmp_path):
    db = Database(tmp_path / "versions.db")
    cl = client(db)
    seed(db, "probe", "test")
    plan = call(cl, "upgrade", "--all")
    assert plan["requires_approval"] and plan["delegate"] == "codex"
    assert len(plan["tools"]) == 2
    assert len(call(cl, "upgrade", "mcp:probe")["tools"]) == 1
    assert not call(cl, "upgrade", "--kind", "cli")["tools"]
    assert not call(cl, "upgrades")
    call(
        cl,
        "report-upgrade",
        "mcp:probe",
        "--status",
        "checked",
        "--from-version",
        "1",
        "--latest-version",
        "2",
    )
    assert call(cl, "show", "mcp:probe")["version"] == "1"
    call(
        cl,
        "report-upgrade",
        "mcp:probe",
        "--status",
        "verified",
        "--to-version",
        "2",
        "--notes",
        "Passed --version",
    )
    assert call(cl, "catalog")[0]["version"] == "2"
    assert len(call(cl, "upgrades", "mcp:probe")) == 2
    assert call(cl, "upgrades", "mcp:test") == []


def test_consolidate_updates_recommendation_evidence(tmp_path):
    class Review(StubRouter):
        def chat(self, instruction, data, operation):
            if operation == "consolidate":
                return {"summary": "Use for inspection."}
            return super().chat(instruction, data, operation)

    db = Database(tmp_path / "notes.db")
    cl = client(db, Review)
    seed(db, "probe")
    args = ["--session", "chat", "--task", "scan"]
    call(
        cl,
        "evaluate",
        "mcp:probe",
        "Helpful for this task",
        "--context",
        "files",
        *args,
    )
    assert not call(cl, "recommend", "inspection.", *args)["ranking"]
    assert call(cl, "consolidate", "mcp:probe")["summaries"][0]["source_ids"] == [1]
    assert call(cl, "consolidate")["skipped"] == 1
    assert call(cl, "catalog")[0]["summary"] == "Use for inspection."
    assert call(cl, "recommend", "inspection.", *args)["ranking"]
    call(cl, "forget", "1")
    assert not call(cl, "recommend", "inspection.", *args)["ranking"]


def test_usage_is_independent_of_ranking_and_feedback(tmp_path):
    db = Database(tmp_path / "use.db")
    cl = client(db)
    seed(db, "probe", "alternative")
    args = ["--session", "chat", "--task", "first"]
    call(cl, "recommend", "probe", *args)
    assert call(cl, "stats")["adoption_rate"] is None
    call(cl, "use", "mcp:alternative", "--trial", *args)
    call(cl, "use", "mcp:alternative", "--outcome", "partial", *args)
    result = call(cl, "stats")
    assert result["uses"] == result["trials"] == 1
    assert result["adoption_rate"] == 0 and not call(cl, "evaluations")
    rec = call(cl, "session", "chat")["recommendations"][0]
    assert rec["used_tools"] == ["mcp:alternative"]
    assert not call(cl, "show", "mcp:alternative")["is_new"]
    assert call(cl, "show", "mcp:probe")["is_new"]
    call(cl, "use", "mcp:probe", *args)
    assert call(cl, "stats")["adoption_rate"] == 1


def test_categorize_and_discover(tmp_path):
    class Classifier(StubRouter):
        def chat(self, instruction, data, operation):
            assert operation == "categorize"
            return {
                "tools": [
                    {"id": t["id"], "categories": ["Code review", "QA"]}
                    for t in data["tools"]
                ]
            }

    db = Database(tmp_path / "manage.db")
    cl = client(db, Classifier)
    seed(db, "probe", "test")
    assert call(cl, "categorize", "--limit", "1")["remaining"] == 1
    assert call(cl, "categorize")["categorized"] == 1
    assert call(cl, "categorize")["categorized"] == 0
    assert call(cl, "catalog")[0]["categories"] == ["Code review", "QA"]
    assert call(cl, "show", "mcp:probe")["is_new"]
    assert len(call(cl, "discover", "render")["sources"]) == 4
    assert (
        call(cl, "discover", "render", "--kind", "skill")["sources"][0]["name"]
        == "skills.sh"
    )


def test_task_identity_and_bug_note(tmp_path):
    db = Database(tmp_path / "tasks.db")
    cl = client(db)
    seed(db, "probe")
    common = ["--session", "chat"]
    first = call(cl, "recommend", "Probe", *common)["task_id"]
    assert first == call(cl, "recommend", "probe", *common)["task_id"]
    for task in (first, "second", "third"):
        args = [*common, "--task", task]
        call(cl, "recommend", "probe", *args)
        call(cl, "recommend", "probe again", *args)
        for context in ("inspect", "inspect again"):
            note = call(
                cl,
                "evaluate",
                "mcp:probe",
                "failed",
                "--context",
                context,
                "--bug-note",
                "Possibly version 3",
                *args,
            )
    session = call(cl, "session", "chat")
    assert len(session["recommendations"]) == len(session["evaluations"]) == 3
    assert {r["task_id"] for r in session["recommendations"]} == {
        first,
        "second",
        "third",
    }
    assert all(e["bug_note"] == "Possibly version 3" for e in session["evaluations"])
    call(cl, "edit", str(note["id"]), "failed", "--bug-note", "fixed in v4")
    assert any(e["bug_note"] == "fixed in v4" for e in call(cl, "evaluations"))
