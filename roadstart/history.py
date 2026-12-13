from .db import now, touch_session
from .messages import tr


def can_evaluate(tool_id):
    kind, _, name = tool_id.casefold().partition(":")
    if kind == "skill":
        name = name.rsplit("/", 1)[-1]
    elif kind == "cli":
        name = name.removesuffix(".exe")
    elif kind == "plugin":
        name = name.partition("@")[0]
    return name != "roadstart"


def require_evaluable(tool_id):
    if not can_evaluate(tool_id):
        raise ValueError(
            tr(
                "Roadstart 자체는 평가 대상으로 지정할 수 없습니다.",
                "Roadstart cannot evaluate itself.",
            )
        )


def validate_feedback(author, guidance, original_feedback):
    if original_feedback and author != "user":
        raise ValueError(
            tr(
                "사용자 의견만 원문을 별도로 보관할 수 있습니다.",
                "Only user feedback can include original wording.",
            )
        )
    if author == "user" and guidance:
        raise ValueError(
            tr(
                "사용자 의견에는 선택 기준을 추가하지 마세요.",
                "Omit agent guidance from user feedback.",
            )
        )


def evaluate(
    database,
    *,
    session_id,
    project,
    tool_id,
    context,
    author,
    scope,
    feedback,
    guidance="",
    original_feedback="",
    task_id="",
    bug_note="",
):
    require_evaluable(tool_id)
    validate_feedback(author, guidance, original_feedback)
    if scope == "preference" and author != "user":
        raise ValueError(
            tr(
                "지속 선호는 사용자가 직접 표현한 의견에만 적용합니다.",
                "Only explicit user feedback can be a lasting preference.",
            )
        )
    if author != "agent" and bug_note:
        raise ValueError(
            tr(
                "버그 메모는 에이전트 평가에만 추가할 수 있습니다.",
                "Only agent evaluations can include bug notes.",
            )
        )
    stamp = now()
    context = " ".join(context.split())
    task_id = " ".join((task_id or "").split())
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM tools WHERE id=?", (tool_id,)).fetchone():
            raise ValueError(
                tr(
                    "카탈로그에 등록된 도구를 선택해 주세요.",
                    "Select a registered tool.",
                )
            )
        if scope == "task" and not task_id:
            # Bind both authors to the current task when possible. User notes
            # predating a recommendation retain their legacy session scope.
            latest = db.execute(
                """SELECT task_id FROM recommendations WHERE session_id=? AND task_id<>''
                   ORDER BY updated DESC,rowid DESC LIMIT 1""",
                (session_id,),
            ).fetchone()
            if latest:
                task_id = latest[0]
            elif author == "agent":
                task_id = "unlinked"
        touch_session(db, session_id, project, stamp)
        row = db.execute(
            """
            INSERT INTO evaluations(session_id,tool_id,context,author,scope,feedback,updated,
                                    guidance,original_feedback,task_id,bug_note)
            VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO UPDATE SET
                feedback=excluded.feedback,updated=excluded.updated,context=excluded.context,
                task_id=excluded.task_id,
                bug_note=CASE WHEN excluded.bug_note='' AND excluded.feedback=evaluations.feedback
                    THEN evaluations.bug_note ELSE excluded.bug_note END,
                original_feedback=CASE WHEN excluded.original_feedback='' AND excluded.feedback=evaluations.feedback
                    THEN evaluations.original_feedback ELSE excluded.original_feedback END,
                guidance=CASE WHEN excluded.guidance='' AND excluded.feedback=evaluations.feedback
                    THEN evaluations.guidance ELSE excluded.guidance END RETURNING id
        """,
            (
                session_id,
                tool_id,
                context,
                author,
                scope,
                feedback.strip(),
                stamp,
                guidance.strip(),
                original_feedback,
                task_id,
                bug_note.strip(),
            ),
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
    rows = database.rows(
        f"""
        SELECT e.*,coalesce(t.name,e.tool_id) AS tool_name,s.project FROM evaluations e
        JOIN sessions s ON s.id=e.session_id LEFT JOIN tools t ON t.id=e.tool_id {where}
        ORDER BY e.updated DESC,e.id DESC
    """,
        (session_id,) if session_id else (),
    )
    for row in rows:
        row["can_evaluate"] = can_evaluate(row["tool_id"])
    return rows


def change_experience(
    database, ident, feedback=None, guidance=None, original_feedback=None, bug_note=None
):
    stamp = now()
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT session_id,tool_id,author,feedback,guidance,bug_note FROM evaluations WHERE id=?",
            (ident,),
        ).fetchone()
        if not row:
            raise KeyError(ident)
        if feedback is None:
            db.execute("DELETE FROM evaluations WHERE id=?", (ident,))
        else:
            require_evaluable(row["tool_id"])
            validate_feedback(row["author"], guidance, original_feedback)
            if row["author"] != "agent" and bug_note:
                raise ValueError(
                    tr(
                        "버그 메모는 에이전트 평가에만 추가할 수 있습니다.",
                        "Only agent evaluations can include bug notes.",
                    )
                )
            if guidance is None:
                guidance = row["guidance"] if row["feedback"] == feedback else ""
            if bug_note is None:
                bug_note = row["bug_note"] if row["feedback"] == feedback else ""
            db.execute(
                """UPDATE evaluations SET feedback=?,guidance=?,updated=?,
                   original_feedback=coalesce(?,original_feedback),bug_note=? WHERE id=?""",
                (feedback, guidance, stamp, original_feedback, bug_note, ident),
            )
        db.execute("UPDATE sessions SET updated=? WHERE id=?", (stamp, row[0]))
