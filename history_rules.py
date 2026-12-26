"""History identity, ordering and retention shared by both commit paths."""

from __future__ import annotations

import re
from typing import Any

_PLAIN_NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:e[+-]?\d+)?", re.IGNORECASE)
Entry = dict[str, Any]


def _canonical(expression: str) -> str:
    return re.sub(r"\s+", "", str(expression)).replace("⋅", "*").replace("×", "*").replace("−", "-")


def history_worthy(expression: str) -> bool:
    text = _canonical(expression)
    return bool(text and not _PLAIN_NUMBER.fullmatch(text))


def identity(entry: Entry) -> tuple:
    expression = entry.get("normalized_expression") or entry.get("expression", "")
    return (_canonical(expression), *(str(entry.get(field)) for field in (
        "raw_value", "result", "unit", "angle_mode", "number_base",
        "precision", "number_format", "decimal_separator",
    )))


def ordered_history(entries: list[Entry], limit: int) -> list[Entry]:
    """Keep the newest value per key, preserving pins during migration and undo."""
    unique = {}
    for entry in sorted(entries, key=lambda item: str(item.get("created_at", "")), reverse=True):
        kept = unique.setdefault(identity(entry), entry)
        if entry.get("pinned") is True:
            kept["pinned"] = True
    pinned, recent = [], []
    for item in unique.values():
        (pinned if item.get("pinned") else recent).append(item)
    return pinned + recent[:limit]


def record(history: list[Entry], entry: Entry, limit: int) -> Entry:
    """Refresh a duplicate in place so pin and delete actions retain their IDs."""
    key = identity(entry)
    for index, old in enumerate(history):
        if identity(old) == key:
            entry["id"] = old["id"]
            entry["pinned"] = bool(old.get("pinned"))
            del history[index]
            break
    first_recent = next((i for i, item in enumerate(history) if not item.get("pinned")), len(history))
    history.insert(0 if entry.get("pinned") else first_recent, entry)
    if not entry.get("pinned"):
        del history[first_recent + limit:]
    return entry
