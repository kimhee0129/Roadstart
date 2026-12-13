import sqlite3

import pytest
from stub_router import StubRouter

from roadstart import advisor, catalog, codex, experience, history
from roadstart.db import Database, encode, now
from roadstart.router import ProviderError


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


def test_user_feedback_scoped_to_task_and_legacy_session(database):
    # Simulate an early task-aware DB with context-only user uniqueness.
    with database.connect() as db:
        db.execute("DROP INDEX evaluations_user_task")
        db.execute("DROP INDEX evaluations_user_preference")
        db.execute("""
            CREATE UNIQUE INDEX evaluations_user_context
            ON evaluations(session_id,tool_id,context,scope) WHERE author='user'
        """)
    legacy = evaluate(database, author="user", task_id=None, feedback="unbound")
    database = Database(database.path)
    router = StubRouter(database)

    def matches(task, word, chat="thread"):
        result = advisor.recommend(database, router, word, chat, "Test", task_id=task)
        return bool(result["ranking"])

    assert matches("first", "unbound")
    first = evaluate(
        database,
        author="user",
        task_id=None,
        feedback="initial",
        original_feedback="첫 지시",
    )
    assert first != legacy
    assert first == evaluate(
        database, author="user", task_id="first", feedback="initial"
    )
    second = evaluate(
        database,
        author="user",
        task_id="second",
        feedback="revised",
        original_feedback="다음 지시",
    )
    assert first != second
    assert matches("first", "initial") and not matches("first", "revised")
    assert matches("second", "revised") and not matches("second", "initial")
    assert matches("second", "unbound") and not matches("second", "unbound", "other")
    assert {n["id"]: n["original_feedback"] for n in history.experiences(database)} == {
        legacy: "",
        first: "첫 지시",
        second: "다음 지시",
    }
    pref = evaluate(
        database, author="user", task_id="first", scope="preference", feedback="always"
    )
    assert pref == evaluate(
        database,
        author="user",
        task_id="second",
        scope="preference",
        feedback="lasting",
    )
    assert matches("third", "lasting", "other")


def record(database, task, tool, **kwargs):
    return experience.record_use(
        database,
        session_id="thread",
        project="Demo",
        task_id=task,
        tool_id="cli:" + tool,
        **kwargs,
    )


def recommend(db, task, *names):
    db.execute(
        """INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated,task_id)
           VALUES ('thread',?,?,?,'openrouter',?,?)
           ON CONFLICT(session_id,query_key) DO UPDATE SET ranking=excluded.ranking""",
        (task, task, encode([{"id": "cli:" + n} for n in names]), now(), task),
    )


def test_actual_use_stats_never_guess_adoption_from_evaluations(database):
    evaluate(database)
    with database.connect() as db:
        recommend(db, "matched", "gold", "silver")
        recommend(db, "other", "bronze")
        recommend(db, "unused", "silver")
        recommend(db, "empty")
        db.executemany(
            "INSERT INTO tool_categories(tool_id,category) VALUES ('cli:gold',?)",
            [("Graphics",), ("Testing",)],
        )
    initial = experience.stats(database)
    assert initial["adoption_rate"] is None and initial["uses"] == 0
    trial = record(database, "matched", "gold", trial=True, notes="Initial trial")
    record(database, "matched", "silver", outcome="success")
    record(database, "other", "silver", outcome="failure")
    record(database, "empty", "gold", outcome="partial")
    record(database, "no-ranking", "gold")
    with database.connect() as db:
        assert experience.used_for_task(db, "thread", "matched") == [
            "cli:gold",
            "cli:silver",
        ]
        assert experience.used_for_task(db, "other-chat", "matched") == []
        recommend(db, "matched", "bronze")
        recommend(db, "no-ranking", "gold")
    revised = record(database, " matched ", "gold", outcome="success")
    assert revised["trial"] and revised["notes"] == "Initial trial"
    assert revised["created"] == trial["created"] and revised["recommended"] is True
    result = experience.stats(database)
    assert result["uses"] == 5 and result["trials"] == 1
    assert result["recommended_tasks"] == 4
    assert result["tracked_tasks"] == 2 and result["adopted_tasks"] == 1
    assert result["adoption_rate"] == 0.5
    assert sum(row["uses"] for row in result["daily"]) == 5
    assert {r["category"]: r["uses"] for r in result["categories"]} == {
        "Graphics": 3,
        "Testing": 3,
        "Uncategorized": 2,
    }
    gold, silver, bronze = result["tools"]
    assert gold["evaluation_count"] == 1 and gold["uses"] == 3
    assert gold["success"] == gold["unknown"] == gold["partial"] == 1
    assert silver["success"] == silver["failure"] == 1
    assert bronze["uses"] == 0 and bronze["last_used"] is None
    with database.connect() as db:
        info = experience.evidence(db)
        assert info["cli:gold"]["last_used"] == gold["last_used"]
        assert info["cli:silver"]["uses"] == 2
        catalog.remove(db, "cli:silver")
    assert experience.stats(database)["uses"] == 5


def test_invalid_usage_rejected_before_creating_history(database):
    for tool, task, result in (
        ("missing", "test", "success"),
        ("gold", " ", "partial"),
        ("gold", "test", "nope"),
        ("roadstart", "test", "success"),
    ):
        with pytest.raises(ValueError):
            record(database, task, tool, outcome=result)
    assert not history.sessions(database)


class Reviewer:
    key = "test"

    def __init__(self, reply=None):
        self.inputs = []
        self.reply = (
            {"summary": "Check files only after indexing."} if reply is None else reply
        )

    def chat(self, prompt, data, operation):
        assert operation == "consolidate" and "suspected bugs" in prompt
        self.inputs.append(data)
        return self.reply


def test_consolidation_keeps_raw_sources_and_excludes_users_and_self(database):
    agent_id = evaluate(database, bug_note="May vary with package version")
    user_id = evaluate(
        database,
        author="user",
        feedback="private",
        original_feedback="내 의견",
        scope="preference",
    )
    record(database, "task-1", "gold", notes="usage note only")
    with database.connect() as db:
        catalog.put(db, codex.item("cli", "roadstart", "roadstart", "self", {}), now())
        db.execute("""
            INSERT INTO evaluations(session_id,tool_id,context,author,scope,feedback,updated)
            VALUES('thread','cli:roadstart','legacy','agent','task','old self review','2026-01-01')
        """)
    before = history.experiences(database)
    reviewer = Reviewer()
    result = experience.consolidate(database, reviewer)
    assert len(reviewer.inputs) == 1
    summary = result["summaries"][0]
    assert summary["source_ids"] == [agent_id]
    payload = encode(reviewer.inputs)
    assert "May vary with package version" in payload
    assert all(
        s not in payload
        for s in ("private", "내 의견", "old self review", "usage note only", "thread")
    )
    assert history.experiences(database) == before
    history.change_experience(database, user_id, feedback="New preference")
    with database.connect() as db:
        assert experience.evidence(db)["cli:gold"]["summary"] == summary["summary"]
    assert experience.consolidate(database, reviewer, "cli:gold") == {
        "summaries": [],
        "skipped": 1,
    }
    assert len(reviewer.inputs) == 1
    history.change_experience(database, agent_id, feedback="Observation changed")
    assert not database.rows("SELECT * FROM experience_summaries")
    experience.consolidate(database, reviewer, "cli:gold")
    evaluate(database, task_id="task-2")
    assert not database.rows("SELECT * FROM experience_summaries")
    experience.consolidate(database, reviewer, "cli:gold")
    history.change_experience(database, agent_id)
    assert not database.rows("SELECT * FROM experience_summaries")


def test_consolidation_rejects_invalid_and_stale_model_results(database):
    agent_id = evaluate(database)
    with pytest.raises(ProviderError):
        experience.consolidate(database, Reviewer({"summary": ""}))
    assert not database.rows("SELECT * FROM experience_summaries")

    class ConcurrentReviewer(Reviewer):
        def chat(self, prompt, data, operation):
            history.change_experience(
                database, agent_id, feedback="Updated while reviewing"
            )
            return super().chat(prompt, data, operation)

    result = experience.consolidate(database, ConcurrentReviewer())
    assert result == {"summaries": [], "skipped": 1}
    assert not database.rows("SELECT * FROM experience_summaries")


def test_review_large_histories_in_ordered_batches(database):
    for i in range(10):
        evaluate(database, task_id=f"task-{i}", feedback=str(i) * 3900)
    reviewer = Reviewer()
    result = experience.consolidate(database, reviewer, "cli:gold")
    assert len(reviewer.inputs) > 1
    assert reviewer.inputs[1]["prior_summary"] == reviewer.reply["summary"]
    assert sum(len(p["observations"]) for p in reviewer.inputs) == 10
    assert result["summaries"][0]["evaluation_count"] == 10
