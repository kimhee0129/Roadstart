import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

from . import __version__, config


def parser():
    cli = argparse.ArgumentParser(
        prog="roadstart", description="Windows Codex를 위한 로컬 도구 추천"
    )
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("serve", "status", "catalog", "sessions", "evaluations"):
        commands.add_parser(name)
    sync = commands.add_parser("sync")
    sync.add_argument("--cwd", default=str(Path.cwd()))
    add = commands.add_parser("add")
    add.add_argument("kind", choices=["cli"])
    add.add_argument("name")
    for cmd in ("show", "remove", "session", "forget"):
        commands.add_parser(cmd).add_argument("id")
    edit = commands.add_parser("edit")
    edit.add_argument("id", type=int)
    edit.add_argument("feedback")
    edit.add_argument(
        "--guidance", help="비슷한 조건에서 이 도구를 선택하거나 피할 근거"
    )
    recommend = commands.add_parser("recommend")
    recommend.add_argument("query")
    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("tool_id")
    evaluate.add_argument("feedback")
    evaluate.add_argument("--context", required=True)
    evaluate.add_argument("--guidance", help="관찰에서 얻은 다음 도구 선택 기준")
    evaluate.add_argument("--author", choices=["user", "agent"], default="agent")
    evaluate.add_argument("--scope", choices=["task", "preference"], default="task")
    for command in (recommend, evaluate):
        command.add_argument(
            "--session",
            default=os.getenv("CODEX_THREAD_ID") or os.getenv("CODEX_SESSION_ID"),
        )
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
    reads = {
        "status": "overview",
        "catalog": "catalog",
        "sessions": "sessions",
        "evaluations": "evaluations",
    }
    if cmd in reads:
        return "GET", reads[cmd], None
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
                {"feedback": args.feedback, "guidance": args.guidance}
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
    common = {"session_id": args.session, "project": args.project}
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
            "guidance": args.guidance or "",
            **{
                k: getattr(args, k)
                for k in ("tool_id", "feedback", "context", "author", "scope")
            },
        },
    )


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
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
        method, route, payload = endpoint(args)
        with httpx.Client(timeout=360, trust_env=False) as client:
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
