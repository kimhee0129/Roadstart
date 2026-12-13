"""Local dashboard projections. Keep model input and the CLI status output separate."""

import json

from .history import can_evaluate


def tasks(db, limit=-1):
    """Include use-only tasks. Legacy requests without task IDs remain distinct."""
    rows = db.execute(
        """
        WITH recorded AS (
            SELECT session_id,task_id,max(u.updated) AS last_use,
                json_group_array(json_object('tool_id',u.tool_id,'name',coalesce(t.name,u.tool_id),
                    'outcome',u.outcome,'trial',u.trial,'recommended',u.recommended)) AS uses
            FROM (SELECT * FROM tool_uses ORDER BY created,rowid) u
            LEFT JOIN tools t ON t.id=u.tool_id GROUP BY session_id,task_id
        ), requests AS (
            SELECT session_id,task_id,r.query,r.ranking,r.mode,uses,
                json_extract(r.trace,'$.discover') AS discover,
                max(r.updated,coalesce(last_use,'')) AS updated
            FROM recommendations r LEFT JOIN recorded USING(session_id,task_id)
            UNION ALL
            SELECT session_id,task_id,'','[]',NULL,uses,NULL,last_use FROM recorded
            WHERE NOT EXISTS (SELECT 1 FROM recommendations r
                WHERE r.session_id=recorded.session_id AND r.task_id=recorded.task_id)
        )
        SELECT requests.*,s.project FROM requests JOIN sessions s ON s.id=session_id
        ORDER BY requests.updated DESC,session_id,task_id,query LIMIT ?
        """,
        (limit,),
    )
    result = []
    for row in rows:
        task = dict(row)
        ranking = json.loads(task.pop("ranking"))
        task["picks"] = [
            {"id": item["id"], "name": item.get("name") or item["id"]}
            for item in ranking
        ]
        preferences = [
            item for item in ranking if task["task_id"] and item.get("preferences")
        ]
        task["preferences"] = bool(preferences)
        task["explained"] = any(
            (item.get("preference_effect") or "").strip() for item in preferences
        )
        task["suggested"] = any(item.get("trial") for item in ranking)
        task["discover"] = bool(task["discover"])
        task["uses"] = json.loads(task["uses"] or "[]")
        result.append(task)
    return result


def highlights(db):
    """A past suggestion stops being a new option once tried, evaluated or removed."""
    suggestions = []
    seen = set()
    for row in db.execute("""
        SELECT r.session_id,r.task_id,r.query,s.project,t.id,t.name,
               json_extract(j.value,'$.reason') AS reason
        FROM recommendations r JOIN sessions s ON s.id=r.session_id
        JOIN json_each(r.ranking) j JOIN tools t ON t.id=json_extract(j.value,'$.id')
        WHERE r.task_id<>'' AND json_extract(j.value,'$.trial')=1
          AND NOT EXISTS (SELECT 1 FROM tool_uses u WHERE u.tool_id=t.id)
          AND NOT EXISTS (SELECT 1 FROM evaluations e WHERE e.tool_id=t.id AND e.author='agent')
        ORDER BY r.updated DESC,r.rowid DESC
    """):
        if row["id"] not in seen and can_evaluate(row["id"]):
            seen.add(row["id"])
            suggestions.append(dict(row))
            if len(suggestions) == 3:
                break

    lessons = []
    for row in db.execute("""
        SELECT t.id,t.name,e.context,e.scope,e.updated,
            CASE WHEN e.author='user' THEN e.feedback ELSE e.guidance END AS lesson
        FROM evaluations e JOIN tools t ON t.id=e.tool_id
        WHERE (e.author='agent' AND e.guidance<>'') OR
              (e.author='user' AND e.scope='preference')
        ORDER BY e.updated DESC,e.id DESC
    """):
        if not can_evaluate(row["id"]) or any(
            item["id"] == row["id"] for item in lessons
        ):
            continue
        lessons.append(dict(row))
        if len(lessons) == 3:
            break
    used = dict(
        db.execute("""
        SELECT kind, count(*) FROM tools t
        WHERE EXISTS (SELECT 1 FROM tool_uses u WHERE u.tool_id=t.id)
        GROUP BY kind
    """)
    )
    return {
        "used_counts": used,
        "recent_tasks": tasks(db, 5),
        "suggestions": suggestions,
        "lessons": lessons,
    }
