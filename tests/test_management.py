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
        {"id": "skill:sprite", "categories": []},
        {"id": "skill:sprite", "categories": [None]},
        {"id": "mcp:other", "categories": ["Unexpected"]},
        {"id": "mcp:art", "categories": ["Duplicate"]},
    ],
)
def test_bad_batch_preserves_taxonomy(database, invalid):
    router = Model()
    management.categorize(database, router)
    before = database.rows("SELECT * FROM tool_categories")
    router.chat = lambda *_: {
        "tools": [{"id": "mcp:art", "categories": ["New"]}, invalid]
    }
    with pytest.raises(ProviderError):
        management.categorize(database, router, force=True)
    assert database.rows("SELECT * FROM tool_categories") == before
    router.key = ""
    with pytest.raises(ProviderError, match="key"):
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
