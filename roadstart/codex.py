"""Read inventory from the installed Codex app-server protocol over stdio."""

import itertools
import json
import os
import queue
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import yaml

from . import __version__
from .messages import tr
from .plugin_skills import PluginSkills
from .skill_scope import repository_skill_id, skill_root


class CodexError(RuntimeError):
    pass


@contextmanager
def connection():
    binary = (
        os.getenv("ROADSTART_CODEX")
        or os.getenv("CODEX_APP_RUNTIME_CLI_PATH")
        or shutil.which("codex.exe")
        or shutil.which("codex")
    )
    if not binary:
        raise CodexError(
            tr(
                "Codex 실행 파일을 찾을 수 없습니다.",
                "Could not find the Codex executable.",
            )
        )
    proc = subprocess.Popen(
        [binary, "app-server", "--listen", "stdio://"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    messages = queue.Queue()

    def read():
        try:
            for line in proc.stdout:
                try:
                    messages.put(json.loads(line))
                except ValueError:
                    continue
        finally:
            messages.put(None)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    numbers = itertools.count(1)

    def send(message):
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()

    def call(method, params):
        ident = next(numbers)
        send({"method": method, "id": ident, "params": params})
        deadline = time.monotonic() + 100
        while True:
            try:
                msg = messages.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise CodexError(
                    tr(
                        f"Codex {method} 응답 시간이 초과됐습니다.",
                        f"Codex timed out during {method}.",
                    )
                ) from None
            if msg is None:
                raise CodexError(
                    tr(
                        f"Codex가 {method} 처리 중 종료됐습니다.",
                        f"Codex exited during {method}.",
                    )
                )
            if "method" in msg:
                if "id" in msg:
                    send(
                        {
                            "id": msg["id"],
                            "error": {"code": -32601, "message": "Unsupported request"},
                        }
                    )
                continue
            if msg.get("id") == ident:
                if "error" in msg:
                    raise CodexError(
                        f"Codex {method}: {msg['error'].get('message', '조회 실패')}"
                    )
                return msg["result"]

    try:
        call(
            "initialize",
            {
                "clientInfo": {"name": "roadstart", "version": __version__},
                "capabilities": {"experimentalApi": True},
            },
        )
        send({"method": "initialized"})
        yield call
    finally:
        proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        reader.join(timeout=2)
        proc.stdout.close()


def item(kind, ident, name, description, native):
    return {
        "id": f"{kind}:{ident}",
        "kind": kind,
        "name": name,
        "description": description or name,
        "source": "Codex",
        "native": native,
    }


def inventory(cwd):
    groups, warnings = {}, []
    # Keep just the unavailable source on partial refreshes. Other sources can
    # still authoritatively remove tools that are no longer registered.
    keep_prefixes, keep_paths = set(), set()
    with connection() as call:
        for kind, loader in (("skill", skills), ("plugin", plugins), ("mcp", servers)):
            try:
                items, notes = loader(
                    call, str(Path(cwd).resolve()), keep_prefixes, keep_paths
                )
                for tool in items:
                    groups.setdefault(tool["kind"], {}).setdefault(tool["id"], tool)
                groups.setdefault(kind, {})
                warnings.extend(notes)
            except (CodexError, KeyError, TypeError, OSError) as exc:
                keep_prefixes.add(kind + ":")
                if kind == "plugin":
                    keep_prefixes.add("skill:")
                warnings.append(f"{kind}: {exc}")
    return (
        {kind: list(rows.values()) for kind, rows in groups.items()},
        warnings,
        tuple(keep_prefixes),
        keep_paths,
    )


def skills(call, cwd, keep_prefixes, keep_paths):
    entries = call("skills/list", {"cwds": [cwd], "forceReload": True})["data"]
    if not entries:
        raise CodexError(
            tr("스킬 목록을 읽지 못했습니다.", "Could not read the skill list.")
        )
    result, notes = [], []
    for entry in entries:
        keep_paths.update(e["path"] for e in entry.get("errors", []) if e.get("path"))
        notes.extend(
            f"Skill {e.get('path') or '(unknown)'}: {e.get('message', '읽기 실패')}"
            for e in entry.get("errors", [])
        )
        for skill in entry["skills"]:
            if not skill.get("enabled", True):
                continue
            name = skill["name"]
            ident = skill.get("pluginId") or skill.get("scope") or "user"
            native = {
                k: skill.get(k)
                for k in ("path", "scope", "pluginId", "interface", "dependencies")
            }
            tool_key = f"{ident}/{name}"
            if skill.get("scope") == "repo":
                root = skill_root(skill.get("path"), entry["cwd"])
                native["workspace"] = str(root)
                tool_key = repository_skill_id(skill.get("path"), root, name)
            result.append(
                item("skill", tool_key, name, skill.get("description"), native)
            )
    return result, notes


def plugins(call, cwd, keep_prefixes, keep_paths):
    result = call("plugin/list", {"cwds": [cwd]})
    rows = []
    warnings = []
    packages = PluginSkills()
    for market in result["marketplaces"]:
        for plugin in market["plugins"]:
            if not plugin["installed"] or not plugin["enabled"]:
                continue
            ui = plugin.get("interface") or {}
            location = (
                {"marketplacePath": market["path"]}
                if market.get("path")
                else {"remoteMarketplaceName": market["name"]}
            )
            try:
                detail = packages.read(market["name"], plugin)
            except (OSError, ValueError, TypeError, yaml.YAMLError):
                detail = None
            try:
                if detail is None:
                    detail = call(
                        "plugin/read", {"pluginName": plugin["name"], **location}
                    )["plugin"]
            except CodexError:
                keep_prefixes.add(f"skill:{plugin['id']}/")
                warnings.append(
                    tr(
                        f"Skill: {plugin['name']}의 스킬 상세 조회에 실패했습니다.",
                        f"Skill: Could not read skill details for {plugin['name']}.",
                    )
                )
                detail = {}
            for skill in detail.get("skills", []):
                name = skill["name"]
                if not name.startswith(plugin["name"] + ":"):
                    name = plugin["name"] + ":" + name
                rows.append(
                    item(
                        "skill",
                        f"{plugin['id']}/{name}",
                        name,
                        skill.get("description"),
                        {
                            "scope": "plugin",
                            "pluginId": plugin["id"],
                            "path": skill.get("path"),
                            "interface": skill.get("interface"),
                        },
                    )
                )
            rows.append(
                item(
                    "plugin",
                    plugin["id"],
                    plugin["name"],
                    ui.get("shortDescription"),
                    {
                        "marketplace": market["name"],
                        "version": plugin.get("localVersion"),
                        "capabilities": ui.get("capabilities"),
                        "description": ui.get("longDescription"),
                        "keywords": plugin.get("keywords"),
                        "mcp_servers": detail.get("mcpServers", []),
                        "skills": [s["name"] for s in detail.get("skills", [])],
                    },
                )
            )
    errors = result.get("marketplaceLoadErrors", [])
    if errors:
        keep_prefixes.update(("plugin:", "skill:"))
        warnings.append(
            tr(
                "Skill: 일부 플러그인 스킬 목록을 확인하지 못했습니다.",
                "Skill: Some plugin skill lists could not be loaded.",
            )
        )
    return rows, warnings + [f"Plugin: {e['message']}" for e in errors]


def servers(call, cwd, keep_prefixes, keep_paths):
    rows, notes = [], []
    cursor = None
    while True:
        page = call(
            "mcpServerStatus/list", {"cursor": cursor, "limit": 100, "detail": "full"}
        )
        for server in page["data"]:
            name = server["name"]
            info = server.get("serverInfo") or {}
            functions = server.get("tools") or {}
            native = {
                "functions": [
                    {
                        "name": t.get("name", k),
                        "description": t.get("description") or "",
                        "inputSchema": t.get("inputSchema", {}),
                    }
                    for k, t in functions.items()
                ],
                "status": server.get("runtimeStatus"),
                "version": info.get("version"),
            }
            if server.get("toolsError"):
                notes.append(
                    tr(
                        f"MCP {name}: 함수 목록을 가져오지 못했습니다.",
                        f"MCP {name}: Could not load the function list.",
                    )
                )
                native["incomplete"] = True
            rows.append(
                item(
                    "mcp",
                    name,
                    name,
                    info.get("description") or info.get("title"),
                    native,
                )
            )
        cursor = page.get("nextCursor")
        if not cursor:
            return rows, notes
