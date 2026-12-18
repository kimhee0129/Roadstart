import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import (
    __version__,
    advisor,
    billing,
    catalog,
    config,
    experience,
    history,
    journal,
    management,
    onboarding,
    ratings,
    trials,
    workflows,
)
from .codex import CodexError
from .db import Database
from .messages import language, tr
from .router import ProviderError, Router
from .skill_scope import catalog_roots
from .tool_history import tool_history

Short = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]
Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SessionInput(Input):
    session_id: Short
    project: str = ""


class Query(SessionInput):
    query: Text
    cwd: str = ""
    task_id: Short | None = None


class WorkflowEdit(Input):
    session_id: Short
    task_id: Short
    key: Short | Literal[""]
    stage: Short | Literal[""]


EvidenceID = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class Use(SessionInput):
    task_id: Short
    tool_id: Short
    outcome: Literal["success", "partial", "failure", "unknown"] = "unknown"
    trial: bool = False
    applied_ids: list[EvidenceID] | None = None
    resolved_by: Short | None = None
    linked_id: EvidenceID | None = None
    no_lesson: bool = False
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = (
        ""
    )


class Trial(Input):
    session_id: Short
    task_id: Short
    tool_id: Short
    status: trials.Decision
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = (
        ""
    )


class Feedback(SessionInput):
    tool_id: Short
    context: Text
    task_id: Short | None = None
    bug_note: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=1000)
    ] = ""
    feedback: Text
    original_feedback: Annotated[str, StringConstraints(max_length=4000)] = ""
    guidance: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=1000)
    ] = ""
    author: Literal["agent", "user"] = "agent"
    scope: Literal["task", "preference"] = "task"


class Edit(Input):
    feedback: Text
    bug_note: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None
    ) = None
    original_feedback: Annotated[str, StringConstraints(max_length=4000)] | None = None
    guidance: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None
    ) = None


class Register(Input):
    name: Short


class Sync(Input):
    cwd: str | None = None


class Categorize(Input):
    force: bool = False
    tool_id: Short | None = None
    limit: PositiveInt | None = None


Kind = Literal["cli", "skill", "plugin", "mcp"]


class Discovery(Input):
    query: Text
    kind: Kind | None = None


class Target(Input):
    tool_id: Short | None = None


class UpgradePlan(Target):
    kind: Kind | None = None


class UpgradeReport(Input):
    tool_id: Short
    status: Literal["checked", "verified", "failed", "skipped"]
    from_version: Short | None = None
    to_version: Short | None = None
    latest_version: Short | None = None
    source: Text | None = None
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = (
        ""
    )


def annotations(db):
    usage = experience.evidence(db)
    data = management.metadata(db)
    for ident, info in data.items():
        observed = usage.get(ident, {})
        info.update(
            version=info["installed_version"],
            uses=observed.get("uses", 0),
            evaluation_count=observed.get("evaluation_count", 0),
            last_used=observed.get("last_used"),
            summary=observed.get("summary", ""),
        )
        info["is_new"] = history.can_evaluate(ident) and not (
            info["uses"] or info["evaluation_count"]
        )
    return data


class Settings(Input):
    chat_model: Short | None = None
    embed_model: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None
    ) = None
    api_key: str | None = None


def create_app(database=None, router_factory=Router):
    database = database or Database()
    app = FastAPI(title="Roadstart", version=__version__, docs_url=None, redoc_url=None)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1", "[::1]"],
    )

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        preferred = request.headers.get("accept-language", "").lower().split(",")[0]
        token = language.set("en" if preferred.startswith("en") else "ko")
        try:
            return await handle_local(request, call_next)
        finally:
            language.reset(token)

    async def handle_local(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if request.headers.get("x-roadstart") != "1" or (
                origin and origin != str(request.base_url).rstrip("/")
            ):
                return JSONResponse(
                    {
                        "detail": tr(
                            "로컬 Roadstart 화면 또는 CLI에서 요청해 주세요.",
                            "Use the local Roadstart dashboard or CLI.",
                        )
                    },
                    403,
                )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, 400)

    @app.exception_handler(CodexError)
    async def codex_error(request, exc):
        return JSONResponse({"detail": str(exc)}, 502)

    @app.exception_handler(ProviderError)
    async def provider_error(request, exc):
        return JSONResponse(
            {
                "detail": tr("Roadstart 요청 실패", "Roadstart request failed")
                + f" · {exc}"
            },
            exc.status,
        )

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse(
            {"detail": tr("항목을 찾을 수 없습니다.", "Item not found.")}, 404
        )

    @app.get("/api/health")
    def health():
        return {"app": "roadstart", "version": __version__, "pid": os.getpid()}

    @app.get("/api/overview")
    def overview(insights: bool = False):
        with database.connect() as db:
            db.execute("BEGIN")
            roots, setup = onboarding.progress(db)
            counts = {
                r[0]: r[1]
                for r in db.execute("SELECT kind,count(*) FROM tools GROUP BY kind")
            }
            calls = billing.usage_totals(db)
            extra = journal.highlights(db) if insights else {}
            # Daily counts reflect the latest edit of each existing record.
            # Uses have an immutable creation timestamp even if their outcome changes.
            today = datetime.now(UTC).date()
            days = [(today - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
            totals = {}
            activity = {}
            for name, table, column in (
                ("sessions", "sessions", "updated"),
                ("recommendations", "recommendations", "updated"),
                ("uses", "tool_uses", "created"),
                ("evaluations", "evaluations", "updated"),
            ):
                totals[name] = db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                counts_by_day = dict(
                    db.execute(
                        f"SELECT date({column}), count(*) FROM {table} WHERE {column} >= ? GROUP BY 1",
                        (days[0],),
                    )
                )
                activity[name] = [counts_by_day.get(day, 0) for day in days]
        return {
            "counts": counts,
            "workspaces": roots,
            "setup": setup,
            "usage": calls,
            "key_set": bool(config.api_key()),
            **extra,
            **totals,
            "activity": {"days": days, **activity},
            "last_sync": database.settings().get("last_sync"),
            "recent_sessions": history.sessions(database)[:5],
            "version": __version__,
        }

    @app.get("/api/catalog")
    def tools_list():
        with database.connect() as db:
            db.execute("BEGIN")
            roots = catalog_roots(db)
            details = annotations(db)
            rows = db.execute(
                "SELECT id,kind,name,description,source,updated FROM tools ORDER BY name COLLATE NOCASE,id"
            )
            return [
                {
                    **row,
                    **details[row["id"]],
                    "can_evaluate": history.can_evaluate(row["id"]),
                    "workspace": str(roots[row["id"]])
                    if roots.get(row["id"])
                    else None,
                }
                for row in rows
            ]

    @app.post("/api/catalog/sync")
    def sync(payload: Sync):
        return catalog.refresh(database, payload.cwd)

    @app.post("/api/catalog/cli")
    def add(payload: Register):
        return catalog.register(database, payload.name, router_factory(database))

    @app.post("/api/categorize")
    def categorize(payload: Categorize):
        return management.categorize(
            database, router_factory(database), **payload.model_dump()
        )

    @app.post("/api/discover")
    def discover(payload: Discovery):
        return management.discover(**payload.model_dump())

    @app.post("/api/upgrade")
    def upgrade_plan(payload: UpgradePlan):
        return management.upgrade_plan(database, **payload.model_dump())

    @app.post("/api/report-upgrade")
    def report_upgrade(payload: UpgradeReport):
        return management.record_upgrade(database, **payload.model_dump())

    @app.get("/api/upgrades")
    def upgrade_history(tool_id: Short | None = None):
        return management.upgrades(database, tool_id)

    @app.get("/api/catalog/{ident:path}")
    def detail(ident: str, include_history: bool = False):
        with database.connect() as db:
            db.execute("BEGIN")
            row = db.execute(
                "SELECT id,kind,name,description,source,native,updated FROM tools WHERE id=?",
                (ident,),
            ).fetchone()
            if not row:
                raise KeyError(ident)
            item = {**row, **annotations(db)[ident]}
            if include_history:
                item["history"] = tool_history(db, ident)
        item["native"] = json.loads(item["native"])
        return item

    @app.delete("/api/catalog/{ident:path}")
    def delete_tool(ident: str):
        if not ident.startswith("cli:"):
            raise ValueError(
                tr(
                    "Codex 도구는 카탈로그 갱신으로 관리합니다.",
                    "Refresh the catalog to manage Codex tools.",
                )
            )
        with database.connect() as db:
            if not catalog.remove(db, ident):
                raise KeyError(ident)
        return {"deleted": True}

    @app.post("/api/recommend")
    def recommend(payload: Query):
        return advisor.recommend(
            database, router_factory(database), **payload.model_dump()
        )

    @app.get("/api/sessions")
    def sessions():
        return history.sessions(database)

    @app.get("/api/tasks")
    def task_list():
        with database.connect() as db:
            return journal.tasks(db)

    @app.patch("/api/tasks/workflow")
    def edit_workflow(payload: WorkflowEdit):
        if (payload.key or payload.stage) and not workflows.valid(
            payload.key, payload.stage
        ):
            raise ValueError(
                tr(
                    "작업 유형과 해당 유형의 단계를 함께 선택해 주세요.",
                    "Choose a task type and a stage that belongs to that type.",
                )
            )
        identity = (payload.session_id, payload.task_id)
        with database.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute(
                """SELECT 1 FROM recommendations WHERE session_id=? AND task_id=?
                   UNION ALL
                   SELECT 1 FROM tool_uses WHERE session_id=? AND task_id=? LIMIT 1""",
                identity + identity,
            ).fetchone():
                raise KeyError(payload.task_id)
            if payload.key:
                db.execute(
                    """INSERT INTO task_workflow_overrides(session_id,task_id,key,stage)
                       VALUES (?,?,?,?) ON CONFLICT(session_id,task_id)
                       DO UPDATE SET key=excluded.key,stage=excluded.stage""",
                    (*identity, payload.key, payload.stage),
                )
            else:
                db.execute(
                    "DELETE FROM task_workflow_overrides WHERE session_id=? AND task_id=?",
                    identity,
                )
        return {"updated": True}

    @app.post("/api/use")
    def record_usage(payload: Use):
        return experience.record_use(database, **payload.model_dump())

    @app.get("/api/trials")
    def list_trials():
        return trials.tracker(database)

    @app.post("/api/trials")
    def record_trial(payload: Trial):
        return trials.record(database, **payload.model_dump())

    @app.get("/api/stats")
    def usage_stats():
        return experience.stats(database)

    ratings.register(app, database)

    @app.post("/api/consolidate")
    def consolidate(payload: Target):
        return experience.consolidate(
            database, router_factory(database), payload.tool_id
        )

    @app.get("/api/sessions/{sid:path}")
    def session(sid: str):
        return advisor.session_detail(database, sid)

    @app.get("/api/evaluations")
    def list_evaluations():
        return history.experiences(database)

    @app.post("/api/evaluations")
    def feedback(payload: Feedback):
        return history.evaluate(database, **payload.model_dump(exclude_none=True))

    @app.patch("/api/evaluations/{ident}")
    def edit(ident: int, payload: Edit):
        history.change_experience(database, ident, **payload.model_dump())
        return {"updated": True}

    @app.delete("/api/evaluations/{ident}")
    def delete(ident: int):
        history.change_experience(database, ident)
        return {"deleted": True}

    @app.get("/api/settings")
    def settings():
        data = database.settings()
        return {
            "chat_model": config.CHAT_MODEL,
            "embed_model": config.embedding_model(data),
            "key_set": bool(config.api_key()),
            "key_env": bool(os.getenv("OPENROUTER_API_KEY")),
        }

    @app.get("/api/billing/key")
    def key_billing():
        return router_factory(database).key_spend()

    @app.patch("/api/settings")
    def save_settings(payload: Settings):
        values = payload.model_dump(exclude_none=True)
        if "embed_model" in values and not values["embed_model"]:
            raise ValueError(
                tr(
                    "추천에 사용할 임베딩 모델을 입력해 주세요.",
                    "Enter an embedding model for recommendations.",
                )
            )
        if values.get("chat_model", config.CHAT_MODEL) != config.CHAT_MODEL:
            raise ValueError(
                tr(
                    "추천과 CLI 요약에는 Gemini Hydrogen만 사용할 수 있습니다.",
                    "Recommendations and CLI summaries require Gemini Hydrogen.",
                )
            )
        if "api_key" in values:
            key = values.pop("api_key")
            if os.getenv("OPENROUTER_API_KEY"):
                raise HTTPException(
                    409,
                    tr(
                        "실행 환경의 OPENROUTER_API_KEY가 우선합니다.",
                        "The OPENROUTER_API_KEY environment variable takes precedence.",
                    ),
                )
            config.save_key(key.strip())
        database.set_settings(values)
        return settings()

    app.mount(
        "/",
        StaticFiles(directory=Path(__file__).parent / "web", html=True),
        name="dashboard",
    )
    return app
