"""Catalog enrichment uses a local database and deterministic model responses."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from roadstart import catalog, codex, management
from roadstart.db import Database, now
from roadstart.router import ProviderError


@pytest.fixture
def database(tmp_path):
    database = Database(tmp_path / "catalog.sqlite3")
    with database.connect() as db:
        management.initialize(db)
        catalog.put(
            db, codex.item("mcp", "art", "Art", "Draw", {"version": "2"}), now()
        )
        catalog.put(
            db,
            codex.item("skill", "sprite", "Sprite", "Animate", {"path": "private"}),
            now(),
        )
    return database


class Model:
    key = "test"

    def __init__(self):
        self.requests = []

    def chat(self, instruction, data, operation):
        assert operation == "categorize"
        assert "private" not in json.dumps(data)
        assert [t["id"] for t in data["tools"]] == [
            f"t{i}" for i in range(1, len(data["tools"]) + 1)
        ]
        self.requests.append(data)
        return {
            "tools": [
                {"id": t["id"], "categories": ["Game art", "game ART", "픽셀 아트"]}
                for t in data["tools"]
            ]
        }


def test_incremental_taxonomy(database):
    router = Model()
    assert management.categorize(database, router, limit=1) == {
        "categorized": 1,
        "unchanged": 0,
        "remaining": 1,
        "categories": ["Game art", "픽셀 아트"],
    }
    assert management.categorize(database, router)["categorized"] == 1
    assert router.requests[1]["categories"] == ["Game art", "픽셀 아트"]
    assert management.categorize(database, router)["unchanged"] == 2
    assert len(router.requests) == 2
    with database.connect() as db:
        catalog.put(
            db, codex.item("mcp", "art", "Art", "Draw", {"version": "3"}), now()
        )
        assert management.metadata(db)["mcp:art"]["categories"] == [
            "Game art",
            "픽셀 아트",
        ]
        catalog.put(db, codex.item("mcp", "art", "Art", "Render", {}), now())
        assert management.metadata(db)["mcp:art"]["categories"] == []
        catalog.remove(db, "skill:sprite")
        assert not db.execute("SELECT * FROM tool_categories").fetchall()
    assert (
        management.categorize(database, router, tool_id="mcp:art")["categorized"] == 1
    )
    with pytest.raises(KeyError):
        management.categorize(database, router, tool_id="skill:sprite")


@pytest.mark.parametrize(
    "invalid",
    [
        {"id": "t2", "categories": []},
        {"id": "t2", "categories": [None]},
        {"id": "mcp:art", "categories": ["Unexpected"]},
        {"id": "t1", "categories": ["Duplicate"]},
    ],
)
def test_bad_batch_preserves_taxonomy(database, invalid):
    router = Model()
    management.categorize(database, router)
    before = database.rows("SELECT * FROM tool_categories")
    router.chat = lambda *_: {"tools": [{"id": "t1", "categories": ["New"]}, invalid]}
    with pytest.raises(ProviderError):
        management.categorize(database, router, force=True)
    assert database.rows("SELECT * FROM tool_categories") == before
    router.key = ""
    with pytest.raises(ProviderError, match="OpenRouter API"):
        management.categorize(database, router, force=True)


def test_catalog_change_during_request(database):
    class ModelWithRefresh(Model):
        def chat(self, *args):
            with database.connect() as db:
                catalog.remove(db, "mcp:art")
            return super().chat(*args)

    result = management.categorize(database, ModelWithRefresh())
    assert result["categorized"] == 1
    assert not database.rows("SELECT * FROM tool_categories WHERE tool_id='mcp:art'")


def test_count_rechecks_earlier_batches_after_sync(database, monkeypatch):
    monkeypatch.setattr(management, "CATEGORY_BATCH", 1)

    class SyncBetweenBatches(Model):
        def chat(self, *args):
            if self.requests:
                with database.connect() as db:
                    catalog.put(
                        db, codex.item("mcp", "art", "Art", "Revised tools", {}), now()
                    )
            return super().chat(*args)

    result = management.categorize(database, SyncBetweenBatches())
    assert result["categorized"] == 1
    assert result["remaining"] == 1
    assert management.categorize(database, Model())["remaining"] == 0
    assert (
        management.categorize(database, Model(), force=True, limit=1)["remaining"] == 1
    )


def test_mcp_reordering_keeps_existing_categories_and_embedding_text(database):
    functions = [
        {"name": name, "description": "Action " + name, "inputSchema": {}}
        for name in ("draw", "animate")
    ]

    def refresh(entries, version, stamp):
        with database.connect() as db:
            catalog.put(
                db,
                codex.item(
                    "mcp",
                    "art",
                    "Art",
                    "Draw",
                    {"functions": entries, "version": version},
                ),
                stamp,
            )
            row = db.execute("SELECT * FROM tools WHERE id='mcp:art'").fetchone()
            return row, management.metadata(db)["mcp:art"]

    original, _ = refresh(functions, "1", "initial")
    management.categorize(database, Model())
    renewed, info = refresh(functions[::-1], "1", "second")
    assert renewed["updated"] == "initial"
    assert info["categories"]
    upgraded, info = refresh(functions[::-1], "2", "upgrade")
    assert info["installed_version"] == "2"
    assert info["categories"]
    assert upgraded["search_text"] == original["search_text"]
    changed, info = refresh(
        functions + [{"name": "render", "description": "Render animation"}],
        "2",
        "extra",
    )
    assert "render" in changed["search_text"]
    assert not info["categories"]


def test_codex_discovery_routes_and_encodes_untrusted_terms():
    plan = management.discover("  image  processing&sort=test  ")
    assert plan["delegate"] == "codex"
    sources = {entry["kind"]: entry for entry in plan["sources"]}
    assert set(sources) == {"cli", "mcp", "skill", "plugin"}
    parsed = urlsplit(sources["cli"]["url"])
    assert parsed.hostname == "github.com"
    assert parse_qs(parsed.query) == {
        "q": ["image processing&sort=test cli archived:false"],
        "type": ["repositories"],
    }
    assert sources["skill"]["url"] == "https://skills.sh/"
    assert sources["plugin"]["name"] == "Codex Plugin Marketplace"
    for term in ("ab", "two words"):
        assert management.discover(term, "mcp")["sources"][0]["url"] == (
            "https://registry.modelcontextprotocol.io/"
        )
    mcp = management.discover("figma", "mcp")["sources"]
    assert len(mcp) == 1
    assert parse_qs(urlsplit(mcp[0]["url"]).query)["search"] == ["figma"]
    with pytest.raises(ValueError):
        management.discover("   ")
    with pytest.raises(ValueError):
        management.discover("hello", "other")


def test_upgrade_inventory_is_read_only_and_groups_plugin_skills(database):
    with database.connect() as db:
        for item in (
            codex.item("cli", "code", "code", "Editor", {"executable": "code.exe"}),
            codex.item(
                "plugin",
                "paint",
                "paint",
                "Art",
                {"marketplace": "Curated", "version": "2.1"},
            ),
            codex.item(
                "skill",
                "paint/red",
                "red",
                "Red",
                {"scope": "plugin", "pluginId": "paint"},
            ),
        ):
            catalog.put(db, item, now())
    plan = management.upgrade_plan(database)
    assert plan["delegate"] == "codex" and plan["requires_approval"]
    rows = {row["id"]: row for row in plan["tools"]}
    assert {row["kind"] for row in rows.values()} == {"skill", "cli", "mcp", "plugin"}
    assert rows["skill:paint/red"]["managed_by"] == "plugin:paint"
    assert rows["skill:paint/red"]["installed_version"] == "2.1"
    assert rows["plugin:paint"]["install_source"] == "Curated"
    assert rows["cli:code"]["install_path"] == "code.exe"
    assert rows["cli:code"]["installed_version"] is None
    assert not management.upgrades(database)
    assert len(management.upgrade_plan(database, kind="skill")["tools"]) == 2
    with pytest.raises(ValueError):
        management.record_upgrade(
            database, tool_id="skill:paint/red", status="checked", latest_version="3"
        )
    management.record_upgrade(
        database, tool_id="plugin:paint", status="checked", latest_version="3"
    )
    rows = management.upgrade_plan(database, tool_id="skill:paint/red")["tools"]
    assert len(rows) == 1 and rows[0]["latest_version"] == "3"


def test_only_verified_updates_override_native_version(database):
    def record(status, **kw):
        return management.record_upgrade(
            database, tool_id="mcp:art", status=status, **kw
        )

    def snapshot():
        with database.connect() as db:
            return management.metadata(db)["mcp:art"]

    assert snapshot()["installed_version"] == "2"
    with pytest.raises(KeyError):
        management.record_upgrade(database, tool_id="cli:missing", status="skipped")
    with pytest.raises(ValueError):
        record("checked", from_version="unknown")
    with pytest.raises(ValueError):
        record("verified", to_version="3", notes="   ")
    with pytest.raises(ValueError):
        record("verified", to_version="Unknown", notes="Could not determine version")
    assert not management.upgrades(database)
    check = record("checked", latest_version="3", source="Local package manager")
    record("failed", to_version="3", notes="Test failed")
    record("skipped", to_version="3")
    assert snapshot()["installed_version"] == "2"
    assert snapshot()["latest_version"] == "3"
    event = record(
        "verified", from_version="2", to_version="3", notes="Passed smoke test"
    )
    assert snapshot()["installed_version"] == "3"
    assert snapshot()["latest_version"] == "3"
    assert snapshot()["install_source"] == "Local package manager"
    assert snapshot()["version_checked_at"] == check["created"]
    with database.connect() as db:
        catalog.put(
            db, codex.item("mcp", "art", "Art", "Draw", {"version": "4"}), now()
        )
    assert snapshot()["installed_version"] == "4"
    with database.connect() as db:
        catalog.remove(db, "mcp:art")
        catalog.put(db, codex.item("mcp", "art", "Art", "Draw", {}), now())
    assert snapshot()["installed_version"] is None
    assert snapshot()["latest_version"] is None
    events = management.upgrades(database, "mcp:art")
    assert [e["status"] for e in events] == ["verified", "skipped", "failed", "checked"]
    assert events[0] == event
    assert management.upgrades(database, "skill:sprite") == []


def test_rollback_does_not_resurrect_stale_install_report(database):
    management.record_upgrade(
        database,
        tool_id="mcp:art",
        status="verified",
        to_version="3",
        notes="Passed smoke test",
    )
    with database.connect() as db:
        assert management.metadata(db)["mcp:art"]["installed_version"] == "3"
        for version in ("3", "2"):
            catalog.put(
                db, codex.item("mcp", "art", "Art", "Draw", {"version": version}), now()
            )
            assert management.metadata(db)["mcp:art"]["installed_version"] == version


def test_different_cli_binary_keeps_history_but_resets_installation(database):
    def register(executable):
        tool = codex.item("cli", "editor", "Editor", "Edit", {"executable": executable})
        with database.connect() as db:
            catalog.put(db, {**tool, "source": "manual"}, now())
            return management.metadata(db)["cli:editor"]

    register("C:/tools/editor.exe")
    check = management.record_upgrade(
        database,
        tool_id="cli:editor",
        status="checked",
        from_version="1",
        latest_version="2",
        source="Windows package manager",
    )
    assert register("C:/TOOLS/editor.exe")["installed_version"] == "1"
    changed = register("D:/portable/editor.exe")
    assert changed["installed_version"] is None
    assert changed["latest_version"] is None
    assert changed["version_checked_at"] is None
    assert changed["install_source"] == "manual"
    assert management.upgrades(database, "cli:editor") == [check]


def test_only_explicit_latest_check_updates_upstream_timestamp(database, monkeypatch):
    timestamps = iter(
        ["local", "first check", "local recheck", "compatible", "upgrade", "new check"]
    )
    monkeypatch.setattr(management, "now", lambda: next(timestamps))

    def report(status, **kwargs):
        management.record_upgrade(database, tool_id="mcp:art", status=status, **kwargs)
        with database.connect() as db:
            info = management.metadata(db)["mcp:art"]
        return (
            info["installed_version"],
            info["latest_version"],
            info["version_checked_at"],
        )

    assert report("checked", from_version="2") == ("2", None, None)
    assert report("checked", latest_version="4") == ("2", "4", "first check")
    assert report("checked", from_version="2") == ("2", "4", "first check")
    assert report("verified", to_version="3", notes="Compatible") == (
        "3",
        "4",
        "first check",
    )
    assert report("verified", to_version="4", notes="Verified") == (
        "4",
        "4",
        "first check",
    )
    assert report("checked", latest_version="5") == ("4", "5", "new check")
