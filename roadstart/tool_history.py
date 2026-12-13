"""Read tool evidence in the catalog detail request's existing snapshot."""

import json

from .history import can_evaluate


def tool_history(db, ident):
    """Keep recorded outcomes, agent observations and user preferences independent."""
    if not can_evaluate(ident):
        return None

    outcomes = dict(
        db.execute(
            "SELECT outcome,count(*) FROM tool_uses WHERE tool_id=? GROUP BY outcome",
            (ident,),
        )
    )
    recent = []
    for row in db.execute(
        """SELECT u.session_id,u.task_id,s.project,u.created,u.notes,u.outcome,u.trial,
                  (SELECT r.query FROM recommendations r
                   WHERE r.session_id=u.session_id AND r.task_id=u.task_id
                   ORDER BY r.updated DESC,r.rowid DESC LIMIT 1) AS query
           FROM tool_uses u JOIN sessions s ON s.id=u.session_id
           WHERE u.tool_id=? ORDER BY u.created DESC,u.rowid DESC LIMIT 5""",
        (ident,),
    ):
        recent.append({**row, "trial": bool(row["trial"])})

    notes = [
        dict(row)
        for row in db.execute(
            """SELECT id,context,author,scope,feedback,guidance,bug_note,original_feedback,updated
               FROM evaluations WHERE tool_id=? ORDER BY updated DESC,id DESC""",
            (ident,),
        )
    ]
    summary = db.execute(
        "SELECT source_ids FROM experience_summaries WHERE tool_id=?", (ident,)
    ).fetchone()
    return {
        "outcomes": outcomes,
        "recent": recent,
        "notes": notes,
        "summary_sources": json.loads(summary[0]) if summary else [],
    }
