"""Regression tests for the public API, ranking, catalog sync and installer ownership."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from roadstart import catalog, codex, config, install
from roadstart.api import create_app
from roadstart.db import Database, now
from roadstart.router import Router


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "roadstart.sqlite3")


def client(database, factory=None):
    return TestClient(
        create_app(database, factory or (lambda db: Router(db, key=""))),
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
    assert [r["id"] for r in query(cl, "Playwright로 확인")["ranking"]] == [
        "mcp:playwright"
    ]
    assert query(cl, "🪻")["ranking"] == []
    assert query(cl, "nonexistent")["ranking"] == []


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


def test_remote_failure_falls_back_and_reports(database):
    seed(database, "probe")
    cl = client(
        database,
        lambda db: Router(
            db,
            key="fake",
            transport=httpx.MockTransport(lambda req: httpx.Response(401)),
        ),
    )
    result = query(cl, "probe")
    assert (
        result["mode"] == "local"
        and "401" in result["warning"]
        and len(result["ranking"]) == 1
    )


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
