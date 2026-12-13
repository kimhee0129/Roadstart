import pytest

from roadstart import catalog, codex, experience
from roadstart.db import Database, encode, now, touch_session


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


def recommend(
    db, session, task, *, vector=1, ranked=True, legacy=False, candidate="one"
):
    touch_session(db, session, "Example", now())
    trace = {
        "candidates": [
            {
                "id": "cli:" + candidate,
                "name": candidate,
                "vector_rank": vector,
                "fusion_rank": 2,
            },
            {
                "id": "cli:two",
                "name": "two",
                "vector_rank": 2,
                "fusion_rank": 1,
                "final_rank": 1 if ranked else None,
            },
        ]
    }
    db.execute(
        """INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated,task_id,trace)
           VALUES (?,?,?,?,'openrouter',?,?,?)""",
        (
            session,
            task,
            "Check the project",
            encode([{"id": "cli:two"}] if ranked else []),
            now(),
            "" if legacy else task,
            None if legacy else encode(trace),
        ),
    )


def test_rank_comparison_uses_only_first_picks_and_task_scoped_outcomes(database):
    with database.connect() as db:
        recommend(db, "a", "task", candidate="three")
        recommend(db, "b", "task")
        recommend(db, "b", "search-top-outside-pool", vector=4)
        recommend(db, "b", "no-final", ranked=False)
        recommend(db, "b", "old", legacy=True)
    record(database, "b", "task", "three", "partial")
    record(database, "b", "task", "two")
    record(database, "a", "other", "one")
    result = experience.stats(database)
    assert result["adoption_rate"] == 1
    comparisons = result["comparisons"]
    assert comparisons["fusion"] == {"compared": 3, "changed": 0, "examples": []}
    assert comparisons["keyword"] == {"compared": 0, "changed": 0, "examples": []}
    vector = comparisons["vector"]
    assert vector["compared"] == vector["changed"] == 2
    examples = {item["session_id"]: item for item in vector["examples"]}
    assert examples["a"]["uses"] == []
    assert examples["b"]["search"] == "one" and examples["b"]["final"] == "two"
    assert examples["b"]["uses"] == [
        {"tool_id": "cli:three", "name": "three", "outcome": "partial"},
        {"tool_id": "cli:two", "name": "two", "outcome": "success"},
    ]


def test_comparison_counts_all_saved_tasks_but_limits_examples(database):
    with database.connect() as db:
        for i in range(60):
            recommend(db, "a", str(i), candidate=f"candidate-{i // 10}")
    vector = experience.stats(database)["comparisons"]["vector"]
    assert vector["compared"] == vector["changed"] == 60
    assert [item["task_id"] for item in vector["examples"]] == ["59", "49", "39"]


def test_preference_context_is_not_inferred_impact(database):
    item = {"id": "cli:one", "preferences": [{"feedback": "Use a local renderer"}]}
    with database.connect() as db:
        for task_id, ranking in (
            (
                "first",
                [
                    item,
                    {**item, "id": "cli:two", "preference_effect": "No change needed"},
                ],
            ),
            ("second", [item]),
            (
                "third",
                [{"id": "cli:one", "preference_effect": "Unsupported explanation"}],
            ),
        ):
            recommend(db, "chat", task_id)
            db.execute(
                "UPDATE recommendations SET ranking=? WHERE task_id=?",
                (encode(ranking), task_id),
            )
    assert experience.stats(database)["preference_context"] == {
        "supplied": 2,
        "explained": 1,
        "saved": 0,
    }
