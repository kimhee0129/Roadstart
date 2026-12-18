"""Idempotently install and remove only Roadstart's owned Codex integration."""

import argparse
import os
import re
import tempfile
from pathlib import Path

from . import __version__
from .config import data_dir

START = f"<!-- Roadstart {__version__} managed -->"
START_PATTERN = (
    r"<!-- Roadstart (?:0\.[12]\.\d+|" + re.escape(__version__) + r") managed -->"
)
END = "<!-- End Roadstart -->"
MARK = "<!-- Installed by Roadstart -->"
RULE = """Consult the roadstart skill and local CLI once before selecting tools for a new task.
Describe the goal without presupposing a tool. Reuse the task ID and recommendation for repeat work.
Write records in English. Keep proper names and use --original for translated user feedback.
Use roadstart use for each tool actually used, once per task. Record reusable lessons separately
from explicit user feedback. Sync missing or stale tools. Ask before trials or upgrades.
If the service is unavailable, report it briefly and continue independently."""
MANAGED = re.compile(START_PATTERN + r".*?" + re.escape(END), re.DOTALL)
BLOCK = re.compile(
    r"(?:\r?\n){0,2}" + MANAGED.pattern + r"(?:\r?\n)?",
    re.DOTALL,
)


def atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(text.encode("utf-8"))
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def run(action):
    codex_home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    skill = codex_home / "skills" / "roadstart" / "SKILL.md"
    instructions = codex_home / "AGENTS.md"
    previous = (
        instructions.read_bytes().decode("utf-8") if instructions.exists() else ""
    )
    existing = skill.read_bytes().decode("utf-8") if skill.exists() else ""
    if action == "install":
        if existing and MARK not in existing:
            raise ValueError(f"기존 사용자 스킬과 이름이 겹칩니다: {skill}")
        if (len(re.findall(START_PATTERN, previous)), previous.count(END)) not in (
            (0, 0),
            (1, 1),
        ) or (END in previous and not MANAGED.search(previous)):
            raise ValueError("AGENTS.md의 기존 Roadstart 구간이 완전하지 않습니다.")
        launcher = data_dir() / "bin" / "roadstart.exe"
        source = (Path(__file__).parent / "integration" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        atomic(skill, source.replace("{{CLI}}", str(launcher)) + "\n" + MARK + "\n")
        block = START + "\n" + RULE + "\n" + END
        if MANAGED.search(previous):
            updated = MANAGED.sub(lambda _: block, previous, count=1)
        else:
            updated = previous + "\n\n" + block + "\n"
        if updated != previous:
            atomic(instructions, updated)
    else:
        if skill.exists() and MARK in existing:
            skill.unlink()
            if not any(skill.parent.iterdir()):
                skill.parent.rmdir()
        if MANAGED.search(previous):
            atomic(instructions, BLOCK.sub("", previous, count=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "uninstall"])
    run(parser.parse_args().action)
