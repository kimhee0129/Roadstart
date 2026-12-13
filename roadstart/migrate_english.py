"""Offline translation of Roadstart records using a locally reviewed JSON map."""

import argparse
import hashlib
import json
import sqlite3
import unicodedata
from datetime import datetime
from pathlib import Path

from . import catalog, config
from .db import Database, encode


def convert(db, translations=None):
    """Collect source strings or update an entire snapshot within the caller's transaction."""
    sources = {}

    def translate(value, limit=None):
        # Only suggest non-Latin text for manual review in this opt-in migration.
        if not any(
            c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in value
        ):
            return value
        sources[value] = ""
        if translations is None:
            return value
        result = translations.get(value)
        if not isinstance(result, str) or not result.strip():
            raise ValueError("Missing translation. Export the current database again.")
        result = result.strip()
        if limit and len(result) > limit:
            raise ValueError(f"Translation exceeds {limit} characters.")
        return result

    for row in db.execute("SELECT rowid,* FROM recommendations").fetchall():
        query = translate(row["query"], 4000)
        items = json.loads(row["ranking"])
        for item in items:
            item["reason"] = translate(item["reason"])
            for pref in item.get("preferences", []):
                for field in ("context", "feedback"):
                    pref[field] = translate(pref[field], 4000)
        if translations is not None and (
            query != row["query"] or items != json.loads(row["ranking"])
        ):
            db.execute(
                "UPDATE recommendations SET query=?,query_key=?,ranking=? WHERE rowid=?",
                (
                    query,
                    row["query_key"]
                    if row["task_id"]
                    else " ".join(query.casefold().split()),
                    encode(items),
                    row["rowid"],
                ),
            )

    for row in db.execute("SELECT * FROM evaluations").fetchall():
        fields = ("context", "feedback", "guidance")
        values = tuple(
            translate(row[k], 1000 if k == "guidance" else 4000) for k in fields
        )
        if translations is not None and values != tuple(row[k] for k in fields):
            original = row["original_feedback"]
            if row["author"] == "user" and values[1] != row["feedback"]:
                original = original or row["feedback"]
            db.execute(
                """UPDATE evaluations SET context=?,feedback=?,guidance=?,original_feedback=?
                   WHERE id=?""",
                (*values, original, row["id"]),
            )

    for row in db.execute("SELECT * FROM tools").fetchall():
        tool = dict(row)
        tool["native"] = json.loads(row["native"])
        tool["description"] = translate(row["description"])
        if row["kind"] == "cli" and "capabilities" in tool["native"]:
            tool["native"]["capabilities"] = [
                translate(s) for s in tool["native"]["capabilities"]
            ]
        if translations is None or (
            row["description"] == tool["description"]
            and json.loads(row["native"]) == tool["native"]
        ):
            continue
        if row["kind"] != "cli":
            # Apply the translation on later syncs only for this exact source text.
            db.execute(
                "INSERT OR REPLACE INTO catalog_translations VALUES (?,?,?)",
                (
                    row["id"],
                    hashlib.sha256(row["description"].encode()).hexdigest(),
                    tool["description"],
                ),
            )
        catalog.put(db, tool, row["updated"])
    return sources


def migrate(database, translations):
    # Reviewed translations may still contain proper names in the original script.
    reviewed = {
        v.strip() for v in translations.values() if isinstance(v, str) and v.strip()
    }
    with database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not convert(db).keys() - reviewed:
            return None
        folder = database.path.parent / "backups"
        folder.mkdir(exist_ok=True)
        backup = folder / f"before-english-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3"
        source = sqlite3.connect(
            database.path.resolve().as_uri() + "?mode=ro", uri=True
        )
        target = sqlite3.connect(backup)
        try:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Backup integrity check failed.")
        finally:
            source.close()
            target.close()
        convert(db, {**translations, **{text: text for text in reviewed}})
        if (
            convert(db).keys() - reviewed
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("Translation verification failed.")
        return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--export",
        type=Path,
        help="Write untranslated strings to a new local JSON file",
    )
    group.add_argument(
        "--apply", type=Path, help="Apply reviewed translations with a backup"
    )
    args = parser.parse_args()
    path = config.data_dir() / "roadstart.sqlite3"
    if not path.is_file():
        parser.error("No Roadstart database found.")
    try:
        if args.export:
            db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            try:
                db.execute("BEGIN")
                values = convert(db)
            finally:
                db.close()
            with args.export.open("x", encoding="utf-8") as out:
                json.dump(values, out, indent=2, ensure_ascii=False)
            print(f"{len(values)} strings")
        else:
            values = json.loads(args.apply.read_text(encoding="utf-8-sig"))
            if not isinstance(values, dict):
                parser.error("Expected a JSON object.")
            print(migrate(Database(path), values) or "Already migrated.")
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
