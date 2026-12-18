"""Regression tests for the public API, ranking, catalog sync and installer ownership."""

import json
import sqlite3
from array import array
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest
from fastapi.testclient import TestClient
from stub_router import StubRouter

from roadstart import catalog, cli, codex, config, install, migrate_english
from roadstart.api import create_app
from roadstart.db import Database, now
from roadstart.router import Router


@pytest.fixture
def database(tmp_path):
    db = Database(tmp_path / "roadstart.sqlite3")
    db.set_settings({"embed_model": "test-embedding"})
    return db


def client(database, factory=None):
    return TestClient(
        create_app(database, factory or StubRouter),
        base_url="http://127.0.0.1",
        headers={"X-Roadstart": "1"},
    )


def seed(database, *names):
    with database.connect() as db:
        for name in names:
            tool = codex.item(
                "mcp",
                name,
                name,
                name,
                {
                    "functions": [
                        {
                            "name": "inspect_" + name,
                            "description": "Inspect " + name,
                            "inputSchema": {"type": "object"},
                        }
                    ]
                },
            )
            catalog.put(db, tool, now())


def query(cl, text, sid="thread"):
    return (
        cl.post(
            "/api/recommend", json={"query": text, "session_id": sid, "project": "Test"}
        )
        .raise_for_status()
        .json()
    )


def test_rank_korean_particle_and_no_forced_fill(database):
    seed(database, "playwright", "unrelated")
    cl = client(database)
    from roadstart.advisor import tokens

    assert tokens("Playwright로 확인") == ["playwright", "확인"]
    assert [r["id"] for r in query(cl, "Check with Playwright")["ranking"]] == [
        "mcp:playwright"
    ]
    assert [r["id"] for r in query(cl, "Playwright로 확인")["ranking"]] == [
        "mcp:playwright"
    ]
    assert query(cl, "한글만 쓰는 요청")["ranking"] == []
    assert query(cl, "🪻")["ranking"] == []
    assert query(cl, "nonexistent")["ranking"] == []


def test_catalog_sync_alias_and_original_flag():
    def endpoint(*args):
        return cli.endpoint(cli.parser().parse_args(args))

    assert endpoint("catalog") == ("GET", "catalog", None)
    assert (
        endpoint("catalog", "sync", "--cwd", "project")
        == endpoint("sync", "--cwd", "project")
        == ("POST", "catalog/sync", {"cwd": "project"})
    )
    _, _, note = endpoint(
        "evaluate",
        "cli:git",
        "Use Git",
        "--context",
        "Version control",
        "--author",
        "user",
        "--session",
        "x",
        "--original",
        "Git 써줘",
    )
    assert note["original_feedback"] == "Git 써줘"


def test_multilingual_writes_preserve_user_source_locally(database):
    seed(database, "probe")
    requests = []

    class RecordingRouter(StubRouter):
        def chat(self, instruction, data, operation):
            assert "Prefer English" in instruction
            requests.append(data)
            return super().chat(instruction, data, operation)

    cl = client(database, RecordingRouter)
    data = {
        "session_id": "a",
        "context": "Inspection",
        "tool_id": "mcp:probe",
        "feedback": "Use probe",
    }
    assert (
        cl.post(
            "/api/evaluations", json={**data, "original_feedback": "원문"}
        ).status_code
        == 400
    )
    assert not requests and not database.rows("SELECT * FROM sessions")
    agent = {
        **data,
        "context": "Inspect 서울역",
        "feedback": "역 이름이 유지됨",
        "guidance": "Keep 서울역 intact",
    }
    aid = cl.post("/api/evaluations", json=agent).raise_for_status().json()["id"]
    updated = {"feedback": "서울역 확인", "guidance": "지명을 그대로 유지"}
    cl.patch(f"/api/evaluations/{aid}", json=updated).raise_for_status()
    assert (
        cl.post(
            "/api/evaluations", json={**data, "author": "user", "feedback": "이걸 써줘"}
        ).status_code
        == 200
    )
    assert (
        cl.post(
            "/api/evaluations",
            json={
                **data,
                "author": "user",
                "feedback": "이걸 써줘",
                "guidance": "기준",
            },
        ).status_code
        == 400
    )
    user = {
        **data,
        "author": "user",
        "scope": "preference",
        "original_feedback": "이 도구로 해줘",
    }
    ident = cl.post("/api/evaluations", json=user).raise_for_status().json()["id"]
    path = f"/api/evaluations/{ident}"
    cl.patch(path, json={"feedback": "Use probe for 서울역"}).raise_for_status()
    notes = {n["id"]: n for n in cl.get("/api/evaluations").json()}
    assert notes[ident]["original_feedback"] == user["original_feedback"]
    assert notes[aid]["context"] == agent["context"]
    assert all(notes[aid][key] == v for key, v in updated.items())
    answer = query(cl, "Check 서울역 with probe", "another")
    assert requests[-1]["task"] == "Check 서울역 with probe"
    assert answer["ranking"][0]["preferences"][0]["feedback"] == "Use probe for 서울역"
    assert user["original_feedback"] not in json.dumps(
        [requests, answer], ensure_ascii=False
    )


def test_localized_reasons_and_catalog_summaries(database, monkeypatch):
    seed(database, "probe")

    class LocalizedRouter(StubRouter):
        def chat(self, instruction, data, operation):
            if operation == "cli":
                return {
                    "description": "Search 서울역",
                    "capabilities": ["노선 검색", "  ", None],
                }
            return {"ranking": [{"id": "mcp:probe", "reason": "서울역 정보 조회"}]}

    cl = client(database, LocalizedRouter)
    answer = query(cl, "Use probe for 서울역")
    assert answer["ranking"][0]["reason"] == "서울역 정보 조회"
    saved = cl.get("/api/sessions/thread").json()["recommendations"][0]
    assert (
        saved["query"] == "Use probe for 서울역"
        and saved["ranking"] == answer["ranking"]
    )
    monkeypatch.setattr(catalog.shutil, "which", lambda n: "demo.exe")
    monkeypatch.setattr(catalog, "read_help", lambda *args: "지역 이름 검색")
    cl.post("/api/catalog/cli", json={"name": "demo"}).raise_for_status()
    item = cl.get("/api/catalog/cli:demo").json()
    assert item["description"] == "Search 서울역"
    assert item["native"]["capabilities"] == ["노선 검색"]
    catalog.register(database, "offline", Router(database, key=""))
    assert cl.get("/api/catalog/cli:offline").json()["description"] == "지역 이름 검색"


def test_offline_english_migration_is_atomic_and_preserves_identity(database):
    tool = codex.item("skill", "user/probe", "probe", "도구 설명", {})
    stamp = now()
    entry = {
        "id": tool["id"],
        "name": "probe",
        "reason": "분석 가능",
        "preferences": [{"context": "조사", "feedback": "이걸 써줘"}],
    }
    with database.connect() as db:
        catalog.put(db, tool, stamp)
        db.execute("INSERT INTO sessions VALUES ('old','A',?)", (stamp,))
        db.execute(
            "INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated) VALUES ('old','요청','요청',?,'openrouter',?)",
            (json.dumps([entry]), stamp),
        )
        db.execute(
            "INSERT INTO recommendations(session_id,query_key,query,ranking,mode,updated) VALUES ('old','check','Check','[]','openrouter',?)",
            (stamp,),
        )
        db.execute(
            """INSERT INTO evaluations(session_id,tool_id,context,author,scope,feedback,updated)
                   VALUES ('old',?,'조사','user','preference','이걸 써줘',?)""",
            (tool["id"], stamp),
        )
        assert len(migrate_english.convert(db)) == 5
    translations = {
        "분석 가능": "Can analyze",
        "조사": "Research",
        "이걸 써줘": "Use this",
        "요청": "Check",
    }
    with pytest.raises(sqlite3.IntegrityError):
        migrate_english.migrate(database, translations)
    translations["요청"] = "Inspect 서울역 files"
    with pytest.raises(ValueError, match="Missing translation"):
        migrate_english.migrate(database, translations)
    assert database.rows("SELECT query FROM recommendations WHERE query_key='요청'")
    assert (
        database.rows("SELECT feedback FROM evaluations")[0]["feedback"] == "이걸 써줘"
    )
    translations["도구 설명"] = "Description of 서울역"
    translations["조사"] = "조사"
    backup = migrate_english.migrate(database, translations)
    assert backup.is_file()
    assert migrate_english.migrate(database, translations) is None
    r = database.rows(
        "SELECT * FROM recommendations WHERE query_key='inspect 서울역 files'"
    )[0]
    assert (
        r["updated"] == stamp
        and json.loads(r["ranking"])[0]["preferences"][0]["feedback"] == "Use this"
    )
    note = database.rows("SELECT * FROM evaluations")[0]
    assert (note["original_feedback"], note["feedback"], note["updated"]) == (
        "이걸 써줘",
        "Use this",
        stamp,
    )
    with database.connect() as db:
        catalog.put(db, tool, now())
        assert (
            db.execute(
                "SELECT count(*) FROM documents WHERE documents MATCH 'description'"
            ).fetchone()[0]
            == 1
        )
        catalog.put(db, {**tool, "description": "New upstream content"}, now())
        assert (
            db.execute("SELECT description FROM tools").fetchone()[0]
            == "New upstream content"
        )


def test_repo_skill_refresh_and_recommendation_scope(database, tmp_path, monkeypatch):
    from pathlib import Path

    roots = [tmp_path / folder / "project" for folder in ("a", "b")]
    for root in roots:
        (root / ".git").mkdir(parents=True)

    def source(root):
        return str(root / ".agents" / "skills" / "local-audit" / "SKILL.md")

    def list_for(method, params):
        root = Path(params["cwds"][0])
        return {
            "data": [
                {
                    "cwd": str(root),
                    "skills": [
                        {
                            "name": "local-audit",
                            "description": "review local requirements",
                            "path": source(root),
                            "scope": "repo",
                            "enabled": True,
                        }
                    ],
                }
            ]
        }

    def inventory(cwd):
        items, _ = codex.skills(list_for, cwd, set(), set())
        return {"skill": items}, [], (), set()

    monkeypatch.setattr(codex, "inventory", inventory)
    # A pre-upgrade tool already has a reference in saved user feedback.
    legacy = codex.item(
        "skill",
        "repo/local-audit",
        "local-audit",
        "audit",
        {"scope": "repo", "path": source(roots[0])},
    )
    with database.connect() as db:
        catalog.put(db, legacy, now())
    cl = client(database)
    cl.post(
        "/api/evaluations",
        json={
            "session_id": "previous",
            "tool_id": legacy["id"],
            "context": "local requirements",
            "feedback": "prefer for this repository",
            "author": "user",
            "scope": "preference",
        },
    ).raise_for_status()
    for root in roots:
        cl.post("/api/catalog/sync", json={"cwd": str(root)}).raise_for_status()
    assert set(cl.get("/api/overview").json()["workspaces"]) == {
        str(root) for root in roots
    }

    def rank(cwd):
        return (
            cl.post(
                "/api/recommend",
                json={"session_id": "trial", "query": "local-audit", "cwd": str(cwd)},
            )
            .raise_for_status()
            .json()["ranking"]
        )

    assert rank("") == []
    assert rank(tmp_path / "unrelated") == []
    a = rank(roots[0] / "src")
    b = rank(roots[1])
    assert (
        len(a) == len(b) == 1
        and a[0]["id"] == legacy["id"]
        and b[0]["id"] != a[0]["id"]
    )
    assert a[0]["preferences"][0]["feedback"] == "prefer for this repository"
    assert "preferences" not in b[0]
    nested = roots[1] / "submodule"
    (nested / ".git").mkdir(parents=True)
    assert rank(nested) == []
    monkeypatch.setattr(codex, "inventory", lambda cwd: ({"skill": []}, [], (), set()))
    cl.post("/api/catalog/sync", json={"cwd": str(roots[1])}).raise_for_status()
    assert rank(roots[1]) == [] and rank(roots[0]) == a


def test_turn_final_and_source_scope(database):
    seed(database, "probe")
    cl = client(database)
    base = {
        "session_id": "thread",
        "project": "project",
        "tool_id": "mcp:probe",
        "context": "utility",
        "feedback": "first",
    }
    cl.post("/api/evaluations", json=base).raise_for_status()
    cl.post("/api/evaluations", json={**base, "feedback": "revised"}).raise_for_status()
    assert (
        cl.post("/api/evaluations", json={**base, "scope": "preference"}).status_code
        == 400
    )
    cl.post(
        "/api/evaluations",
        json={
            **base,
            "author": "user",
            "scope": "preference",
            "feedback": "prefer for snapshots",
        },
    ).raise_for_status()
    query(cl, "PrObE")
    query(cl, "probe")
    later = query(cl, "probe", "another-project")
    assert later["ranking"][0]["preferences"] == [
        {"context": "utility", "feedback": "prefer for snapshots"}
    ]
    session = cl.get("/api/sessions/thread").json()
    assert len(session["recommendations"]) == 1
    assert sorted(n["feedback"] for n in session["evaluations"]) == [
        "prefer for snapshots",
        "revised",
    ]
    ident = session["evaluations"][0]["id"]
    cl.patch(
        f"/api/evaluations/{ident}", json={"feedback": "new feedback"}
    ).raise_for_status()
    cl.delete(f"/api/evaluations/{ident}").raise_for_status()
    assert cl.delete(f"/api/evaluations/{ident}").status_code == 404


def test_roadstart_evaluations_are_read_only_and_excluded_from_advice(database):
    cl = client(database)
    with database.connect() as db:
        for kind, ident in (("skill", "user/roadstart"), ("cli", "roadstart.exe")):
            catalog.put(db, codex.item(kind, ident, "roadstart", "advisor", {}), now())
    base = {"session_id": "blocked", "context": "test", "feedback": "feedback"}
    for tool in cl.get("/api/catalog").json():
        assert tool["can_evaluate"] is False
        for author in ("user", "agent"):
            response = cl.post(
                "/api/evaluations",
                json={**base, "tool_id": tool["id"], "author": author},
            )
            assert (
                response.status_code == 400 and "Roadstart" in response.json()["detail"]
            )
    assert cl.get("/api/sessions").json() == []

    # Simulate a user preference recorded by an older installation.
    with database.connect() as db:
        db.execute("INSERT INTO sessions VALUES ('legacy', 'Test', ?)", (now(),))
        ident = db.execute(
            """INSERT INTO evaluations(session_id,tool_id,context,author,scope,feedback,updated)
               VALUES ('legacy','skill:user/roadstart','uniquelegacyword','user','preference','historical',?)
               RETURNING id""",
            (now(),),
        ).fetchone()[0]
    path = f"/api/evaluations/{ident}"
    assert cl.patch(path, json={"feedback": "modified"}).status_code == 400
    assert query(cl, "uniquelegacyword")["ranking"] == []
    note = cl.get("/api/evaluations").json()[0]
    assert note["feedback"] == "historical" and note["can_evaluate"] is False
    cl.delete(path).raise_for_status()
    seed(database, "roadstart-helper")
    cl.post(
        "/api/evaluations", json={**base, "tool_id": "mcp:roadstart-helper"}
    ).raise_for_status()


def test_refresh_preserves_cli_and_last_good_schema(database, monkeypatch):
    cl = client(database)
    monkeypatch.setattr(catalog.shutil, "which", lambda n: "demo.exe")
    monkeypatch.setattr(
        catalog,
        "read_help",
        lambda binary, args: (
            "Usage: demo\nCommands:\n  build  Build it\nOptions:\n  --flag  Flag"
            if len(args) == 1
            else "Options:\n  --fast  Work quickly"
        ),
    )
    cl.post("/api/catalog/cli", json={"name": "demo"}).raise_for_status()
    detail = cl.get("/api/catalog/cli:demo").json()
    assert detail["native"]["commands"][1]["options"][0]["flags"] == "--fast"
    seed(database, "probe", "old")
    failed = codex.item(
        "mcp", "probe", "probe", "probe", {"incomplete": True, "functions": []}
    )
    monkeypatch.setattr(
        codex,
        "inventory",
        lambda cwd: ({"mcp": [failed]}, ["MCP probe: failed"], (), set()),
    )
    cl.post("/api/catalog/sync", json={}).raise_for_status()
    assert cl.get("/api/catalog/mcp:probe").json()["native"]["functions"]
    assert cl.get("/api/catalog/mcp:old").status_code == 404
    monkeypatch.setattr(codex, "inventory", lambda cwd: ({"mcp": []}, [], (), set()))
    cl.post("/api/catalog/sync", json={}).raise_for_status()
    assert [t["id"] for t in cl.get("/api/catalog").json()] == ["cli:demo"]
    assert query(cl, "old")["ranking"] == []
    assert cl.delete("/api/catalog/cli:demo").status_code == 200


def test_remote_ranking_cache_preferences_and_usage(database):
    seed(database, "alpha", "beta")
    with database.connect() as db:
        catalog.put(
            db,
            codex.item(
                "skill",
                "repo/unrelated",
                "private-repo-review",
                "private-repo-review",
                {"scope": "repo", "workspace": str(database.path.parent)},
            ),
            now(),
        )
    calls = []

    def respond(req):
        payload = json.loads(req.content)
        assert "private-repo-review" not in req.content.decode()
        calls.append((req.url.path, payload))
        assert req.headers["authorization"] == "Bearer fake"
        if req.url.path.endswith("/embeddings"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": i, "embedding": [1, 0.5]}
                        for i in range(len(payload["input"]))
                    ],
                    "usage": {"total_tokens": 3},
                },
            )
        data = json.loads(payload["messages"][-1]["content"])
        preferred = next(
            c["id"]
            for c in data["candidates"]
            if any(n["scope"] == "preference" for n in c["experience"])
        )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "ranking": [
                                        {"id": "missing", "reason": "bad"},
                                        {
                                            "id": preferred,
                                            "reason": "matches preference",
                                        },
                                        {"id": preferred, "reason": "duplicate"},
                                    ]
                                }
                            )
                        }
                    }
                ],
                "usage": {"total_tokens": 20, "cost": 0.0001},
            },
        )

    factory = lambda db: Router(db, key="fake", transport=httpx.MockTransport(respond))
    cl = client(database, factory)
    cl.post(
        "/api/evaluations",
        json={
            "session_id": "earlier",
            "project": "A",
            "tool_id": "mcp:beta",
            "context": "review",
            "feedback": "prefer beta for this kind of review",
            "author": "user",
            "scope": "preference",
        },
    ).raise_for_status()
    first = query(cl, "review")
    assert first["mode"] == "openrouter" and [r["id"] for r in first["ranking"]] == [
        "mcp:beta"
    ]
    assert len(calls) == 3
    query(cl, "review")
    assert len(calls) == 5
    assert cl.get("/api/overview").json()["usage"]["calls"] == 5
    cl.patch(
        "/api/evaluations/1", json={"feedback": "use beta for reviews of shaders"}
    ).raise_for_status()
    query(cl, "review")
    assert len(calls) == 8 and len(calls[-3][1]["input"]) == 1


def test_remote_failure_reports_error_without_replacing_success(database):
    seed(database, "probe")
    query(client(database), "probe")
    saved = database.rows("SELECT * FROM recommendations")
    cl = client(
        database,
        lambda db: Router(
            db,
            key="fake",
            transport=httpx.MockTransport(lambda req: httpx.Response(401)),
        ),
    )
    response = cl.post(
        "/api/recommend", json={"session_id": "thread", "query": "probe"}
    )
    assert response.status_code == 401 and "401" in response.json()["detail"]
    assert (
        "ranking" not in response.json()
        and database.rows("SELECT * FROM recommendations") == saved
    )
    offline = client(database, lambda db: Router(db, key=""))
    assert (
        offline.post(
            "/api/recommend", json={"session_id": "thread", "query": "probe"}
        ).status_code
        == 503
    )


@pytest.mark.parametrize("failure", ["429", "timeout"])
def test_retry_same_hydrogen_and_record_cost(database, monkeypatch, failure):
    seed(database, "probe")
    database.set_settings({"chat_model": "legacy-model"})
    sleeps = []
    monkeypatch.setattr("roadstart.router.time.sleep", sleeps.append)
    calls = []

    def respond(req):
        body = json.loads(req.content)
        if req.url.path.endswith("embeddings"):
            return httpx.Response(
                200,
                json={
                    "data": [{"index": 0, "embedding": [1]}],
                    "usage": {"cost": 0, "is_byok": False},
                },
            )
        calls.append(body["model"])
        if len(calls) == 1:
            if failure == "429":
                return httpx.Response(429, headers={"Retry-After": "12"})
            raise httpx.ReadTimeout("timeout", request=req)
        return httpx.Response(
            200,
            json={
                "id": "gen-test",
                "choices": [
                    {
                        "message": {
                            "content": '{"ranking":[{"id":"mcp:probe","reason":"probe"}]}'
                        }
                    }
                ],
                "usage": {
                    "total_tokens": 17,
                    "cost": 0.000000001,
                    "is_byok": True,
                    "cost_details": {"upstream_inference_cost": 0.0001995},
                },
            },
        )

    cl = client(
        database,
        lambda db: Router(db, key="fake", transport=httpx.MockTransport(respond)),
    )
    assert query(cl, "probe")["mode"] == "openrouter"
    assert len(sleeps) == 1 and (failure != "429" or sleeps == [12])
    assert calls == [config.CHAT_MODEL] * 2
    usage = cl.get("/api/overview").json()["usage"]
    assert usage["verified_usd"] == "0.000199501"
    assert usage["unknown"] == int(failure == "timeout")
    assert usage["total_usd"] == (None if failure == "timeout" else "0.000199501")
    assert cl.patch("/api/settings", json={"chat_model": "other"}).status_code == 400


@pytest.mark.parametrize(
    ("failure", "attempts", "status"),
    [("429", 3, 429), ("long", 1, 429), ("timeout", 2, 504)],
)
def test_persistent_failure_not_returned_as_a_recommendation(
    database, monkeypatch, failure, attempts, status
):
    seed(database, "probe")
    monkeypatch.setattr("roadstart.router.time.sleep", lambda delay: None)
    calls = []

    def respond(req):
        if req.url.path.endswith("embeddings"):
            return httpx.Response(
                200, json={"data": [{"index": 0, "embedding": [1.0]}]}
            )
        calls.append(req)
        if failure == "timeout":
            raise httpx.ReadTimeout("timeout", request=req)
        return httpx.Response(
            429, headers={"Retry-After": "90" if failure == "long" else "0"}
        )

    cl = client(
        database,
        lambda db: Router(db, key="fake", transport=httpx.MockTransport(respond)),
    )
    res = cl.post("/api/recommend", json={"session_id": "error", "query": "probe"})
    assert (
        res.status_code == status
        and "ranking" not in res.json()
        and len(calls) == attempts
    )
    assert database.rows("select * from recommendations") == []
    if failure == "long":
        assert "90초" in res.json()["detail"]


def test_receipts_do_not_double_count_non_byok_or_assume_legacy_is_free(database):
    from roadstart.billing import record_usage

    with database.connect() as db:
        db.execute(
            "INSERT INTO usage(model,operation,tokens,cost,created) VALUES ('old','recommend',10,0,?)",
            (now(),),
        )
    record_usage(
        database,
        config.CHAT_MODEL,
        "recommend",
        {
            "usage": {
                "cost": 0.125,
                "is_byok": False,
                "cost_details": {"upstream_inference_cost": 0.10},
            }
        },
    )
    record_usage(
        database,
        config.CHAT_MODEL,
        "recommend",
        {"usage": {"cost": 0, "is_byok": True}},
    )
    result = client(database).get("/api/overview").json()["usage"]
    assert (
        result["verified_usd"] == "0.125"
        and result["unknown"] == 2
        and result["total_usd"] is None
        and result["cost"] is None
        and result["priced"] == 1
    )
    cl = client(
        database,
        lambda db: Router(
            db,
            key="fake",
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    200,
                    json={
                        "data": {
                            "usage": 0.000000021,
                            "byok_usage": 1.123456789,
                            "label": "private",
                        }
                    },
                )
            ),
        ),
    )
    assert cl.get("/api/billing/key").json() == {
        "credit_usd": "0.000000021",
        "byok_usd": "1.123456789",
        "total_usd": "1.123456810",
    }


def test_embedding_route_with_single_input_only(database):
    seed(database, "red", "blue", "green")
    payloads = []

    def respond(req):
        if req.url.path.endswith("/embeddings"):
            texts = json.loads(req.content)["input"]
            payloads.append(texts)
            if len(texts) > 1:
                return httpx.Response(404)
            return httpx.Response(
                200, json={"data": [{"index": 0, "embedding": [1, len(texts[0])]}]}
            )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"ranking":[]}'}}]}
        )

    cl = client(
        database,
        lambda db: Router(db, key="fake", transport=httpx.MockTransport(respond)),
    )
    assert query(cl, "blue")["warning"] is None
    vectors = database.rows(
        "SELECT t.search_text,v.vector FROM tools t JOIN vectors v ON v.tool_id=t.id"
    )
    assert len(vectors) == 3
    for row in vectors:
        assert list(array("f", row["vector"])) == [1, len(row["search_text"]) + 1]
    payloads.clear()
    assert query(cl, "green")["warning"] is None
    assert payloads == [["green"]]


def test_legacy_blank_model_is_migrated_and_embedding_is_mandatory(database):
    seed(database, "probe")
    database.set_settings({"embed_model": ""})
    calls = []

    def respond(req):
        body = json.loads(req.content)
        calls.append((req.url.path, body["model"]))
        if req.url.path.endswith("embeddings"):
            return httpx.Response(
                200, json={"data": [{"index": 0, "embedding": [1.0]}]}
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"ranking":[{"id":"mcp:probe","reason":"matched"}]}'
                        }
                    }
                ]
            },
        )

    cl = client(
        database,
        lambda db: Router(db, key="fake", transport=httpx.MockTransport(respond)),
    )
    assert cl.get("/api/settings").json()["embed_model"] == config.EMBED_MODEL
    assert cl.patch("/api/settings", json={"embed_model": " "}).status_code == 400
    assert query(cl, "unrelated-phrase")["ranking"][0]["id"] == "mcp:probe"
    assert calls == [("/api/v1/embeddings", config.EMBED_MODEL)] * 2 + [
        ("/api/v1/chat/completions", config.CHAT_MODEL)
    ]


@pytest.mark.parametrize("vector", [[], [0, 0], [1, 2, 3]])
def test_malformed_embedding_never_falls_back_to_other_results(database, vector):
    seed(database, "probe")
    requests = []

    def respond(req):
        assert req.url.path.endswith("/embeddings")
        requests.append(req)
        value = [1.0] if len(requests) == 1 else vector
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": value}]})

    cl = client(
        database,
        lambda db: Router(db, key="test", transport=httpx.MockTransport(respond)),
    )
    response = cl.post("/api/recommend", json={"session_id": "test", "query": "probe"})
    assert response.status_code == 502
    assert len(requests) == 2
    assert database.rows("SELECT * FROM recommendations") == []


def test_parallel_queries_share_cold_index(database):
    from roadstart.advisor import semantic

    seed(database, "probe")
    rows = database.rows("SELECT id,search_text FROM tools")
    notes = {"mcp:probe": []}
    requests = []
    ready = Barrier(2)

    def respond(req):
        texts = json.loads(req.content)["input"]
        requests.extend(texts)
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0]}]})

    def search(query_text):
        router = Router(database, key="fake", transport=httpx.MockTransport(respond))
        ready.wait(timeout=5)
        return semantic(database, router, rows, notes, query_text)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(search, ["first", "second"])) == [
            ["mcp:probe"],
            ["mcp:probe"],
        ]
    assert sorted(requests) == sorted(
        [rows[0]["search_text"] + "\n", "first", "second"]
    )


def test_only_lesson_and_scoped_user_feedback_feed_recommendations(database):
    seed(database, "probe")
    cl = client(database)
    note = {
        "session_id": "first",
        "tool_id": "mcp:probe",
        "context": "inspection",
        "feedback": "incidental",
    }
    ident = cl.post("/api/evaluations", json=note).raise_for_status().json()["id"]
    assert query(cl, "incidental", "later")["ranking"] == []
    cl.patch(
        f"/api/evaluations/{ident}",
        json={"feedback": "incidental", "guidance": "transcription requires a decoder"},
    ).raise_for_status()
    assert query(cl, "decoder", "later")["ranking"][0]["id"] == "mcp:probe"
    assert query(cl, "incidental", "later")["ranking"] == []
    cl.post(
        "/api/evaluations", json={**note, "author": "user", "feedback": "portrait"}
    ).raise_for_status()
    assert query(cl, "portrait", "first")["ranking"]
    assert query(cl, "portrait", "later")["ranking"] == []
    cl.patch(
        f"/api/evaluations/{ident}", json={"feedback": "different evidence"}
    ).raise_for_status()
    assert query(cl, "decoder", "later")["ranking"] == []
    assert len(cl.get("/api/evaluations").json()) == 2


def test_local_api_write_boundary_and_key_redaction(database, monkeypatch):
    cl = client(database)
    assert (
        cl.post(
            "/api/catalog/cli",
            headers={"X-Roadstart": "", "Origin": "http://unrelated.test"},
            json={"name": "rg"},
        ).status_code
        == 403
    )
    assert cl.get("/api/health", headers={"Host": "unrelated.test"}).status_code == 400
    monkeypatch.setattr(config, "api_key", lambda: "secret-token")
    res = cl.get("/api/settings")
    assert res.json()["key_set"] and "secret-token" not in res.text
    assert cl.post("/api/catalog/cli", json={"name": "demo;bad"}).status_code == 400


def test_install_roundtrip_and_user_file_conflict(tmp_path, monkeypatch):
    home = tmp_path / "Codex"
    home.mkdir()
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setenv("ROADSTART_HOME", str(tmp_path / "Roadstart"))
    original = "사용자 지침\r\n".encode()
    instructions = home / "AGENTS.md"
    instructions.write_bytes(original)
    install.run("install")
    install.run("install")
    assert instructions.read_text(encoding="utf8").count(install.START) == 1
    install.run("uninstall")
    install.run("uninstall")
    assert instructions.read_bytes() == original
    skill = home / "skills" / "roadstart" / "SKILL.md"
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text("user-owned", encoding="utf8")
    with pytest.raises(ValueError):
        install.run("install")
    assert skill.read_text() == "user-owned"


@pytest.mark.parametrize("version", ["0.1.0", "0.2.0"])
def test_existing_managed_block_upgrades_in_place(tmp_path, monkeypatch, version):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    path = tmp_path / "AGENTS.md"
    path.write_text(
        f"before\n\n<!-- Roadstart {version} managed -->\nlegacy\n<!-- End Roadstart -->\nafter",
        encoding="utf8",
    )
    install.run("install")
    install.run("install")
    text = path.read_text(encoding="utf8")
    assert text.startswith("before") and text.endswith("after")
    assert text.count(install.START) == text.count(install.END) == 1
    assert "legacy" not in text and "roadstart use" in text
    skill = (tmp_path / "skills/roadstart/SKILL.md").read_text(encoding="utf8")
    assert (
        "{{CLI}}" not in skill and "upgrade --all" in skill and "consolidate" in skill
    )
