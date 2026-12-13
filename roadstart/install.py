"""Idempotently install and remove only Roadstart's owned Codex integration."""

import argparse
import os
import re
import tempfile
from pathlib import Path

from .config import data_dir

START = "<!-- Roadstart 0.1.0 managed -->"
END = "<!-- End Roadstart -->"
MARK = "<!-- Installed by Roadstart -->"
RULE = """For a new task that needs tools, consult the roadstart skill and its local CLI once before selecting tools.
Prefer English for Roadstart records when practical. Any language or mix is fine. Preserve proper names
and user wording. Use --original if translating feedback. Run roadstart sync when installed tools are missing or stale.
Reuse a recommendation for repeated work. Record an agent evaluation only when the observed result
informs a future tool choice or use. Skip routine activity logs. Record explicit user tool feedback separately.
Continue normally if the service is offline."""
BLOCK = re.compile(
    r"(?:\r?\n){0,2}" + re.escape(START) + r".*?" + re.escape(END) + r"(?:\r?\n)?",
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
        if (START in previous) != (END in previous):
            raise ValueError("AGENTS.md의 기존 Roadstart 구간이 완전하지 않습니다.")
        launcher = data_dir() / "bin" / "roadstart.exe"
        source = (Path(__file__).parent / "integration" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        atomic(skill, source.replace("{{CLI}}", str(launcher)) + "\n" + MARK + "\n")
        block = START + "\n" + RULE + "\n" + END
        if START in previous:
            updated = re.sub(
                re.escape(START) + r".*?" + re.escape(END),
                lambda _: block,
                previous,
                count=1,
                flags=re.DOTALL,
            )
        else:
            updated = previous + "\n\n" + block + "\n"
        if updated != previous:
            atomic(instructions, updated)
    else:
        if skill.exists() and MARK in existing:
            skill.unlink()
            if not any(skill.parent.iterdir()):
                skill.parent.rmdir()
        if START in previous and END in previous:
            atomic(instructions, BLOCK.sub("", previous, count=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "uninstall"])
    run(parser.parse_args().action)
