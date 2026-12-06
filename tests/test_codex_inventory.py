import json

from roadstart import codex
from roadstart.plugin_skills import PluginSkills


def test_installed_package_respects_version_and_disabled_skills(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    package = tmp_path / "plugins" / "cache" / "test-market" / "design" / "1.0"
    root = package / "skills"
    manifest = package / ".codex-plugin" / "plugin.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"name": "design", "skills": "./skills"}))
    for name in ("review", "disabled"):
        file = root / name / "SKILL.md"
        file.parent.mkdir(parents=True)
        file.write_text(
            f"---\nname: {name}\ndescription: |\n  Review design.\n---\nBody",
            encoding="utf8",
        )
    disabled = (root / "disabled" / "SKILL.md").as_posix()
    (tmp_path / "config.toml").write_text(
        f'[[skills.config]]\npath = "{disabled}"\nenabled = false'
    )
    installed = {
        "name": "design",
        "id": "design@test-market",
        "installed": True,
        "enabled": True,
        "localVersion": "1.0",
    }

    def call(method, params):
        assert method == "plugin/list"
        return {
            "marketplaces": [
                {
                    "name": "test-market",
                    "path": None,
                    "plugins": [
                        installed,
                        {**installed, "name": "unused", "enabled": False},
                    ],
                }
            ]
        }

    items, notes = codex.plugins(call, ".", set(), set())
    assert not notes
    assert [tool["id"] for tool in items] == [
        "skill:design@test-market/design:review",
        "plugin:design@test-market",
    ]
    assert (
        PluginSkills().read("test-market", {**installed, "localVersion": "2.0"}) is None
    )


def test_paged_mcp_keeps_function_schema():
    def call(method, params):
        assert method == "mcpServerStatus/list"
        if params["cursor"] is None:
            return {
                "data": [
                    {
                        "name": "one",
                        "tools": {
                            "find": {
                                "name": "find",
                                "description": "search",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {"q": {"type": "string"}},
                                },
                            }
                        },
                    }
                ],
                "nextCursor": "next",
            }
        assert params["cursor"] == "next"
        return {
            "data": [{"name": "two", "tools": {}, "toolsError": "offline"}],
            "nextCursor": None,
        }

    rows, notes = codex.servers(call, ".", set(), set())
    assert (
        rows[0]["native"]["functions"][0]["inputSchema"]["properties"]["q"]["type"]
        == "string"
    )
    assert rows[1]["native"]["incomplete"] and len(notes) == 1
