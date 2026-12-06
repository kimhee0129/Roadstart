"""Read skill headers from an installed, version-matched Codex plugin package."""

import json
import os
import re
import tomllib
from functools import cached_property
from pathlib import Path

import yaml


class PluginSkills:
    def __init__(self):
        self.home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
        self.cache = self.home / "plugins" / "cache"

    @cached_property
    def disabled(self):
        config = self.home / "config.toml"
        if not config.exists():
            return set()
        data = tomllib.loads(config.read_text(encoding="utf-8-sig"))
        return {
            Path(s["path"]).resolve()
            for s in data.get("skills", {}).get("config", [])
            if s.get("enabled") is False and s.get("path")
        }

    def read(self, market, plugin):
        version = plugin.get("localVersion")
        if not version:
            return None
        package = (self.cache / market / plugin["name"] / version).resolve()
        if not package.is_relative_to(self.cache.resolve()):
            return None
        for manifest in (
            package / "plugin.json",
            package / ".codex-plugin" / "plugin.json",
        ):
            if manifest.is_file():
                break
        else:
            return None
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        data = data.get("extensions", {}).get("com.openai", data)
        locations = data.get("skills", "./skills")
        locations = [locations] if isinstance(locations, str) else locations
        if not isinstance(locations, list):
            return None
        skills = []
        for loc in locations:
            directory = (package / loc).resolve()
            if not directory.is_relative_to(package):
                continue
            files = (
                [directory] if directory.is_file() else directory.glob("**/SKILL.md")
            )
            for file in files:
                if file.resolve() in self.disabled or not file.resolve().is_relative_to(
                    package
                ):
                    continue
                text = file.read_text(encoding="utf-8-sig")
                header = re.match(r"\A---[ \t]*\n(.*?)\n---(?:\n|$)", text, re.DOTALL)
                if not header:
                    continue
                metadata = yaml.safe_load(header[1])
                if isinstance(metadata, dict) and isinstance(metadata.get("name"), str):
                    skills.append(
                        {
                            "name": metadata["name"],
                            "description": str(metadata.get("description", "")),
                            "path": str(file),
                        }
                    )
        servers = data.get("mcpServers", {})
        return {
            "skills": skills,
            "mcpServers": list(servers) if isinstance(servers, dict) else [],
        }
