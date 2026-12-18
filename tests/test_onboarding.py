"""The setup flow uses the target checkout, not a project name or a simulated use."""

from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright
from test_dashboard import dashboard  # noqa: F401
from test_roadstart import client

from roadstart import codex, config
from roadstart.db import Database


def _inventory(cwd):
    shared = codex.item("mcp", "probe", "probe", "Find routines", {})
    return {"mcp": [shared], "skill": [], "plugin": []}, [], (), set()


def test_project_sync_without_repo_skills_is_scoped_and_durable(tmp_path, monkeypatch):
    database = Database(tmp_path / "first.db")
    monkeypatch.setattr(config, "api_key", lambda: "")
    root = tmp_path / "Test Project"
    root.mkdir()
    calls = []

    def inventory(cwd):
        calls.append(cwd)
        return _inventory(cwd)

    monkeypatch.setattr(codex, "inventory", inventory)
    cl = client(database)
    for path in ("", "work", str(tmp_path / "absent")):
        assert cl.post("/api/catalog/sync", json={"cwd": path}).status_code == 400
    assert calls == []
    cl.post("/api/catalog/sync", json={"cwd": str(root)}).raise_for_status()
    assert calls == [str(root.resolve())]
    status = client(Database(database.path)).get("/api/overview").json()
    assert status["workspaces"] == calls
    project = status["setup"]["projects"][0]
    assert project["task"] is None
    assert project["counts"]["scoped"] == 0
    assert project["counts"]["mcp"] == 1
    assert project["updated"] == status["last_sync"]
    assert not status["key_set"] and status["usage"]["calls"] == 0


def test_legacy_refresh_keeps_repo_entries_and_their_sync_time(tmp_path, monkeypatch):
    db = Database(tmp_path / "legacy.db")
    root = tmp_path / "demo"
    root.mkdir()
    cl = client(db)
    item = codex.item(
        "skill",
        "repo/one",
        "one",
        "Only in this project",
        {"scope": "repo", "workspace": str(root)},
    )
    monkeypatch.setattr(
        codex, "inventory", lambda _: ({"skill": [item]}, ["warn"], (), set())
    )
    cl.post("/api/catalog/sync", json={"cwd": str(root)}).raise_for_status()
    before = cl.get("/api/overview").json()["setup"]
    assert before["projects"][0]["counts"]["scoped"] == 1
    assert before["projects"][0]["warning_count"] == 1
    monkeypatch.setattr(codex, "inventory", _inventory)
    cl.post("/api/catalog/sync", json={}).raise_for_status()
    assert cl.get("/api/overview").json()["setup"] == before
    assert cl.get("/api/catalog/skill:repo/one").status_code == 200


def test_setup_needs_same_folder_and_codex_session_and_task(tmp_path, monkeypatch):
    db = Database(tmp_path / "tasks.db")
    cl = client(db)
    monkeypatch.setattr(codex, "inventory", _inventory)
    a, b = [tmp_path / name / "project" for name in ("first", "second")]
    for folder in (a, b):
        folder.mkdir(parents=True)
        cl.post("/api/catalog/sync", json={"cwd": str(folder)}).raise_for_status()

    def task(folder):
        records = cl.get("/api/overview").json()["setup"]["projects"]
        return next(row["task"] for row in records if Path(row["cwd"]) == folder)

    def recommend(session, folder, task="code"):
        cl.post(
            "/api/recommend",
            json={
                "session_id": session,
                "task_id": task,
                "cwd": str(folder),
                "query": "probe",
            },
        ).raise_for_status()

    def use(session, task="code"):
        cl.post(
            "/api/use",
            json={
                "session_id": session,
                "task_id": task,
                "tool_id": "mcp:probe",
                "outcome": "success",
            },
        ).raise_for_status()

    recommend("web-preview", a)
    use("web-preview")
    recommend("elsewhere", b)
    use("elsewhere")
    assert task(a) is None and task(b)["linked"]
    recommend("codex", a)
    use("codex", "other")
    use("other")
    assert not task(a)["linked"]
    use("codex")
    assert task(a)["linked"]
    recommend("codex", a, "new")
    assert task(a)["task_id"] == "code"


def test_setup_dashboard_walkthrough(dashboard, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(codex, "inventory", _inventory)
    sent = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 760})
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on(
                "request", lambda r: sent.append(r.url) if r.method == "POST" else None
            )
            page.goto(dashboard)
            page.locator("[data-setup=sample]").click()
            page.locator(".setup-sample").wait_for()
            assert not sent
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator("[data-setup=project]").click()
            page.locator("#setup-path").fill(str(tmp_path))
            page.get_by_label("언어", exact=True).select_option("en")
            assert page.locator("#setup-path").input_value() == str(tmp_path)
            page.locator("[data-setup=sync]").click()
            page.locator("#setup [href='#settings']").click()
            page.locator(".setup-return").wait_for()
            monkeypatch.setattr(config, "api_key", lambda: "fixture")
            page.locator(".setup-return").click()
            page.locator("#setup-request").wait_for()
            assert sent == [dashboard + "/api/catalog/sync"]
            assert page.locator("#workspace-picker").input_value() == str(tmp_path)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            with page.expect_request(dashboard + "/api/catalog/sync") as sync:
                page.locator("[data-action=sync]").click()
            assert sync.value.post_data_json == {"cwd": str(tmp_path)}
            page.locator("[data-setup=later]").click()
            page.reload()
            page.locator("[data-setup=resume]").click()
            page.locator("#setup-request").wait_for()
            body = {"session_id": "real-task", "task_id": "probe"}
            with httpx.Client(base_url=dashboard, headers={"X-Roadstart": "1"}) as cl:
                cl.post(
                    "/api/recommend",
                    json={**body, "query": "probe", "cwd": str(tmp_path)},
                ).raise_for_status()
                page.locator("[data-setup=check]").click()
                page.get_by_text("Waiting for a recorded use.", exact=False).wait_for()
                cl.post(
                    "/api/use",
                    json={**body, "tool_id": "mcp:probe", "outcome": "success"},
                ).raise_for_status()
                page.locator("[data-setup=check]").click()
                page.locator("#setup [data-action=task]").click()
                page.locator(".session-decision[open]").wait_for()
            assert not errors
        finally:
            browser.close()
