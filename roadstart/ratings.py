"""Explicit user ratings for recorded tool uses, independent of model evidence."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .db import now

# Never normalize a caller's identity into a different existing record.
Identifier = Annotated[str, StringConstraints(pattern=r"\S", max_length=300)]


class Rating(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    session_id: Identifier
    task_id: Identifier
    tool_id: Identifier
    stars: Annotated[int, Field(ge=1, le=5)] | None


def session_ratings(db, session_id):
    return {
        (task_id, tool_id): stars
        for task_id, tool_id, stars in db.execute(
            "SELECT task_id,tool_id,stars FROM user_ratings WHERE session_id=?",
            (session_id,),
        )
    }


def register(app, database):
    @app.get("/api/ratings")
    def list_ratings():
        return database.rows(
            """SELECT session_id,task_id,tool_id,stars,updated
               FROM user_ratings ORDER BY updated DESC,rowid DESC"""
        )

    @app.put("/api/ratings")
    def rate(payload: Rating):
        identity = (payload.session_id, payload.task_id, payload.tool_id)
        with database.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute(
                "SELECT 1 FROM tool_uses WHERE session_id=? AND task_id=? AND tool_id=?",
                identity,
            ).fetchone():
                raise KeyError(identity)
            updated = now()
            if payload.stars is None:
                db.execute(
                    """DELETE FROM user_ratings
                       WHERE session_id=? AND task_id=? AND tool_id=?""",
                    identity,
                )
            else:
                db.execute(
                    """INSERT INTO user_ratings(session_id,task_id,tool_id,stars,updated)
                       VALUES (?,?,?,?,?) ON CONFLICT(session_id,task_id,tool_id)
                       DO UPDATE SET stars=excluded.stars,updated=excluded.updated""",
                    (*identity, payload.stars, updated),
                )
        return {**payload.model_dump(), "updated": updated}
