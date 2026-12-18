"""Task labels depend on the requested outcome, never on a selected tool."""

import copy

import pytest
from stub_router import StubRouter
from test_roadstart import client, seed
from test_tasks import call

from roadstart import workflows
from roadstart.db import Database


@pytest.mark.parametrize(
    ("request_text", "key", "stage"),
    [
        ("Find where the deployment workflow sets the Node version.", "coding", "read"),
        ("Reduce API response latency", "coding", "implement"),
        ("코드의 응답 시간을 줄여줘", "coding", "implement"),
        ("Capture transferable lessons from the project", "planning", "document"),
        ("Show the latest in-game screenshot", "design", "create"),
        ("게임 화면 캡처해줘", "design", "create"),
        ("Fix the network connection", "operations", "maintain"),
        ("기존 이동 코드에서 충돌을 처리하는 함수 찾아줘", "coding", "read"),
        (
            "Implement the inventory feature, then verify in play mode",
            "coding",
            "implement",
        ),
        ("대시보드 검색 기능 추가해줘", "coding", "implement"),
        ("Fix a bug in the movement code", "coding", "debug"),
        ("로그인 시 발생하는 API 오류 원인 조사", "coding", "debug"),
        ("Review this pull request and report regressions.", "coding", "verify"),
        ("이동 코드 리뷰 부탁해", "coding", "verify"),
        ("Brainstorm gameplay ideas without changing code", "planning", "research"),
        ("경쟁사 기능과 가격 비교", "planning", "research"),
        ("Plan the inventory feature", "planning", "design"),
        ("Review the product roadmap and prioritize milestones", "planning", "design"),
        ("게임 기획안 작성해줘. 코드는 그대로 둬", "planning", "design"),
        ("게임 기획 검토해줘", "planning", "design"),
        ("Write the project README for first-time users", "planning", "document"),
        ("사용자 가이드 문서 작성", "planning", "document"),
        ("Compare visual references for the shop UI", "design", "explore"),
        ("상점 UI를 위한 아이콘 그려줘", "design", "create"),
        ("Locate the existing inventory design.", "design", "explore"),
        (
            "Refine the existing full-screen pixel-art shop interface. Verify in game.",
            "design",
            "refine",
        ),
        ("상점 UI 레이아웃 수정해줘", "design", "refine"),
        ("Transcribe the lecture recordings", "media", "prepare"),
        ("Compose background music for the game", "media", "produce"),
        ("강의 영상 편집하고 자막 넣어줘", "media", "edit"),
        ("Collect monthly usage records", "data", "collect"),
        ("쌓인 추천결과 확인", "data", "analyze"),
        ("Plot the revenue trends for each region", "data", "report"),
        ("Configure a development environment", "operations", "setup"),
        ("테스트 서버에 배포해줘", "operations", "release"),
        ("Upgrade dependencies for the workspace", "operations", "maintain"),
    ],
)
def test_local_intent(request_text, key, stage):
    trace = {"candidates": [{"name": "video editor", "id": "mcp:debug"}]}
    before = copy.deepcopy(trace)
    assert workflows.classify(request_text, trace) == {
        "key": key,
        "stage": stage,
        "origin": "local",
    }
    assert trace == before
    assert workflows.valid(key, stage)


@pytest.mark.parametrize(
    ("goal", "expected"),
    [
        ("Research and report feasible ways to animate a logo", "planning/research"),
        (
            "Determine whether the installed controller supports Bluetooth",
            "planning/research",
        ),
        ("Compare two remote streaming options", "planning/research"),
        ("Plan a lettering animation", "planning/design"),
        ("Assess how much of the shop is implemented", "planning/design"),
        ("Determine the full scope of an artwork renewal", "planning/design"),
        ("Organize the visual assets into a production checklist", "planning/document"),
        ("Rewrite published blog posts", "planning/document"),
        ("Produce a screenshot of gameplay and verify the build", "design/create"),
        ("Capture an in-game screenshot. Verify the controls.", "design/create"),
        ("Generate three in-game screenshots", "design/create"),
        ("Create pixel art using references", "design/create"),
        ("Create storefront signs", "design/create"),
        ("Draft visual UI for a new character", "design/create"),
        ("Restore the original street art", "design/refine"),
        ("Refine the pixel-art", "design/refine"),
        ("Revise the existing shop design", "design/refine"),
        ("Capture an animation as a video", "media/produce"),
        ("Create and verify a video", "media/produce"),
        ("Prepare a playable upload package", "operations/release"),
        (
            "Review the working tree of a game project and commit changes",
            "operations/maintain",
        ),
        ("Remove a temporary branch and worktree", "operations/maintain"),
        ("Fix the server connection", "operations/maintain"),
        ("Clean unused processes", "operations/maintain"),
    ],
)
def test_primary_goal_before_incidental_checks(goal, expected):
    result = workflows.classify(goal)
    assert result["origin"] == "local"
    assert (result["key"], result["stage"]) == tuple(expected.split("/"))


@pytest.mark.parametrize(
    "text",
    [
        "",
        None,
        "계속 진행",
        "확인",
        "test",
        "build",
        "Use Python and Playwright",
        "mcp:debug",
        "https://example.org/implement",
        "Do not deploy the app.",
    ],
)
def test_unclear_goals_do_not_inherit_tool_names(text):
    assert workflows.classify(text) == {
        "key": "other",
        "stage": "other",
        "origin": "unknown",
    }


@pytest.mark.parametrize(
    ("key", "stage"),
    [
        ("coding", "design"),
        ("planning", "read"),
        ("other", "edit"),
        ("bogus", "other"),
        ({}, "edit"),
        ("coding", ["verify"]),
        (None, None),
    ],
)
def test_invalid_pairs_fall_back_together(key, stage):
    assert not workflows.valid(key, stage)
    query = "Refactor the request handler"
    fallback = {"key": "coding", "stage": "implement", "origin": "local"}
    assert workflows.from_answer(query, {"workflow": key, "stage": stage}) == fallback
    assert (
        workflows.classify(
            query, {"workflow": {"key": key, "stage": stage, "origin": "model"}}
        )
        == fallback
    )


def test_classification_shares_the_existing_ranking_call(tmp_path):
    calls = []

    class Once(StubRouter):
        def chat(self, instruction, data, operation):
            calls.append(operation)
            for key, stages in workflows.STAGES.items():
                assert f"{key}: {', '.join(stages)}" in instruction
            result = super().chat(instruction, data, operation)
            result.update(workflow="planning", stage="research")
            return result

    db = Database(tmp_path / "workflows.db")
    seed(db, "probe")
    expected = {"key": "planning", "stage": "research", "origin": "model"}
    with client(db, Once) as api:
        result = call(api, "recommend", "probe", "--session", "sample", "--task", "one")
        assert result["trace"]["workflow"] == expected
        assert result["ranking"][0]["id"] == "mcp:probe"
        trace = call(api, "session", "sample")["recommendations"][0]["trace"]
        assert workflows.classify("Deploy the app", trace) == expected
    assert calls == ["recommend"]


def test_empty_catalog_and_old_model_reply_still_work(tmp_path):
    db = Database(tmp_path / "fallback.db")
    with client(db) as api:
        result = call(api, "recommend", "코드 리뷰", "--session", "sample")
        assert result["trace"]["workflow"]["stage"] == "verify"
        seed(db, "probe")
        result = call(api, "recommend", "Fix the probe crash", "--session", "sample")
        assert result["ranking"][0]["id"] == "mcp:probe"
        assert result["trace"]["workflow"] == {
            "key": "coding",
            "stage": "debug",
            "origin": "local",
        }
