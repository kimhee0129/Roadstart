"""No test launches a tool. Recommendations are deterministic stub results."""

import pytest
from stub_router import StubRouter
from test_roadstart import client, seed
from test_tasks import call

from roadstart.db import Database, encode

KEY = {"session_id": "chat", "task_id": "scan", "tool_id": "mcp:probe"}
ARGS = ("--session", "chat", "--task", "scan")


class Propose(StubRouter):
    def chat(self, instruction, data, operation):
        return {**super().chat(instruction, data, operation), "trial_id": "mcp:probe"}


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "trials.db")
    seed(database, "probe", "other")
    return database


def test_cli_records_only_explicit_steps_and_use_completes_trial(db):
    cl = client(db, Propose)
    call(cl, "recommend", "probe", *ARGS)
    (item,) = call(cl, "trials")
    assert item["suggested"] and not item["trial"] and not item["normal_use"]
    assert item["status"] == "candidate" and item["outcome"] is None
    assert item["query"] == "probe" and item["reason"] == "matches the task"
    assert item["name"] == "probe"
    assert item["allowed_statuses"] == ["offered", "deferred", "declined"]
    for status in ("offered", "approved", "running"):
        args = ("trial", "mcp:probe", *ARGS, "--status", status, "--notes", status)
        item = call(cl, *args)
        assert item["status"] == item["notes"] == status
        assert call(cl, *args) == item
    assert call(cl, "stats")["trials"] == call(cl, "stats")["uses"] == 0
    call(cl, "use", "mcp:probe", *ARGS, "--trial")
    (item,) = call(cl, "trials")
    assert item["trial"] and item["status"] == "completed"
    assert item["outcome"] == "unknown" and not item["allowed_statuses"]
    call(cl, "use", "mcp:probe", *ARGS, "--outcome", "partial", "--notes", "Slow")
    (item,) = call(client(Database(db.path)), "trials")
    assert item["outcome"] == "partial" and item["notes"] == "Slow"
    assert [e["status"] for e in item["events"]] == [
        "candidate",
        "offered",
        "approved",
        "running",
        "completed",
    ]
    assert item["events"][-1]["outcome"] == "partial"
    assert item["events"][2]["notes"] == "approved"
    assert cl.post("/api/trials", json={**KEY, "status": "offered"}).status_code == 400
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE id='chat'")
    assert not call(cl, "trials")
    assert not db.rows("SELECT 1 FROM trial_events")


def test_api_validates_task_proposal_and_consent_transitions(db):
    cl = client(db, Propose)
    call(cl, "recommend", "probe other", *ARGS)

    def change(status, **fields):
        return cl.post("/api/trials", json={**KEY, "status": status, **fields})

    assert change("offered", session_id="other").status_code == 404
    assert change("offered", task_id="other").status_code == 404
    assert change("offered", tool_id="mcp:other").status_code == 404
    assert change("offered", notes="x" * 2001).status_code == 422
    assert change("candidate").status_code == change("completed").status_code == 422
    assert change("running").status_code == change("approved").status_code == 400
    assert change("offered").is_success
    assert change("running").status_code == 400
    assert change("approved").is_success
    assert change("deferred").is_success
    assert change("running").status_code == change("approved").status_code == 400
    assert change("offered").is_success
    assert change("declined").is_success
    assert change("running").status_code == change("offered").status_code == 400
    assert not db.rows("SELECT 1 FROM tool_uses")
    assert len(db.rows("SELECT 1 FROM trial_events")) == 5


def test_unlisted_trials_and_ordinary_use_have_separate_evidence(db):
    cl = client(db, Propose)
    call(cl, "recommend", "probe", *ARGS)
    call(cl, "use", "mcp:probe", *ARGS, "--outcome", "success")
    call(cl, "use", "mcp:other", *ARGS, "--trial", "--outcome", "failure")
    call(cl, "use", "mcp:other", "--session", "other", "--task", "scan", "--trial")
    call(cl, "use", "mcp:probe", "--session", "other", "--task", "scan")
    items = {(i["session_id"], i["tool_id"]): i for i in call(cl, "trials")}
    assert len(items) == 3
    regular = items["chat", "mcp:probe"]
    assert regular["status"] == "candidate" and regular["normal_use"]
    assert regular["outcome"] == "success" and not regular["trial"]
    assert regular["allowed_statuses"] == []
    assert cl.post("/api/trials", json={**KEY, "status": "offered"}).status_code == 400
    experiment = items["chat", "mcp:other"]
    assert not experiment["suggested"] and experiment["trial"]
    assert experiment["query"] == "probe" and experiment["outcome"] == "failure"
    assert [e["status"] for e in experiment["events"]] == ["completed"]
    assert items["other", "mcp:other"]["query"] == ""


def test_latest_decision_hides_old_suggestions_and_retries_keep_evidence(db):
    cl = client(db, Propose)

    def suggestions():
        return cl.get("/api/overview?insights=true").json()["suggestions"]

    call(cl, "recommend", "scan probe", "--session", "older", "--task", "x")
    call(cl, "recommend", "scan probe", *ARGS)
    assert suggestions()
    call(cl, "trial", "mcp:probe", "--status", "deferred", *ARGS)
    assert not suggestions()
    call(cl, "trial", "mcp:probe", "--status", "offered", *ARGS)
    assert suggestions()[0]["session_id"] == "chat"
    call(cl, "trial", "mcp:probe", "--status", "declined", *ARGS)
    assert not suggestions()
    pick = call(cl, "recommend", "SCAN   probe", "--session", "else", "--task", "x")[
        "ranking"
    ][0]
    assert pick["is_new"] and not pick["trial"]
    assert not call(cl, "recommend", "probe again", *ARGS)["ranking"][0]["trial"]
    call(cl, "recommend", "other", *ARGS)
    saved = next(i for i in call(cl, "trials") if i["session_id"] == "chat")
    assert saved["query"] == "scan probe" and saved["status"] == "declined"
    assert not suggestions()
    assert call(cl, "recommend", "new probe", "--session", "fresh", "--task", "x")[
        "ranking"
    ][0]["trial"]
    assert suggestions()[0]["session_id"] == "fresh"


def test_legacy_flags_are_not_treated_as_explicit_decisions(db):
    with db.connect() as conn:
        conn.execute("DROP TABLE trial_events")
        conn.execute("DROP TABLE trial_candidates")
        conn.execute("INSERT INTO sessions VALUES ('old','project','2001-01-01')")
        for task, trial in (("one", True), ("two", "false"), ("", True)):
            conn.execute(
                """INSERT INTO recommendations
                   (session_id,query_key,query,ranking,mode,updated,task_id)
                   VALUES ('old',?,'probe',?,'openrouter','2001-01-01',?)""",
                (task, encode([{"id": "mcp:probe", "trial": trial}]), task),
            )
    cl = client(Database(db.path))
    (item,) = call(cl, "trials")
    assert item["task_id"] == "one" and item["project"] == "project"
    assert item["status"] == "candidate" and not item["trial"]
    assert item["updated"] == "2001-01-01"
    assert not db.rows("SELECT 1 FROM trial_events")


def test_decline_while_waiting_for_ranking_wins_without_blocking_other_projects(db):
    existing = client(db, Propose)
    call(existing, "recommend", "probe", *ARGS, "--project", "One")

    class WhileWaiting(Propose):
        def chat(self, *args):
            call(existing, "trial", "mcp:probe", "--status", "declined", *ARGS)
            return super().chat(*args)

    other_task = ("--session", "new", "--task", "work")
    item = call(
        client(db, WhileWaiting), "recommend", "probe", *other_task, "--project", "One"
    )
    assert not item["ranking"][0]["trial"]
    assert len(call(existing, "trials")) == 1
    item = call(existing, "recommend", "probe", *other_task, "--project", "Two")
    assert item["ranking"][0]["trial"]
