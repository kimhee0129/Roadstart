"""Task-bound tool experience. The caller owns the database migration transaction."""

from .history import can_evaluate


def initialize(db):
    # The old table's inline UNIQUE constraint included the prose context. Rebuild
    # it once to allow two tasks with identical wording and preserve every old ID.
    if "task_id" not in {
        r["name"] for r in db.execute("PRAGMA table_info(evaluations)")
    }:
        db.execute("""
            CREATE TABLE evaluations_v2 (
                id INTEGER PRIMARY KEY,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                tool_id TEXT NOT NULL, context TEXT NOT NULL, author TEXT NOT NULL,
                scope TEXT NOT NULL, feedback TEXT NOT NULL, updated TEXT NOT NULL,
                guidance TEXT NOT NULL DEFAULT '', original_feedback TEXT NOT NULL DEFAULT '',
                task_id TEXT NOT NULL DEFAULT '', bug_note TEXT NOT NULL DEFAULT ''
            )
        """)
        db.execute("""
            INSERT INTO evaluations_v2
                (id,session_id,tool_id,context,author,scope,feedback,updated,guidance,original_feedback)
            SELECT id,session_id,tool_id,context,author,scope,feedback,updated,guidance,original_feedback
            FROM evaluations
        """)
        db.execute("DROP TABLE evaluations")
        db.execute("ALTER TABLE evaluations_v2 RENAME TO evaluations")
        db.execute("CREATE INDEX evaluations_tool ON evaluations(tool_id,updated)")
        db.execute("""
            CREATE UNIQUE INDEX evaluations_agent_task
            ON evaluations(session_id,tool_id,task_id)
            WHERE author='agent' AND task_id<>''
        """)
        db.execute("""
            CREATE UNIQUE INDEX evaluations_user_context
            ON evaluations(session_id,tool_id,context,scope) WHERE author='user'
        """)


def evidence(db):
    """Count historical entries without task IDs at most once per tool/chat."""
    return {
        row["tool_id"]: {
            "evaluation_count": row["evaluated"],
            "uses": 0,
            "last_used": None,
            "summary": "",
        }
        for row in db.execute("""
            SELECT tool_id,count(*) AS evaluated FROM (
                SELECT DISTINCT tool_id,session_id,task_id FROM evaluations
                WHERE author='agent'
            ) GROUP BY tool_id
        """)
        if can_evaluate(row["tool_id"])
    }
