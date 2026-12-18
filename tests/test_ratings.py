"""Ratings belong to a single actual use, never to a ranking or a lesson."""

import httpx
from playwright.sync_api import expect, sync_playwright
from test_dashboard import dashboard  # noqa: F401
from test_roadstart import client, seed

from roadstart import experience
from roadstart.db import Database


def test_rate_update_clear_and_session_projection(tmp_path):
    path = tmp_path / "ratings.sqlite"
    db = Database(path)
    seed(db, "alpha", "beta")
    task = {"session_id": "work", "task_id": "first"}
    primary = {**task, "tool_id": "mcp:alpha"}
    other_tool = {**primary, "tool_id": "mcp:beta"}
    other_task = {**primary, "task_id": "second"}
    other_session = {**primary, "session_id": "work/other"}
    with client(db) as cl:
        cl.post(
            "/api/recommend", json={**task, "query": "Inspect alpha"}
        ).raise_for_status()
        for identity in [primary, other_tool, other_task, other_session]:
            cl.post(
                "/api/use", json={**identity, "outcome": "success"}
            ).raise_for_status()

        session = cl.get("/api/sessions/work").raise_for_status().json()
        original = session["recommendations"][0]
        assert original["ranking"] and all(
            row["stars"] is None for row in original["uses"]
        )
        assert cl.get("/api/ratings").json() == []
        with db.connect() as conn:
            evidence = experience.evidence(conn)

        def save(identity, stars):
            body = {**identity, "stars": stars}
            data = cl.put("/api/ratings", json=body).raise_for_status().json()
            assert data["updated"] and data == {**body, "updated": data["updated"]}
            return data

        save(primary, 5)
        isolated = save(other_session, 2)
        save(other_tool, 3)
        save(other_task, 4)
        revised = save(primary, 1)
        saved = cl.get("/api/ratings").json()
        assert len(saved) == 4 and isolated in saved and revised in saved
        session = cl.get("/api/sessions/work").json()
        record = session["recommendations"][0]
        assert record["ranking"] == original["ranking"]
        assert {row["tool_id"]: row["stars"] for row in record["uses"]} == {
            "mcp:alpha": 1,
            "mcp:beta": 3,
        }
        assert session["unranked_tasks"][0]["uses"][0]["stars"] == 4
        assert session["evaluations"] == []
        with db.connect() as conn:
            assert experience.evidence(conn) == evidence
        cl.post("/api/use", json={**primary, "outcome": "partial"}).raise_for_status()

    with client(Database(path)) as cl:
        assert cl.get("/api/ratings").json() == saved
        for _ in range(2):
            cl.put("/api/ratings", json={**primary, "stars": None}).raise_for_status()
        assert cl.get("/api/ratings").json() == [row for row in saved if row != revised]
        with db.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE id='work'")
        assert cl.get("/api/ratings").json() == [isolated]


def test_ratings_require_actual_use_and_exact_identity(tmp_path):
    db = Database(tmp_path / "ratings.sqlite")
    seed(db, "alpha", "beta")
    task = {"session_id": "work", "task_id": "one"}
    use = {**task, "tool_id": "mcp:alpha"}
    body = {**use, "stars": 4}
    with client(db) as cl:
        cl.post(
            "/api/recommend", json={**task, "query": "Inspect alpha"}
        ).raise_for_status()
        assert cl.put("/api/ratings", json=body).status_code == 404
        cl.post("/api/use", json=use).raise_for_status()
        blocked = cl.put(
            "/api/ratings", json=body, headers={"Origin": "https://foreign.example"}
        )
        assert blocked.status_code == 403
        saved = cl.put("/api/ratings", json=body).raise_for_status().json()
        for stars in [False, True, 4.0, "4", 4.5, 0, -1, 6, [], {}]:
            assert (
                cl.put("/api/ratings", json={**use, "stars": stars}).status_code == 422
            )
        for field in body:
            missing = {k: v for k, v in body.items() if k != field}
            assert cl.put("/api/ratings", json=missing).status_code == 422
        for field in use:
            assert cl.put("/api/ratings", json={**body, field: " "}).status_code == 422
            for other in ["unknown", " " + body[field]]:
                for stars in [None, 5]:
                    invalid = {**body, field: other, "stars": stars}
                    assert cl.put("/api/ratings", json=invalid).status_code == 404
        assert (
            cl.put("/api/ratings", json={**body, "updated": "today"}).status_code == 422
        )
        assert cl.get("/api/ratings").json() == [saved]


def test_rate_with_keyboard_and_clear_after_reload(dashboard):  # noqa: F811
    task = {"session_id": "work", "task_id": "one"}
    use = {**task, "tool_id": "cli:python"}
    with httpx.Client(base_url=dashboard, headers={"X-Roadstart": "1"}) as cl:
        cl.post("/api/catalog/cli", json={"name": "python"}).raise_for_status()
        cl.post(
            "/api/recommend", json={**task, "query": "Fix the Python test failure"}
        ).raise_for_status()
        cl.post("/api/use", json={**use, "outcome": "success"}).raise_for_status()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 760})
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(dashboard + "/#sessions")
            page.locator("#history-list .task-row").first.click()
            widget = page.locator("dialog .use-outcome .user-rating")
            expect(widget.get_by_role("radio")).to_have_count(5)
            expect(widget.get_by_role("radio", checked=True)).to_have_count(0)
            expect(widget.get_by_role("button", name="지우기")).to_have_count(0)
            page.evaluate("""async () => {
                const { rating } = await import('/ratings.js');
                document.querySelector('#dialog-body').insertAdjacentHTML(
                  'beforeend', rating('work', 'one', 'cli:python', null)
                );
                window.saved = [];
                document.addEventListener('roadstart-rating', e => saved.push(e.detail));
            }""")
            second = page.locator("#dialog-body > .user-rating")
            widget.get_by_role("radio", name="3점").click()
            expect(second.get_by_role("radio", name="3점")).to_be_checked()
            second.get_by_role("radio", name="3점").press("ArrowRight")
            expect(widget.get_by_role("radio", name="4점")).to_be_checked()
            expect(second.get_by_role("radio", name="4점")).to_be_focused()
            page.keyboard.press("End")
            expect(widget.get_by_role("radio", name="5점")).to_be_checked()
            assert [r["stars"] for r in page.evaluate("saved")] == [3, 4, 5]
            assert widget.evaluate("el=>el.scrollWidth <= el.clientWidth")
            page.keyboard.press("Escape")
            page.locator("#language").select_option("en")
            page.reload()
            page.locator("#history-list .task-row").first.click()
            expect(widget.get_by_role("radio", name="5 stars")).to_be_checked()
            page.route(
                "**/api/ratings",
                lambda route: route.fulfill(status=500, json={"detail": "Save failed"}),
                times=1,
            )
            widget.get_by_role("radio", name="1 star").click()
            expect(widget.get_by_role("status")).to_have_text("Save failed")
            expect(widget.get_by_role("radio", name="5 stars")).to_be_checked()
            widget.get_by_role("button", name="Clear").click()
            expect(widget.get_by_role("status")).to_have_text("Cleared")
            expect(widget.get_by_role("radio", checked=True)).to_have_count(0)
            expect(widget.get_by_role("radio", name="1 star")).to_be_focused()
            assert httpx.get(dashboard + "/api/ratings").json() == []
            assert not errors
        finally:
            browser.close()


def test_catalog_rating_history_opens_rated_task(dashboard):  # noqa: F811
    old = {"session_id": "older", "task_id": "same", "tool_id": "cli:python"}
    fresh = {**old, "session_id": "newer"}
    query = "Fix Python <script> tests"
    with httpx.Client(base_url=dashboard, headers={"X-Roadstart": "1"}) as cl:
        cl.post("/api/catalog/cli", json={"name": "python"}).raise_for_status()
        cl.post("/api/use", json=old).raise_for_status()
        cl.post(
            "/api/recommend",
            json={"session_id": "newer", "task_id": "same", "query": query},
        ).raise_for_status()
        cl.post("/api/use", json=fresh).raise_for_status()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 320, "height": 760})
                page.set_default_timeout(5000)
                requests = []
                page.on(
                    "request",
                    lambda r: (
                        requests.append(r.url)
                        if r.url.endswith("/api/ratings")
                        else None
                    ),
                )
                page.goto(dashboard + "/#catalog")
                tool = page.locator('.tool-entry[data-id="cli:python"]')
                tool.wait_for()
                assert not requests
                tool.click()
                page.locator("dialog .tool-evidence").wait_for()
                panel = page.locator(".personal-ratings")
                expect(panel).to_have_count(0)
                assert len(requests) == 1
                page.keyboard.press("Escape")
                cl.put("/api/ratings", json={**old, "stars": 2}).raise_for_status()
                latest = (
                    cl.put("/api/ratings", json={**fresh, "stars": 5})
                    .raise_for_status()
                    .json()
                )
                tool.click()
                expect(panel.locator("h3")).to_have_text("내 평가")
                assert len(requests) == 2
                expect(panel.locator("time").first).to_have_attribute(
                    "datetime", latest["updated"]
                )
                expect(panel.locator(".saved-stars").first).to_have_attribute(
                    "aria-label", "5점 만점에 5점"
                )
                expect(panel.locator("button").first).to_have_text(query)
                assert not panel.locator("script").count()
                panel.locator("summary").press("Enter")
                expect(panel.locator("details .saved-stars > span svg")).to_have_count(
                    2
                )
                assert panel.evaluate("el => el.scrollWidth <= el.clientWidth")
                panel.locator("details button").press("Enter")
                page.locator(
                    ".session-decision[open] .work-edit[data-session=older]"
                ).wait_for()
                expect(page.get_by_role("radio", name="2점")).to_be_checked()
            finally:
                browser.close()
