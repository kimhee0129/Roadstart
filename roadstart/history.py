from .db import now, touch_session


def evaluate(
    database, *, session_id, project, tool_id, context, author, scope, feedback
):
    if scope == "preference" and author != "user":
        raise ValueError("지속 선호는 사용자가 직접 표현한 의견에만 적용합니다.")
    stamp = now()
    context = " ".join(context.split())
    with database.connect() as db:
        if not db.execute("SELECT 1 FROM tools WHERE id=?", (tool_id,)).fetchone():
            raise ValueError("카탈로그에 등록된 도구를 선택해 주세요.")
        touch_session(db, session_id, project, stamp)
        row = db.execute(
            """
            INSERT INTO evaluations(session_id,tool_id,context,author,scope,feedback,updated)
            VALUES (?,?,?,?,?,?,?) ON CONFLICT(session_id,tool_id,context,author,scope)
            DO UPDATE SET feedback=excluded.feedback,updated=excluded.updated RETURNING id
        """,
            (session_id, tool_id, context, author, scope, feedback.strip(), stamp),
        ).fetchone()
    return {"id": row[0]}


def sessions(database):
    return database.rows("""
        SELECT s.*, (SELECT count(*) FROM recommendations r WHERE r.session_id=s.id) AS queries,
        (SELECT count(*) FROM evaluations e WHERE e.session_id=s.id) AS evaluations,
        (SELECT query FROM recommendations r WHERE r.session_id=s.id ORDER BY updated DESC LIMIT 1) AS latest_query
        FROM sessions s ORDER BY s.updated DESC
    """)


def experiences(database, session_id=None):
    where = "WHERE e.session_id=?" if session_id else ""
    return database.rows(
        f"""
        SELECT e.*,coalesce(t.name,e.tool_id) AS tool_name,s.project FROM evaluations e
        JOIN sessions s ON s.id=e.session_id LEFT JOIN tools t ON t.id=e.tool_id {where}
        ORDER BY e.updated DESC,e.id DESC
    """,
        (session_id,) if session_id else (),
    )


def change_experience(database, ident, feedback=None):
    stamp = now()
    with database.connect() as db:
        row = db.execute(
            "SELECT session_id FROM evaluations WHERE id=?", (ident,)
        ).fetchone()
        if not row:
            raise KeyError(ident)
        if feedback is None:
            db.execute("DELETE FROM evaluations WHERE id=?", (ident,))
        else:
            db.execute(
                "UPDATE evaluations SET feedback=?,updated=? WHERE id=?",
                (feedback, stamp, ident),
            )
        db.execute("UPDATE sessions SET updated=? WHERE id=?", (stamp, row[0]))
