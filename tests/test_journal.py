from stub_router import StubRouter
from test_roadstart import client, seed
from test_tasks import call

from roadstart.db import Database


def test_tasks_join_only_matching_chat_and_task(tmp_path):
    database = Database(tmp_path / "tasks.db")
    cl = client(database)
    seed(database, "one", "two")
    first = ["--session", "alpha", "--task", "same"]
    call(cl, "recommend", "one", *first)
    call(cl, "use", "mcp:two", "--trial", "--notes", "First result", *first)
    call(cl, "use", "mcp:two", "--outcome", "partial", *first)
    call(cl, "recommend", "two", *first)
    call(cl, "recommend", "one", "--session", "beta", "--task", "same")
    call(cl, "use", "mcp:one", "--session", "alpha", "--task", "independent")
    with database.connect() as db:
        for query in ("old", "older"):
            db.execute(
                """INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated)
                      VALUES ('alpha',?,?,'[]','local','2001-01-01')""",
                (query, query),
            )
    tasks = cl.get("/api/tasks").raise_for_status().json()
    assert len(tasks) == 5
    assert tasks[-1]["query"] == "older" and tasks[-2]["query"] == "old"
    assert next(t for t in tasks if t["session_id"] == "beta")["uses"] == []
    task = next(t for t in tasks if t["query"] == "two")
    assert task["picks"][0]["name"] == "two"
    assert len(task["uses"]) == 1 and not task["uses"][0]["recommended"]
    session = call(cl, "session", "alpha")
    use = session["recommendations"][0]["uses"][0]
    assert (
        use["trial"] and use["outcome"] == "partial" and use["notes"] == "First result"
    )
    assert use["recommended"] is False
    assert session["unranked_tasks"][0]["uses"][0]["recommended"] is None


def test_suggestions_reflect_current_evidence_and_keep_original_feedback_local(
    tmp_path,
):
    class Trials(StubRouter):
        def chat(self, *args):
            return {**super().chat(*args), "trial_id": "mcp:probe"}

    database = Database(tmp_path / "insights.db")
    seed(database, "probe", "second")
    cl = client(database, Trials)

    def home():
        return cl.get("/api/overview?insights=true").raise_for_status().json()

    call(
        cl,
        "evaluate",
        "mcp:probe",
        "Keep output short",
        "--original",
        "local text",
        "--author",
        "user",
        "--scope",
        "preference",
        "--context",
        "sample",
        "--session",
        "alpha",
    )
    for task in ("first", "second"):
        call(cl, "recommend", "probe second", "--task", task, "--session", "alpha")
    data = home()
    assert (
        len(data["suggestions"]) == 1 and data["suggestions"][0]["task_id"] == "second"
    )
    assert data["lessons"][0]["lesson"] == "Keep output short"
    assert "local text" not in str(data)
    assert data["recent_tasks"][0]["preferences"]
    assert "suggestions" not in call(cl, "status")
    call(cl, "use", "mcp:probe", "--task", "elsewhere", "--session", "beta")
    assert not home()["suggestions"]
    assert home()["recent_tasks"][0]["mode"] is None
    assert len(cl.get("/api/tasks").json()) == 3
