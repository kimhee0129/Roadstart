"""Public CLI and API agree on a task identity across retries and repeated queries."""

from test_roadstart import client, seed

from roadstart.cli import endpoint, parser
from roadstart.db import Database


def call(cl, *args):
    method, path, body = endpoint(parser().parse_args(args))
    return cl.request(method, "/api/" + path, json=body).raise_for_status().json()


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
