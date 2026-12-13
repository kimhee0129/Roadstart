import pytest

from roadstart import catalog, codex, experience
from roadstart.db import Database, now


@pytest.fixture()
def database(tmp_path):
    database = Database(tmp_path / "analytics.db")
    with database.connect() as db:
        for name in ("one", "two", "three"):
            catalog.put(db, codex.item("cli", name, name, "Tool", {}), now())
    return database


def record(database, session, task, name, outcome="success"):
    return experience.record_use(
        database,
        session_id=session,
        project="Example",
        task_id=task,
        tool_id="cli:" + name,
        outcome=outcome,
    )


def test_category_drilldown_matches_counts_and_includes_removed_tools(database):
    with database.connect() as db:
        db.executemany(
            "INSERT INTO tool_categories(tool_id,category) VALUES (?,?)",
            [("cli:one", "Design"), ("cli:two", "Design"), ("cli:two", "Review")],
        )
    record(database, "chat", "check", "one")
    record(database, "chat", "check", "two")
    record(database, "chat", "check", "three", "failure")
    record(database, "chat", "build", "two")
    with database.connect() as db:
        catalog.remove(db, "cli:three")
    result = experience.stats(database)
    tools = {row["tool_id"]: row for row in result["tools"]}
    assert tools["cli:one"]["registered"]
    assert not tools["cli:three"]["registered"]
    assert tools["cli:three"]["failure"] == 1
    groups = {row["category"]: row for row in result["categories"]}
    assert set(groups["Design"]["tool_ids"]) == {"cli:one", "cli:two"}
    assert groups["Review"]["tool_ids"] == ["cli:two"]
    assert groups["Uncategorized"]["tool_ids"] == ["cli:three"]
    for group in groups.values():
        assert sum(tools[key]["uses"] for key in group["tool_ids"]) == group["uses"]
