"""Roadstart call receipts, in USD as reported by OpenRouter."""

import json
from decimal import Decimal

from .db import now


def record_usage(database, model, operation, result, *, uncertain=False):
    usage = result.get("usage") or {}
    details = usage.get("cost_details") or {}
    credit = usage.get("cost")
    upstream = details.get("upstream_inference_cost")
    receipt = {
        "id": result.get("id"),
        "credit": str(credit) if credit is not None else None,
        "upstream": str(upstream) if upstream is not None else None,
        "byok": usage.get("is_byok"),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "uncertain": uncertain,
    }
    with database.connect() as db:
        db.execute(
            "INSERT INTO usage(model,operation,tokens,cost,created,receipt) VALUES (?,?,?,?,?,?)",
            (
                model,
                operation,
                usage.get("total_tokens") or 0,
                receipt["credit"],
                now(),
                json.dumps(receipt),
            ),
        )


def usage_totals(db):
    models = {}
    credits = Decimal(0)
    tokens = credit_receipts = 0
    for row in db.execute("SELECT model,tokens,cost,receipt FROM usage ORDER BY id"):
        item = models.setdefault(
            row["model"], {"calls": 0, "unknown": 0, "verified": Decimal(0)}
        )
        receipt = json.loads(row["receipt"]) if row["receipt"] else {}
        credit = receipt.get("credit") if receipt else row["cost"]
        item["calls"] += 1
        tokens += row["tokens"]
        if credit is not None:
            credit = Decimal(str(credit))
            credits += credit
            credit_receipts += 1
        byok = receipt.get("byok")
        upstream = receipt.get("upstream")
        if credit is None or byok is None or (byok and upstream is None):
            item["unknown"] += 1
            continue
        item["verified"] += credit + (Decimal(upstream) if byok else 0)

    verified = sum((m["verified"] for m in models.values()), Decimal(0))
    unknown = sum(m["unknown"] for m in models.values())
    calls = sum(m["calls"] for m in models.values())
    return {
        "calls": calls,
        "tokens": tokens,
        "priced": calls - unknown,
        "cost": None if unknown else float(verified),
        "reported_credit_usd": format(credits, "f") if credit_receipts else None,
        "verified_usd": format(verified, "f"),
        "unknown": unknown,
        "total_usd": None if unknown else format(verified, "f"),
        "models": [
            {"model": name, **m, "verified": format(m["verified"], "f")}
            for name, m in models.items()
        ],
    }
