"""Exercise the installed dashboard flow with a real, headless browser and an isolated DB."""

import socket
import threading
import time

import httpx
import pytest
import uvicorn
from stub_router import StubRouter

from roadstart import config
from roadstart.api import create_app
from roadstart.db import Database


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "api_key", lambda: "")
    app = create_app(Database(tmp_path / "ui.sqlite"), StubRouter)
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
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
            click("link", "사용 경험")
            click("button", "의견 기록")
            page.get_by_label("적용 범위").select_option("preference")
            page.get_by_label("어떤 작업이었나요?").fill("브라우저 검증")
            page.get_by_label("의견", exact=True).fill("검증은 headless로 실행")
            click("button", "기록")
            page.get_by_text("검증은 headless로 실행", exact=True).wait_for()
            httpx.post(
                dashboard + "/api/evaluations",
                headers={"X-Roadstart": "1"},
                json={
                    "session_id": "prior",
                    "tool_id": "cli:python",
                    "context": "로컬 점검",
                    "feedback": "저장된 관찰",
                },
            ).raise_for_status()
            page.reload()
            page.get_by_text("이전 작업 기록", exact=False).click()
            page.locator("article.note").filter(has_text="저장된 관찰").get_by_text(
                "수정"
            ).click()
            page.get_by_label("다음 도구 선택 기준").fill("재사용할 선택 근거")
            click("button", "저장")
            page.get_by_text("재사용할 선택 근거", exact=True).wait_for()
            page.get_by_text("관찰 원문", exact=True).click()
            page.locator("article.note details[open]").get_by_text(
                "저장된 관찰", exact=True
            ).wait_for()
            click("link", "개요")
            page.get_by_role("textbox", name="작업 목적").fill(
                "python으로 브라우저 검증"
            )
            click("button", "추천받기")
            page.locator(".result").get_by_text("python", exact=True).wait_for()
            assert "검증은 headless로 실행" in page.locator(".result").inner_text()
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
                == "python으로 브라우저 검증"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            click("link", "세션")
            page.get_by_role(
                "button", name="python으로 브라우저 검증", exact=False
            ).click()
            page.get_by_role("heading", name="작업별 추천").wait_for()
            page.keyboard.press("Escape")
            assert not errors
        finally:
            browser.close()
