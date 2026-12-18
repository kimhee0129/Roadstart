from test_roadstart import client, seed

from roadstart.db import Database, encode
from roadstart.workflows import classify

URL = "/api/tasks/workflow"


def test_workflow_edits_are_per_task_and_leave_evidence_untouched(tmp_path):
    db = Database(tmp_path / "workflows.db")
    seed(db, "probe")
    cl = client(db)
    requested = {"session_id": "chat/one", "task_id": "same"}
    used = {"session_id": "chat/two", "task_id": "same"}
    query = "Fix a bug in the movement code"
    assert classify(query)["key"] == "coding"
    assert classify(query)["stage"] == "debug"
    cl.post("/api/recommend", json={**requested, "query": query}).raise_for_status()
    cl.post(
        "/api/use", json={**used, "tool_id": "mcp:probe", "outcome": "success"}
    ).raise_for_status()
    original = db.rows("SELECT * FROM recommendations")

    def assign(target, key, stage):
        cl.patch(URL, json={**target, "key": key, "stage": stage}).raise_for_status()

    assign(requested, "coding", "read")
    assign(requested, "planning", "design")
    assign(used, "media", "edit")
    saved = "SELECT * FROM task_workflow_overrides ORDER BY session_id"
    assert Database(db.path).rows(saved) == [
        {**requested, "key": "planning", "stage": "design"},
        {**used, "key": "media", "stage": "edit"},
    ]
    assign(requested, "", "")
    assert db.rows(saved) == [{**used, "key": "media", "stage": "edit"}]
    assert db.rows("SELECT * FROM recommendations") == original
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE id=?", (used["session_id"],))
    assert not db.rows(saved)


def test_workflow_edit_rejects_invalid_pairs_and_missing_or_legacy_tasks(tmp_path):
    db = Database(tmp_path / "invalid.db")
    cl = client(db)
    identity = {"session_id": "chat", "task_id": "present"}
    cl.post(
        "/api/recommend", json={**identity, "query": "Write a plan"}
    ).raise_for_status()
    base = {**identity, "key": "planning", "stage": "research"}
    cl.patch(URL, json=base).raise_for_status()
    for changes, status in [
        ({"key": "coding"}, 400),
        ({"key": "no-such-type"}, 400),
        ({"key": ""}, 400),
        ({"stage": ""}, 400),
        ({"stage": "no-such-stage"}, 400),
        ({"task_id": ""}, 422),
        ({"task_id": "   "}, 422),
        ({"session_id": "other"}, 404),
        ({"task_id": "missing"}, 404),
        ({"task_id": "missing", "key": "", "stage": ""}, 404),
    ]:
        assert cl.patch(URL, json={**base, **changes}).status_code == status
    assert db.rows("SELECT * FROM task_workflow_overrides") == [base]


def test_workflow_projections_share_manual_model_and_unknown_labels(tmp_path):
    db = Database(tmp_path / "projections.db")
    seed(db, "one", "two")
    cl = client(db)
    request = {"session_id": "one", "task_id": "shared"}
    standalone = {"session_id": "two", "task_id": "shared"}
    model = {"key": "planning", "stage": "document", "origin": "model"}
    cl.post(
        "/api/recommend", json={**request, "query": "Fix a bug in the movement code"}
    ).raise_for_status()
    with db.connect() as conn:
        conn.execute(
            "UPDATE recommendations SET trace=?", (encode({"workflow": model}),)
        )

    def check(target, workflow, first_use=None):
        sid = target["session_id"]
        tid = target["task_id"]
        tasks = cl.get("/api/tasks").raise_for_status().json()
        session = cl.get(f"/api/sessions/{sid}").raise_for_status().json()
        records = session["recommendations"] + session["unranked_tasks"]
        home = cl.get("/api/overview?insights=true").raise_for_status().json()
        for rows in (tasks, records, home["recent_tasks"]):
            task = next(
                r
                for r in rows
                if r["task_id"] == tid and r.get("session_id", sid) == sid
            )
            assert task["workflow"] == workflow
            assert task["first_use"] == first_use

    check(request, model)
    starts = {}
    for target in (request, standalone):
        for tool in ("mcp:one", "mcp:two"):
            use = cl.post(
                "/api/use", json={**target, "tool_id": tool}
            ).raise_for_status()
            starts.setdefault(target["session_id"], use.json()["created"])
    check(
        standalone,
        {"key": "other", "stage": "other", "origin": "unknown"},
        starts["two"],
    )
    manual = {"key": "coding", "stage": "verify"}
    for target in (request, standalone):
        cl.patch(URL, json={**target, **manual}).raise_for_status()
        check(target, {**manual, "origin": "manual"}, starts[target["session_id"]])
    cl.patch(URL, json={**request, "key": "", "stage": ""}).raise_for_status()
    check(request, model, starts["one"])
    check(standalone, {**manual, "origin": "manual"}, starts["two"])
