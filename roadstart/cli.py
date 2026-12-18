import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from typing import get_args
from urllib.parse import quote

import httpx

from . import __version__, config
from .trials import Decision

KINDS = ("cli", "mcp", "skill", "plugin")


def parser():
    cli = argparse.ArgumentParser(
        prog="roadstart", description="Windows Codex를 위한 로컬 도구 추천"
    )
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="command", required=True)
    categorize = commands.add_parser(
        "categorize", help="Group tools by task with Hydrogen"
    )
    categorize.add_argument("tool_id", nargs="?")
    categorize.add_argument(
        "--force", action="store_true", help="Reclassify already labeled tools"
    )
    categorize.add_argument("--limit", type=int)
    discover = commands.add_parser(
        "discover", help="Prepare a public tool search for Codex"
    )
    discover.add_argument("query")
    discover.add_argument("--kind", choices=KINDS)
    consolidate = commands.add_parser(
        "consolidate", help="Ask Hydrogen to review pending tool observations"
    )
    consolidate.add_argument("tool_id", nargs="?")
    upgrade = commands.add_parser(
        "upgrade", help="Plan updates for Codex. No installations or changes."
    )
    target = upgrade.add_mutually_exclusive_group(required=True)
    target.add_argument("tool_id", nargs="?")
    target.add_argument("--kind", choices=KINDS)
    target.add_argument("--all", action="store_true")
    report = commands.add_parser(
        "report-upgrade", help="Record an external version check or update"
    )
    report.add_argument("tool_id")
    report.add_argument(
        "--status", choices=("checked", "verified", "failed", "skipped"), required=True
    )
    for field in ("from-version", "to-version", "latest-version", "source"):
        report.add_argument("--" + field)
    report.add_argument("--notes", default="")
    commands.add_parser("upgrades", help="Review upgrade history").add_argument(
        "tool_id", nargs="?"
    )
    for name in ("serve", "status", "sessions", "evaluations", "stats"):
        commands.add_parser(name)
    catalog = commands.add_parser(
        "catalog", help="등록 도구 조회 또는 catalog sync로 갱신"
    )
    catalog_actions = catalog.add_subparsers(dest="catalog_action")
    for group in (commands, catalog_actions):
        sync = group.add_parser("sync", help="현재 프로젝트의 Codex 카탈로그 갱신")
        sync.add_argument("--cwd", default=str(Path.cwd()))
    add = commands.add_parser("add")
    add.add_argument("kind", choices=["cli"])
    add.add_argument("name")
    for cmd in ("show", "remove", "session", "forget"):
        commands.add_parser(cmd).add_argument("id")
    edit = commands.add_parser("edit")
    edit.add_argument("id", type=int)
    recommend = commands.add_parser("recommend")
    recommend.add_argument(
        "query", help="Task and constraints (English preferred, any language accepted)"
    )
    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("tool_id")
    evaluate.add_argument(
        "--context", required=True, help="Stable task context (English optional)"
    )
    for command in (evaluate, edit):
        command.add_argument(
            "--bug-note", help="Possible tool bug, including version and conditions"
        )
        command.add_argument(
            "feedback", help="Observation or user feedback in any language"
        )
        command.add_argument(
            "--guidance", help="When to choose or avoid this tool (English optional)"
        )
        command.add_argument(
            "--original",
            dest="original_feedback",
            help="Optional verbatim user feedback if you translated it",
        )
    evaluate.add_argument("--author", choices=["user", "agent"], default="agent")
    evaluate.add_argument("--scope", choices=["task", "preference"], default="task")
    use = commands.add_parser("use", help="Record an actual tool use once per task")
    use.add_argument("tool_id")
    use.add_argument(
        "--outcome",
        choices=("success", "partial", "failure", "unknown"),
        default="unknown",
    )
    use.add_argument("--trial", action="store_true", help="Use was an approved trial")
    use.add_argument("--notes", default="")
    commands.add_parser(
        "trials", help="Review trial suggestions, decisions and results"
    )
    trial = commands.add_parser(
        "trial", help="Record a trial decision or step. Does not run the tool."
    )
    trial.add_argument("tool_id")
    trial.add_argument(
        "--status",
        required=True,
        choices=get_args(Decision),
        help="Record approved only after explicit user agreement",
    )
    trial.add_argument("--notes", default="")
    use.add_argument(
        "--applied",
        dest="applied_ids",
        action="append",
        type=int,
        metavar="ID",
        help="Supplied evaluation actually followed for this tool (repeat for each ID)",
    )
    use.add_argument(
        "--resolved-by",
        metavar="TOOL_ID",
        help="Another tool recorded as successful on this task that resolved the issue",
    )
    review = use.add_mutually_exclusive_group()
    review.add_argument(
        "--link",
        dest="linked_id",
        type=int,
        metavar="ID",
        help="An existing evaluation for this tool already covers the issue",
    )
    review.add_argument(
        "--no-lesson",
        action="store_true",
        default=None,
        help="Reviewed this partial or failed use and found no reusable lesson",
    )
    for command in (recommend, evaluate, use, trial):
        command.add_argument(
            "--task",
            dest="task_id",
            required=command in (use, trial),
            help="Reuse the same ID for one task, including retries",
        )
        command.add_argument(
            "--session",
            default=os.getenv("CODEX_THREAD_ID") or os.getenv("CODEX_SESSION_ID"),
        )
        if command is not trial:
            command.add_argument("--project", default=Path.cwd().name)
    settings = commands.add_parser("settings")
    settings.add_argument("--chat-model")
    settings.add_argument("--embed-model")
    key = settings.add_mutually_exclusive_group()
    key.add_argument("--set-key", action="store_true")
    key.add_argument("--clear-key", action="store_true")
    return cli


def endpoint(args):
    cmd = args.command
    if cmd == "catalog" and args.catalog_action == "sync":
        cmd = "sync"
    reads = {
        "status": "overview",
        "catalog": "catalog",
        "sessions": "sessions",
        "evaluations": "evaluations",
        "stats": "stats",
        "trials": "trials",
    }
    if cmd in reads:
        return "GET", reads[cmd], None
    if cmd == "upgrades":
        suffix = "?tool_id=" + quote(args.tool_id, safe="") if args.tool_id else ""
        return "GET", "upgrades" + suffix, None
    if cmd == "upgrade":
        return "POST", "upgrade", {"kind": args.kind, "tool_id": args.tool_id}
    if cmd in {"categorize", "discover", "consolidate", "report-upgrade"}:
        return "POST", cmd, {k: v for k, v in vars(args).items() if k != "command"}
    if cmd == "sync":
        return "POST", "catalog/sync", {"cwd": args.cwd}
    if cmd == "add":
        return "POST", "catalog/cli", {"name": args.name}
    if cmd in {"show", "remove", "session", "forget", "edit"}:
        prefix = {
            "show": "catalog",
            "remove": "catalog",
            "session": "sessions",
            "forget": "evaluations",
            "edit": "evaluations",
        }[cmd]
        method = {"remove": "DELETE", "forget": "DELETE", "edit": "PATCH"}.get(
            cmd, "GET"
        )
        return (
            method,
            f"{prefix}/{quote(str(args.id), safe='')}",
            (
                {
                    "feedback": args.feedback,
                    "bug_note": args.bug_note,
                    "guidance": args.guidance,
                    "original_feedback": args.original_feedback,
                }
                if cmd == "edit"
                else None
            ),
        )
    if cmd == "settings":
        data = {
            k: v
            for k, v in {
                "chat_model": args.chat_model,
                "embed_model": args.embed_model,
            }.items()
            if v is not None
        }
        if args.set_key or args.clear_key:
            data["api_key"] = (
                getpass.getpass("OpenRouter API key: ") if args.set_key else ""
            )
        return ("PATCH", "settings", data) if data else ("GET", "settings", None)
    if not args.session:
        raise ValueError("Codex 채팅 밖에서는 --session ID를 지정해 주세요.")
    if cmd == "trial":
        return (
            "POST",
            "trials",
            {
                "session_id": args.session,
                "task_id": args.task_id,
                "tool_id": args.tool_id,
                "status": args.status,
                "notes": args.notes,
            },
        )
    common = {"session_id": args.session, "project": args.project}
    if args.task_id:
        common["task_id"] = args.task_id
    if cmd == "use":
        return (
            "POST",
            "use",
            {
                **common,
                "tool_id": args.tool_id,
                "outcome": args.outcome,
                "trial": args.trial,
                "notes": args.notes,
                **{
                    field: getattr(args, field)
                    for field in (
                        "applied_ids",
                        "resolved_by",
                        "linked_id",
                        "no_lesson",
                    )
                    if getattr(args, field) is not None
                },
            },
        )
    if cmd == "recommend":
        return (
            "POST",
            "recommend",
            {**common, "query": args.query, "cwd": str(Path.cwd())},
        )
    return (
        "POST",
        "evaluations",
        {
            **common,
            "original_feedback": args.original_feedback or "",
            "bug_note": args.bug_note or "",
            "guidance": args.guidance or "",
            **{
                k: getattr(args, k)
                for k in ("tool_id", "feedback", "context", "author", "scope")
            },
        },
    )


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args()
    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "roadstart.api:create_app",
            factory=True,
            host="127.0.0.1",
            port=config.port(),
            access_log=False,
        )
        return
    try:
        # Resolve explicit relative --cwd paths where the CLI was invoked.
        if getattr(args, "cwd", None):
            args.cwd = str(Path(args.cwd).resolve())
        method, route, payload = endpoint(args)
        with httpx.Client(timeout=1800, trust_env=False) as client:
            response = client.request(
                method,
                f"{config.base_url()}/api/{route}",
                json=payload,
                headers={"X-Roadstart": "1"},
            )
        if response.is_error:
            raise ValueError(str(response.json().get("detail", "요청 실패")))
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
    except httpx.HTTPError as exc:
        sys.exit(
            f"Roadstart 연결 실패. Scripts/start.ps1 실행 및 포트를 확인해 주세요. ({type(exc).__name__})"
        )
    except (ValueError, KeyError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
