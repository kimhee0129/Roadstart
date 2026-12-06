"""Keep Codex repository skills available only within their discovery scope."""

import hashlib
import os
from pathlib import Path


def skill_root(source, fallback=None):
    if source:
        for parent in Path(source).parents:
            if parent.name.casefold() == "skills" and parent.parent.name.casefold() in {
                ".agents",
                ".codex",
            }:
                return parent.parent.parent
    return Path(fallback) if fallback else None


def repository_skill_id(source, root, name):
    location = os.path.normcase(str(Path(source or root).resolve()))
    fingerprint = hashlib.sha256(location.encode()).hexdigest()[:16]
    return f"repo/{fingerprint}/{name}"


def catalog_roots(db):
    rows = db.execute("""
        SELECT id, json_extract(native, '$.path'), json_extract(native, '$.workspace')
        FROM tools WHERE kind='skill' AND json_extract(native, '$.scope')='repo'
    """)
    return {ident: skill_root(source, root) for ident, source, root in rows}


def unavailable(db, cwd):
    visible_roots = set()
    if cwd:
        directory = Path(cwd).resolve()
        for parent in (directory, *directory.parents):
            visible_roots.add(parent)
            if (parent / ".git").exists():
                break
    # Records created before workspace scoping have the original Codex skill path.
    return {
        ident for ident, root in catalog_roots(db).items() if root not in visible_roots
    }
