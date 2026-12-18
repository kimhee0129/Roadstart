"""Follow task goals through their stages, recorded tools, and prior evidence."""

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright
from test_dashboard import dashboard  # noqa: F401
from test_roadstart import client, seed
from test_tasks import call

from roadstart import experience
from roadstart.db import Database


def test_workflows_count_each_request_once_across_overlapping_tool_categories(tmp_path):
    db = Database(tmp_path / "flow.db")
    seed(db, "one", "two")
    with db.connect() as c:
        c.executemany(
            "INSERT INTO tool_categories VALUES (?,?)",
            [("mcp:one", "Build"), ("mcp:one", "Test"), ("mcp:two", "Test")],
        )
    with client(db) as cl:
        task = ["--session", "test", "--task", "fix"]
        call(cl, "recommend", "Fix the test failure in module one", *task)
        call(cl, "use", "mcp:one", "--outcome", "partial", *task)
        call(cl, "use", "mcp:two", "--outcome", "success", *task)
        call(cl, "use", "mcp:one", "--outcome", "failure", *task)
        second = ["--session", "other", "--task", "fix"]
        call(cl, "recommend", "Plan the product roadmap", *second)
        call(cl, "use", "mcp:two", *second)
        tasks = cl.get("/api/tasks").raise_for_status().json()
    data = experience.stats(db)
    assert sum(c["uses"] for c in data["categories"]) == 4
    assert data["uses"] == 3 and len(tasks) == 2
    assert all(row["first_use"] for row in tasks)
    assert {
        (r["workflow"]["key"], r["workflow"]["stage"], len(r["uses"])) for r in tasks
    } == {
        ("coding", "debug", 2),
        ("planning", "design", 1),
    }


@pytest.fixture
def flow_page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            yield page
            assert not errors
        finally:
            browser.close()


@pytest.fixture
def record(dashboard):  # noqa: F811
    with httpx.Client(base_url=dashboard, headers={"X-Roadstart": "1"}) as cl:

        def post(endpoint, **data):
            return cl.post("/api/" + endpoint, json=data).raise_for_status().json()

        post("catalog/cli", name="python")
        post("categorize")
        yield post


def test_demo_uses_no_private_records_and_writes_nothing(dashboard, flow_page):  # noqa: F811
    page = flow_page
    calls = []
    page.on("request", lambda r: calls.append(r.url) if "/api/" in r.url else None)
    page.goto(dashboard + "/#demo")
    expect(page.locator(".path-query")).to_contain_text("Node")
    page.get_by_role("radio", name="4점").press("Space")
    expect(page.get_by_role("radio", name="4점")).to_be_checked()
    page.locator("#path-method").select_option("vector")
    expect(page.get_by_role("radio", name="4점")).to_be_checked()
    page.locator(".rank [data-path-tool='cli:ast-grep']").click()
    expect(page.locator(".path-verdict")).to_contain_text("YAML")
    page.locator("[data-trial-route]").click()
    page.set_viewport_size({"width": 320, "height": 740})
    page.locator("#language").select_option("en")
    expect(page.locator(".demo-note")).to_contain_text("no paid calls")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert calls == [dashboard + "/api/health"]
    page.locator("a[href='#guide']").click()
    page.locator(".setup-sample [href='#demo']").click()
    page.locator("[data-route-example]").wait_for()
    page.locator(".path-top [href='#analytics']").click()
    expect(page.locator("#path-body")).to_contain_text("Waiting for your first request")
    assert not httpx.get(dashboard + "/api/ratings").json()
    assert not httpx.get(dashboard + "/api/trials").json()


def test_filter_drilldown_and_prior_evidence(dashboard, record, flow_page):  # noqa: F811
    page = flow_page
    original = "Plan the product roadmap"
    older = {"session_id": "older", "task_id": "previous"}
    record("recommend", **older, query=original)
    record("use", **older, tool_id="cli:python", outcome="success")
    note = record(
        "evaluations",
        **older,
        tool_id="cli:python",
        context="Include a hidden folder",
        feedback="Found it",
        guidance="Follow the <script> references",
    )
    # One stored pick predates the three pieces of evidence required for an estimate.
    early = "Implement the Python parser"
    record("recommend", session_id="early", task_id="read", query=early)
    for task_id in ("search", "inspect"):
        record(
            "evaluations",
            session_id="history",
            task_id=task_id,
            tool_id="cli:python",
            context=task_id,
            feedback="Found hidden folders",
            guidance="Read the folder recursively",
        )
    task = {"session_id": "work", "task_id": "read", "project": "One"}
    fix = "Fix the Python test failure"
    record("recommend", **task, query=fix)
    record(
        "use", **task, tool_id="cli:python", outcome="success", applied_ids=[note["id"]]
    )
    record(
        "use",
        session_id="other",
        task_id="read",
        tool_id="cli:python",
        outcome="partial",
    )

    page.goto(dashboard + "/#analytics")

    def choose(kind):
        button = page.locator(f'[data-path-type="{kind}"]')
        button.press("Enter")
        expect(button).to_have_attribute("aria-pressed", "true")
        expect(button).to_be_focused()

    def open_session(session):
        page.locator(f'.path-actions [data-id="{session}"]').press("Enter")
        page.locator(f'dialog .work-edit[data-session="{session}"]').wait_for()

    choose("other")
    expect(page.locator(".path-lane.rank .path-node")).to_have_count(0)
    expect(page.locator(".actual .route-outcome")).to_have_attribute(
        "data-result", "partial"
    )
    open_session("other")
    page.locator("dialog .review-label").filter(has_text="검토 대기").wait_for()
    page.keyboard.press("Escape")

    choose("coding")
    query = page.locator(".path-query")
    expect(query).to_have_text(fix)
    page.locator("#path-request").select_option(label=early)
    expect(query).to_have_text(early)
    expect(page.locator(".rank .fit-missing")).to_have_text("미검증")
    expect(page.locator(".rank .fit-estimate, .routes .user-rating")).to_have_count(0)
    stage = page.locator("#path-stage")
    stage.select_option("debug")
    expect(query).to_have_text(fix)
    expect(page.locator("#path-request option")).to_have_count(1)
    expect(page.locator(".path-links g.lit")).to_have_count(2)
    expect(page.locator(".path-node[aria-pressed=true]")).to_have_count(3)
    fit = page.locator(".rank .fit-estimate")
    expect(fit).to_have_text("36%")
    expect(fit.locator("g path")).to_have_count(5)
    expect(fit.locator("svg svg")).to_have_attribute("width", "36%")
    expect(page.locator(".path-verdict .lesson")).to_contain_text(
        "Follow the <script> references"
    )

    rating = page.locator(".routes .user-rating")
    expect(rating.get_by_role("radio", checked=True)).to_have_count(0)
    rating.get_by_role("radio", name="4점").press("Space")
    expect(rating.get_by_role("radio", name="4점")).to_be_checked()
    open_session("work")
    inline = page.locator("dialog .use-outcome .user-rating")
    expect(inline.get_by_role("radio", name="4점")).to_be_checked()
    inline.get_by_role("radio", name="2점").click()
    expect(rating.get_by_role("radio", name="2점")).to_be_checked()
    page.keyboard.press("Escape")
    page.locator("#path-method").select_option("keyword")
    expect(rating.get_by_role("radio", name="2점")).to_be_checked()
    expect(fit).to_have_text("36%")
    open_session("work")
    edit = page.locator("dialog .work-edit")
    edit.locator("summary").click()
    edit.locator("[name=workflow]").select_option("planning")
    edit.locator("[name=stage]").select_option("document")
    edit.locator("[data-edit-work=save]").click()
    edit.locator("summary").filter(has_text="직접 지정").wait_for()
    page.reload()
    choose("planning")
    stage.select_option("document")
    expect(query).to_have_text(fix)
    expect(stage).to_be_focused()
    open_session("work")
    edit.locator("summary").click()
    edit.locator("[data-edit-work=clear]").click()
    edit.locator("summary").filter(has_text="디버깅").wait_for()
    page.keyboard.press("Escape")

    page.set_viewport_size({"width": 320, "height": 760})
    choose("coding")
    expect(query).to_have_text(fix)
    expect(rating.get_by_role("radio", name="2점")).to_be_checked()
    assert page.locator(".path-card").evaluate(
        "el=>el.scrollWidth <= el.clientWidth && document.documentElement.scrollWidth<=innerWidth"
    )
    page.locator("[data-route-jump=statistics]").click()
    page.locator(".bar-row").first.click()
    assert page.locator("#result-category").input_value() == "0"
    page.locator("a[data-id=appliedTasks]").click()
    page.locator("#history-list .task-row").click()
    trail = page.locator("dialog .evidence-trail")
    trail.locator("summary").click()
    trail.get_by_text("Follow the <script> references", exact=True).wait_for()
    assert not trail.locator("script").count()
    trail.locator("[data-id=older]").click()
    page.locator(".session-decision[open] > summary").filter(
        has_text=original
    ).wait_for()


def test_guide_and_experiment_history_open_exact_request(dashboard, record, flow_page):  # noqa: F811
    page = flow_page
    page.set_viewport_size({"width": 320, "height": 760})
    # Two sessions deliberately reuse a task ID. The active experiment has no use yet.
    active = {"session_id": "live", "task_id": "parse"}
    done = {"session_id": "past", "task_id": "parse"}
    running = "Fix the Python parser"
    completed = "Implement a Python parser"
    record("recommend", **active, query=running)
    record("recommend", **done, query=completed)
    for status in ("offered", "approved", "running"):
        record("trials", **active, tool_id="cli:python", status=status)
    record("use", **done, trial=True, tool_id="cli:python", outcome="partial")
    page.goto(dashboard)
    page.get_by_role("button", name="시작 안내").press("Enter")
    page.locator("#setup .setup-sample").wait_for()
    expect(page.locator(".setup-steps [aria-current=step]")).to_contain_text("시작")
    page.locator("[data-setup=later]").click()
    page.locator('.setup-small a[href="#analytics"]').click()
    expect(page.locator(".path-query")).to_have_text(completed)
    jump = page.locator("[data-route-jump=experiments]")
    expect(jump).to_contain_text("python 실험 중")
    jump.press("Enter")
    expect(page.locator("#experiments")).to_be_focused()
    entry = page.locator(".trial-entry")
    expect(entry).to_have_count(1)
    expect(entry.locator("[data-trial-route]")).to_have_text(running)
    entry.locator("summary").press("Enter")
    expect(entry.locator("li")).to_have_count(4)
    page.locator("[data-trial-filter=completed]").click()
    expect(entry.locator("[data-trial-route]")).to_have_text(completed)
    expect(entry.locator(".route-outcome")).to_have_attribute("data-result", "partial")
    page.locator("[data-trial-filter=all]").click()
    expect(entry).to_have_count(2)
    page.locator("[data-trial-filter=running]").press("Enter")
    entry.locator("[data-trial-route]").press("Enter")
    expect(page.locator(".path-query")).to_have_text(running)
    expect(page.locator("#path-request")).to_be_focused()
    expect(page.locator(".path-actions [data-action=task]")).to_have_attribute(
        "data-id", "live"
    )
    expect(page.locator(".path-verdict .user-rating")).to_have_count(0)
    expect(page.locator(".request-trials .trial-badge")).to_have_attribute(
        "data-status", "running"
    )
    assert page.locator(".routes").evaluate(
        "el=>el.scrollWidth<=el.clientWidth && document.documentElement.scrollWidth<=innerWidth"
    )
    page.locator(".path-actions [data-action=task]").click()
    page.locator("dialog .work-edit[data-session=live][data-task=parse]").wait_for()
    expect(page.locator(".session-decision[open] > summary")).to_contain_text(running)
