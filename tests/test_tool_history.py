from fastapi.testclient import TestClient

from roadstart import catalog, codex, experience, history
from roadstart.api import create_app
from roadstart.db import Database, now
from roadstart.tool_history import tool_history


def test_detail_history_is_opt_in_and_scoped_to_one_tool(tmp_path):
    database = Database(tmp_path / "tool.db")
    with database.connect() as db:
        for name in ["one", "two"]:
            catalog.put(
                db, codex.item("skill", f"user/{name}", name, "Search", {}), now()
            )
    for name in ["one", "two"]:
        experience.record_use(
            database,
            session_id="thread",
            task_id="search",
            tool_id=f"skill:user/{name}",
            project="QA",
            notes=f"Used {name}",
        )
    with TestClient(create_app(database), base_url="http://127.0.0.1") as client:
        path = "/api/catalog/skill:user%2Fone"
        assert "history" not in client.get(path).raise_for_status().json()
        detail = client.get(path + "?include_history=true").raise_for_status().json()
        assert detail["history"]["outcomes"] == {"unknown": 1}
        assert [r["notes"] for r in detail["history"]["recent"]] == ["Used one"]


def test_recent_uses_keep_task_and_session_together(tmp_path):
    database = Database(tmp_path / "tool.db")
    with database.connect() as db:
        catalog.put(db, codex.item("cli", "rg", "rg", "Search", {}), now())
        assert tool_history(db, "cli:rg")["outcomes"] == {}
        assert tool_history(db, "skill:user/roadstart") is None
    for i in range(7):
        experience.record_use(
            database,
            session_id=f"thread-{i}",
            task_id="search",
            tool_id="cli:rg",
            project="QA",
            outcome="success" if i < 6 else "partial",
            trial=i == 6,
            notes=f"Result {i}",
        )
    with database.connect() as db:
        db.execute(
            """INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated,task_id)
               VALUES ('thread-6','task:search','Find CI files','[]','openrouter',?,'search')""",
            (now(),),
        )
        evidence = tool_history(db, "cli:rg")
        assert evidence["outcomes"] == {"success": 6, "partial": 1}
        latest, *others = evidence["recent"]
        assert latest["query"] == "Find CI files"
        assert latest["notes"] == "Result 6"
        assert latest["trial"] is True
        assert len(others) == 4 and all(row["query"] is None for row in others)


def test_preferences_and_summary_sources_are_separate(tmp_path):
    database = Database(tmp_path / "tool.db")
    with database.connect() as db:
        catalog.put(db, codex.item("cli", "rg", "rg", "Search", {}), now())
    task = {
        "tool_id": "cli:rg",
        "task_id": "search",
        "session_id": "thread",
        "project": "QA",
        "context": "Find CI files",
    }
    agent = history.evaluate(
        database,
        **task,
        author="agent",
        scope="task",
        feedback="Missed hidden files",
        guidance="Include hidden files",
        bug_note="Check the defaults first",
    )
    history.evaluate(
        database,
        **task,
        author="user",
        scope="preference",
        feedback="Use rg",
        original_feedback="rg 써줘",
    )
    with database.connect() as db:
        db.execute(
            "INSERT INTO experience_summaries VALUES(?,?,?,?)",
            ("cli:rg", "Check hidden paths", f"[{agent['id']}]", now()),
        )
        evidence = tool_history(db, "cli:rg")
        assert evidence["recent"] == []
        preference, observation = evidence["notes"]
        assert preference["scope"] == "preference"
        assert preference["original_feedback"] == "rg 써줘"
        assert evidence["summary_sources"] == [observation["id"]]
        assert observation["bug_note"] == "Check the defaults first"
        assert observation["guidance"] == "Include hidden files"
