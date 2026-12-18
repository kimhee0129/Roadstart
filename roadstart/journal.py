"""Local dashboard projections. Keep model input and the CLI status output separate."""

import json

from . import workflows
from .history import can_evaluate


def manual_workflows(db, session_id=None):
    query = "SELECT session_id,task_id,key,stage FROM task_workflow_overrides"
    rows = (
        db.execute(query + " WHERE session_id=?", (session_id,))
        if session_id is not None
        else db.execute(query)
    )
    return {
        (session, task): {"key": key, "stage": stage, "origin": "manual"}
        for session, task, key, stage in rows
        if task and workflows.valid(key, stage)
    }


def tasks(db, limit=-1):
    """Include use-only tasks. Legacy requests without task IDs remain distinct."""
    overrides = manual_workflows(db)
    rows = db.execute(
        """
        WITH recorded AS (
            SELECT session_id,task_id,min(u.created) AS first_use,max(u.updated) AS last_use,
                json_group_array(json_object('tool_id',u.tool_id,'name',coalesce(t.name,u.tool_id),
                    'outcome',u.outcome,'trial',u.trial,'recommended',u.recommended,
                    'supplied',json_array_length(u.experience_ids)>0,
                    'cited',json_array_length(u.cited_ids)>0,
                    'applied',json_array_length(u.applied_ids)>0)) AS uses
            FROM (SELECT * FROM tool_uses ORDER BY created,rowid) u
            LEFT JOIN tools t ON t.id=u.tool_id GROUP BY session_id,task_id
        ), requests AS (
            SELECT session_id,task_id,r.query,r.ranking,r.mode,uses,first_use,
                json_object('workflow',json_extract(r.trace,'$.workflow')) AS label,
                json_extract(r.trace,'$.discover') AS discover,
                EXISTS(SELECT 1 FROM json_each(r.trace,'$.candidates')
                       WHERE json_array_length(value,'$.experience_ids')>0) AS supplied,
                max(r.updated,coalesce(last_use,'')) AS updated
            FROM recommendations r LEFT JOIN recorded USING(session_id,task_id)
            UNION ALL
            SELECT session_id,task_id,'','[]',NULL,uses,first_use,NULL,NULL,0,last_use FROM recorded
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
        label = task.pop("label")
        task["workflow"] = overrides.get((task["session_id"], task["task_id"])) or (
            workflows.classify(task["query"], json.loads(label) if label else None)
        )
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
        task["supplied"] = bool(task["supplied"]) or any(
            u["supplied"] for u in task["uses"]
        )
        task["cited"] = any(i.get("cited_ids") for i in ranking) or any(
            u["cited"] for u in task["uses"]
        )
        task["applied"] = any(u["applied"] for u in task["uses"])
        task["successful"] = any(
            u["applied"] and u["outcome"] == "success" for u in task["uses"]
        )
        result.append(task)
    return result


def highlights(db):
    """A past suggestion stops being a new option once tried, evaluated or removed."""
    suggestions = []
    seen = set()
    for row in db.execute("""
        SELECT c.session_id,c.task_id,c.query,s.project,t.id,t.name,c.reason,
               e.status AS trial_status,
               EXISTS (SELECT 1 FROM recommendations r JOIN json_each(r.ranking) j
                       WHERE r.session_id=c.session_id AND r.task_id=c.task_id
                       AND json_extract(j.value,'$.id')=t.id
                       AND json_extract(j.value,'$.trial')=1) AS current_pick
        FROM trial_candidates c JOIN sessions s ON s.id=c.session_id
        JOIN tools t ON t.id=c.tool_id
        LEFT JOIN trial_events e ON e.id=(
            SELECT max(id) FROM trial_events
            WHERE session_id=c.session_id AND task_id=c.task_id AND tool_id=c.tool_id)
        WHERE NOT EXISTS (SELECT 1 FROM tool_uses u WHERE u.tool_id=t.id)
          AND NOT EXISTS (SELECT 1 FROM evaluations e WHERE e.tool_id=t.id AND e.author='agent')
        ORDER BY coalesce(e.created,c.created) DESC,c.rowid DESC
    """):
        if row["id"] not in seen and can_evaluate(row["id"]):
            seen.add(row["id"])
            suggestion = dict(row)
            if not suggestion.pop("current_pick") or suggestion.pop("trial_status") in {
                "declined",
                "deferred",
            }:
                continue
            suggestions.append(suggestion)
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
    latest = db.execute("""
        SELECT u.session_id,u.task_id,u.updated,u.outcome,coalesce(t.name,u.tool_id) AS name,
               e.id,e.session_id AS original_session,e.task_id AS original_task,
               CASE WHEN e.author='user' THEN e.feedback
                    ELSE coalesce(nullif(e.guidance,''),e.bug_note) END AS guidance
        FROM tool_uses u JOIN json_each(u.applied_ids) j
        JOIN evaluations e ON e.id=j.value AND u.tool_id=e.tool_id
        LEFT JOIN tools t ON t.id=u.tool_id
        WHERE (e.author='agent' AND (e.guidance<>'' OR e.bug_note<>''))
           OR (e.author='user' AND e.scope='preference')
        ORDER BY u.updated DESC,u.rowid DESC,e.id LIMIT 1
    """).fetchone()
    return {
        "applied_lesson": dict(latest) if latest else None,
        "used_counts": used,
        "recent_tasks": tasks(db, 5),
        "suggestions": suggestions,
        "lessons": lessons,
    }
