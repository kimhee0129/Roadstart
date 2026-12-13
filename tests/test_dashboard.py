"""Exercise the installed dashboard flow with a real, headless browser and an isolated DB."""

import socket
import threading
import time
from contextlib import ExitStack
from datetime import UTC, datetime

import httpx
import pytest
import uvicorn
from stub_router import StubRouter

from roadstart import config
from roadstart.api import create_app
from roadstart.db import Database


class DashboardRouter(StubRouter):
    def chat(self, instruction, data, operation):
        if operation == "consolidate":
            return {"summary": "Works well for rendering examples."}
        if operation == "categorize":
            return {
                "tools": [
                    {"id": item["id"], "categories": ["Scripting", "Development"]}
                    for item in data["tools"]
                ]
            }
        answer = super().chat(instruction, data, operation)
        if operation == "recommend":
            for item in answer["ranking"]:
                item.update(
                    confidence=36, preference_effect="Respect headless preference"
                )
            answer.update(trial_id="cli:python", discovery_query="render checks")
        return answer


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "api_key", lambda: "")
    app = create_app(Database(tmp_path / "ui.sqlite"), DashboardRouter)
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    with ExitStack() as sockets:
        # Some Windows ephemeral ranges include ports blocked by Chromium.
        for _ in range(20):
            listener = sockets.enter_context(socket.socket())
            listener.bind(("127.0.0.1", 0))
            if listener.getsockname()[1] not in {
                1080,
                1719,
                1720,
                1723,
                2049,
                3659,
                4045,
                5060,
                5061,
                6000,
                6566,
                *range(6665, 6670),
                6697,
                10080,
            }:
                break
        else:
            pytest.fail("Could not assign an HTTP test port")
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    pytest.fail("Dashboard server did not start")
                time.sleep(0.02)
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(10)


def test_dashboard_session_id_with_slash(dashboard):
    httpx.post(
        dashboard + "/api/recommend",
        headers={"X-Roadstart": "1"},
        json={"session_id": "project/task", "query": "Review the layout"},
    ).raise_for_status()
    response = httpx.get(dashboard + "/api/sessions/project%2Ftask")
    response.raise_for_status()
    assert response.json()["id"] == "project/task"
    assert response.json()["recommendations"][0]["query"] == "Review the layout"


def test_dashboard_roundtrip_and_narrow_layout(dashboard):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 360, "height": 780})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def click(role, name):
                page.get_by_role(role, name=name, exact=True).click()

            page.goto(dashboard)
            click("link", "카탈로그")
            click("button", "CLI 등록")
            page.get_by_label("설치된 CLI 이름").fill("python")
            click("button", "등록")
            page.get_by_role("dialog").wait_for(state="hidden")
            httpx.post(
                dashboard + "/api/report-upgrade",
                headers={"X-Roadstart": "1"},
                json={
                    "tool_id": "cli:python",
                    "status": "checked",
                    "from_version": "3.11",
                    "latest_version": "3.14",
                    "source": "test",
                    "notes": "Fixture verification",
                },
            ).raise_for_status()
            click("button", "자동 분류")
            page.get_by_role("dialog").get_by_role("button", name="자동 분류").click()
            page.get_by_label("카테고리", exact=True).select_option(label="Scripting")
            page.get_by_label("사용 및 버전", exact=True).select_option(label="신규")
            page.locator("#catalog-rows [data-action=tool]").click()
            page.get_by_text("Development · Scripting", exact=True).wait_for()
            page.get_by_text("설치 버전", exact=True).wait_for()
            page.get_by_text("업그레이드 이력", exact=False).click()
            page.get_by_text("Fixture verification", exact=True).wait_for()
            page.get_by_text("설치 버전 3.11 · 최신 버전 3.14", exact=True).wait_for()
            page.keyboard.press("Escape")
            page.get_by_label("사용 및 버전").select_option(label="사용 기록 있음")
            page.get_by_text("0개 도구", exact=True).wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            click("link", "사용 경험")
            click("button", "의견 기록")
            page.get_by_label("적용 범위").select_option("preference")
            page.get_by_label("어떤 작업이었나요?").fill("browser QA")
            page.get_by_label("의견", exact=True).fill("Run 서울역 QA headless")
            page.get_by_label("사용자 원문 (선택)").fill("검증은 헤드리스로 실행")
            click("button", "기록")
            page.get_by_text("사용자 원문", exact=True).click()
            page.get_by_text("검증은 헤드리스로 실행", exact=True).wait_for()
            page.get_by_text("Run 서울역 QA headless", exact=True).wait_for()
            httpx.post(
                dashboard + "/api/evaluations",
                headers={"X-Roadstart": "1"},
                json={
                    "session_id": "prior",
                    "tool_id": "cli:python",
                    "context": "Local check",
                    "feedback": "Recorded observation",
                },
            ).raise_for_status()
            page.reload()
            page.get_by_text("이전 작업 기록", exact=False).click()
            page.locator("article.note").filter(
                has_text="Recorded observation"
            ).get_by_text("수정").click()
            page.get_by_label("다음 도구 선택 기준").fill("격리된 복사본에서만 사용")
            page.get_by_label("버그 가능성").fill("Version-dependent")
            click("button", "저장")
            page.get_by_text("버그 가능성 · Version-dependent").wait_for()
            page.get_by_text("격리된 복사본에서만 사용", exact=True).wait_for()
            page.get_by_text("관찰 원문", exact=True).click()
            page.locator("article.note details[open]").get_by_text(
                "Recorded observation", exact=True
            ).wait_for()
            click("link", "개요")
            page.get_by_role("textbox", name="작업 목적").fill("python으로 서울역 확인")
            with page.expect_response(dashboard + "/api/recommend") as pending:
                click("button", "추천받기")
            page.locator(".result").get_by_text("python", exact=True).wait_for()
            page.locator(".result-tool").click()
            page.get_by_role("dialog").get_by_text(
                "cli:python", exact=False
            ).first.wait_for()
            page.keyboard.press("Escape")
            assert "Run 서울역 QA headless" in page.locator(".result").inner_text()
            page.get_by_text("Respect headless preference", exact=False).wait_for()
            page.locator('.metric[href="#evaluations"]').click()
            search = page.locator("#history-search")
            search.fill("서울역 python")
            page.locator("#author").select_option("user")
            assert page.locator("article.note").count() == 1
            search.fill("not-a-real-tool")
            page.locator('[data-action="reset-history"]').click()
            assert search.input_value() == ""
            assert page.locator("#author").input_value() == ""
            click("link", "개요")
            page.get_by_text("미검증", exact=False).first.wait_for()
            page.get_by_label("검색 기준").select_option("vector")
            page.locator("[data-method=vector]").wait_for()
            page.get_by_text("전체 후보 및 근거", exact=False).click()
            page.locator(".candidate-details table").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            response = pending.value.json()
            httpx.post(
                dashboard + "/api/use",
                headers={"X-Roadstart": "1"},
                json={
                    "session_id": response["session_id"],
                    "task_id": response["task_id"],
                    "tool_id": "cli:python",
                    "outcome": "success",
                },
            ).raise_for_status()
            page.route(
                "**/api/recommend",
                lambda route: route.fulfill(
                    status=429,
                    json={"detail": "OpenRouter HTTP 429 · 요청 한도에 도달했습니다."},
                ),
            )
            click("button", "추천받기")
            page.get_by_role("alert").filter(has_text="HTTP 429").wait_for()
            assert page.locator(".result").count() == 0
            assert (
                page.get_by_role("textbox", name="작업 목적").input_value()
                == "python으로 서울역 확인"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            click("link", "세션")
            page.locator("#history-search").fill("unknown-session")
            assert page.locator("#history-list .row").count() == 0
            page.locator("#history-search").fill("서울역")
            page.get_by_role(
                "button", name="python으로 서울역 확인", exact=False
            ).click()
            page.get_by_role("heading", name="작업별 추천").wait_for()
            page.locator(".recorded").filter(has_text="cli:python").wait_for()
            page.get_by_label("검색 기준").select_option("keyword")
            page.locator("[data-method=keyword]").wait_for()
            page.keyboard.press("Escape")
            click("link", "통계")
            page.get_by_text("100%", exact=True).wait_for()
            page.locator(".preference-flow [data-id=explained]").click()
            page.locator("#history-list .task-row").wait_for()
            assert page.locator("#task-filter").input_value() == "explained"
            click("link", "통계")
            page.locator(".preference-flow").wait_for()
            assert page.locator(".bar-row").count() == 2
            page.locator(".use-report summary").click()
            page.locator(".use-report").get_by_text(
                response["task_id"], exact=False
            ).wait_for()
            page.locator(".use-report button").click()
            page.get_by_role("heading", name="작업별 추천").wait_for()
            assert not errors
        finally:
            browser.close()


def test_trial_confidence_and_discovery(dashboard):
    from playwright.sync_api import sync_playwright

    headers = {"X-Roadstart": "1"}
    httpx.post(
        dashboard + "/api/catalog/cli", headers=headers, json={"name": "python"}
    ).raise_for_status()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.goto(dashboard)
            page.get_by_label("언어", exact=True).select_option("en")

            def workspace(route):
                data = route.fetch().json()
                data["workspaces"] = ["E:/projects/Example"]
                route.fulfill(json=data)

            page.route("**/api/overview?insights=true", workspace)
            page.reload()
            page.get_by_label("Project for recommendations").select_option(
                label="Example"
            )
            page.get_by_label("Task", exact=True).fill("Render with python")
            recommend = page.get_by_role("button", name="Get recommendations")
            with page.expect_response(dashboard + "/api/recommend") as first:
                recommend.click()
            page.get_by_text("Suggested trial", exact=True).wait_for()
            assert "Unverified" in page.locator(".confidence").inner_text()
            assert "36%" not in page.locator(".confidence").inner_text()
            for i in range(3):
                httpx.post(
                    dashboard + "/api/evaluations",
                    headers=headers,
                    json={
                        "session_id": "test",
                        "task_id": f"render-{i}",
                        "tool_id": "cli:python",
                        "feedback": "Worked on the example",
                        "context": "Render the scene",
                    },
                ).raise_for_status()
            recommend.click()
            page.get_by_text("Consider external tools", exact=True).wait_for()
            page.get_by_text("render checks", exact=True).wait_for()
            assert page.get_by_text("Suggested trial", exact=True).count() == 0
            assert "36%" in page.locator(".confidence").inner_text()
            page.get_by_role("navigation").get_by_role(
                "link", name="Evaluations"
            ).click()
            page.locator("[data-action=review-notes]").click()
            page.locator("#review-form").get_by_text(
                "OpenRouter", exact=False
            ).wait_for()
            assert page.locator(".consolidated").count() == 0
            with page.expect_request(dashboard + "/api/consolidate") as summary:
                page.locator("#review-form .primary").click()
            assert summary.value.post_data_json == {"tool_id": "cli:python"}
            page.locator(".consolidated summary").click()
            page.get_by_text(
                "Works well for rendering examples.", exact=True
            ).wait_for()
            page.locator(".consolidated [data-action=tool]").click()
            page.get_by_role("dialog").get_by_text(
                "Source evaluations", exact=False
            ).click()
            assert page.locator(".tool-observation").count() == 3
            page.keyboard.press("Escape")
            page.get_by_text("Earlier task notes", exact=False).click()
            assert page.get_by_text("Worked on the example", exact=True).count() == 3
            page.get_by_role("button", name="Add feedback").click()
            page.get_by_label("Task context").fill("checks")
            page.get_by_label("Feedback", exact=True).fill("keep the setup")
            with page.expect_request(dashboard + "/api/evaluations") as req:
                page.get_by_role("button", name="Record", exact=True).click()
            sent = req.value.post_data_json
            assert sent["session_id"] == first.value.json()["session_id"]
            assert sent["project"] == "Example"
            assert sent["task_id"] == first.value.json()["task_id"]
            page.get_by_role("dialog").wait_for(state="hidden")
        finally:
            browser.close()


def test_language_persists_and_both_models_are_required(dashboard):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 760})
            page.set_default_timeout(4000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(dashboard)
            page.get_by_label("작업 목적").fill("서울 render")
            page.get_by_label("언어", exact=True).select_option("en")
            assert page.get_by_label("Task", exact=True).input_value() == "서울 render"
            page.reload()
            page.get_by_role("heading", name="Workspace", exact=True).wait_for()
            assert page.locator("html").get_attribute("lang") == "en"
            for name, heading in [
                ("Catalog", "Tool catalog"),
                ("Sessions", "Sessions"),
                ("Evaluations", "Evaluations"),
                ("Settings", "Settings"),
            ]:
                page.get_by_role("link", name=name, exact=True).click()
                page.get_by_role("heading", name=heading, exact=True).wait_for()
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
            field = page.get_by_label("Embedding model (required)")
            field.fill("  ")
            assert not field.evaluate("el => el.checkValidity()")
            page.get_by_label("Language", exact=True).select_option("ko")
            page.get_by_role("button", name="설정 저장").wait_for()
            assert not errors
        finally:
            browser.close()


def test_recorded_usage_chart_and_adoption_denominator(dashboard):
    from playwright.sync_api import sync_playwright

    now = datetime.now(UTC)
    snapshot = {
        "uses": 5,
        "trials": 1,
        "recommended_tasks": 10,
        "tracked_tasks": 4,
        "adopted_tasks": 3,
        "adoption_rate": 0.75,
        "daily": [{"date": now.date().isoformat(), "uses": 5}],
        "categories": [
            {"category": "Code <test>", "uses": 5},
            {"category": "Search", "uses": 2},
        ],
        "tools": [
            {
                "tool_id": "cli:rg",
                "name": "rg",
                "kind": "cli",
                "uses": 5,
                "success": 3,
                "partial": 1,
                "failure": 0,
                "unknown": 1,
            }
        ],
        "recent": [
            {
                "tool_id": "cli:rg",
                "project": "Test",
                "session_id": "ui",
                "task_id": "find-tags",
                "updated": now.isoformat(),
                "trial": True,
                "recommended": True,
                "outcome": "success",
                "notes": "a <script> tag",
            }
        ],
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 760})
            page.set_default_timeout(5000)
            page.route("**/api/stats", lambda route: route.fulfill(json=snapshot))
            page.goto(dashboard + "/#analytics")
            page.get_by_text("75%", exact=True).wait_for()
            page.get_by_text("Code <test>", exact=True).wait_for()
            assert page.locator(".day").count() == 14
            assert page.locator(".day").last.inner_text() == "5"
            assert page.locator(".metrics tbody").inner_text().split()[-5:] == [
                "5",
                "3",
                "1",
                "0",
                "1",
            ]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_label("언어", exact=True).select_option("en")
            page.get_by_text("Adoption rate", exact=True).wait_for()
            page.get_by_text("Adopted", exact=False).wait_for()
            page.locator(".use-report summary").click()
            page.get_by_text("a <script> tag", exact=True).wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            snapshot.update(
                uses=0, trials=0, tracked_tasks=0, adopted_tasks=0, adoption_rate=None
            )
            page.reload()
            page.get_by_text("No uses recorded yet.", exact=True).wait_for()
            assert "—" in page.locator(".usage-stats").inner_text()
        finally:
            browser.close()


def test_task_drilldown_and_catalog_guide(dashboard):
    from playwright.sync_api import sync_playwright

    def submit(endpoint, **payload):
        return (
            httpx.post(
                dashboard + "/api/" + endpoint,
                headers={"X-Roadstart": "1"},
                json=payload,
            )
            .raise_for_status()
            .json()
        )

    submit("catalog/cli", name="python")
    submit("categorize")
    common = {"session_id": "history/1", "project": "Demo"}
    submit("recommend", **common, task_id="earlier", query="Render <python> examples")
    submit("recommend", **common, task_id="later", query="Next python request")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": 320, "height": 724}, has_touch=True
            )
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(dashboard)
            page.locator(".from-task").wait_for()
            assert page.locator(".from-task").count() == 1
            page.locator(".recent [data-task=earlier]").tap()
            assert (
                "Render <python>"
                in page.locator(".session-decision[open] > summary").inner_text()
            )
            page.keyboard.press("Escape")
            submit(
                "use",
                **common,
                task_id="earlier",
                tool_id="cli:python",
                trial=True,
                outcome="partial",
                notes="Skipped <asset>",
            )
            page.reload()
            page.locator(".recent [data-task=earlier]").filter(
                has_text="부분 성공"
            ).wait_for()
            assert not page.locator(".from-task").count()
            page.locator(".recent a").click()
            page.locator("#history-search").fill("earlier python")
            page.locator("#task-filter").select_option("trialUses")
            assert page.locator(".task-row").count() == 1
            page.locator(".task-row").press("Enter")
            page.locator(".session-decision[open] .recorded").get_by_text(
                "Skipped <asset>", exact=True
            ).wait_for()
            assert not page.locator("asset").count()
            page.keyboard.press("Escape")

            def many_uses(route):
                body = route.fetch().json()
                task = next(
                    item
                    for item in body["recommendations"]
                    if item["task_id"] == "earlier"
                )
                task["uses"].extend(
                    {
                        "tool_id": f"cli:helper-{i}",
                        "outcome": "success",
                        "recommended": False,
                    }
                    for i in range(4)
                )
                route.fulfill(json=body)

            page.route("**/api/sessions/**", many_uses)
            page.locator(".task-row").tap()
            summary = page.locator(".session-decision[open] .use-outcomes")
            summary.get_by_text("성공 4건", exact=False).wait_for()
            assert not summary.get_by_text("cli:helper-3", exact=True).is_visible()
            summary.locator("summary").tap()
            summary.get_by_text("cli:helper-3", exact=True).wait_for()
            page.keyboard.press("Escape")
            page.locator("#nav [data-page=catalog]").click()
            page.locator(".category-browser summary").click()
            page.locator(".category-cells button").filter(has_text="Scripting").tap()
            assert page.locator("#category").input_value() == "+Scripting"
            page.locator("[data-action=upgrade-guide]").click()
            assert (
                "roadstart upgrade --all" in page.locator("#plan-request").input_value()
            )
            assert httpx.get(dashboard + "/api/upgrades").json() == []
            page.keyboard.press("Escape")
            assert not errors
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        finally:
            browser.close()
