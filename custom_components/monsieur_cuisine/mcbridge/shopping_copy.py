"""Copy the open Monsieur Cuisine shopping lines into another to-do list.

Pure data logic without Home Assistant. Every copied item carries two lines in
its description: ``monsieur-cuisine:<account>:<ingredient>`` (its identity) and
``monsieur-cuisine-source:<text>`` (the text last copied). A repeated copy finds
its own items by the identity, never duplicates them and compares the new text
with the last copied one, so a household can rename or tick off an item in its
list and keep that until the quantity actually changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re

from .account import AISLE_ORDER, ShoppingEntry, aisle

MARKER = "monsieur-cuisine"
_MARKER_LINE = re.compile(rf"^{MARKER}:(?P<account>[^:\n]+):(?P<key>[^\n]+)$", re.MULTILINE)
_SOURCE_LINE = re.compile(rf"^{MARKER}-source:(?P<text>[^\n]*)$", re.MULTILINE)


@dataclass
class CopyPlan:
    add: list[dict] = field(default_factory=list)       # {summary, description}
    update: list[dict] = field(default_factory=list)    # {uid, summary, description}
    unchanged: int = 0
    skipped_staples: int = 0
    problems: list[dict] = field(default_factory=list)  # {kind, text}


def marker(account: str, key: str) -> str:
    return f"{MARKER}:{account}:{key}"


def plan_copy(account: str, categories: list[tuple[str, list[ShoppingEntry]]],
              existing: list[dict], aisle_names: dict[str, str] | None = None,
              include_staples: bool = False) -> CopyPlan:
    """Decide what a copy adds or updates.

    ``categories`` is the first value of ``shopping_groups``. ``existing`` are the
    target list's items as ``todo.get_items`` returns them (uid, summary, status,
    description). Only this account's markers count; other items are not touched.
    """
    plan = CopyPlan()
    wanted: dict[str, tuple[str, str]] = {}
    # The same ingredient filed under two categories (a recipe line and a free item) is one purchase.
    for category, entries in categories:
        for entry in entries:
            if entry.ticked:
                continue
            where = aisle(category, entry.summary)
            if where == "staples" and not include_staples:
                plan.skipped_staples += 1
                continue
            if not entry.key:
                plan.problems.append({"kind": "missing", "text": entry.summary})
                continue
            text = " ".join(entry.summary.split())  # one line, so the source line stores it whole
            if entry.key in wanted:
                previous, first_aisle = wanted[entry.key]
                wanted[entry.key] = (f"{previous} + {text}", first_aisle)
                continue
            wanted[entry.key] = (text, where)

    mine: dict[str, dict] = {}
    for item in existing:
        found = _MARKER_LINE.search(item.get("description") or "")
        if not found or found["account"] != account:
            continue
        key = found["key"]
        if key in mine:
            plan.problems.append({"kind": "collision", "text": item.get("summary") or key})
            continue
        mine[key] = item

    names = aisle_names or {}
    for key, (summary, where) in sorted(wanted.items(), key=lambda pair: (AISLE_ORDER.index(pair[1][1]), pair[0])):
        description = f"{names.get(where, where)}\n{marker(account, key)}\n{MARKER}-source:{summary}"
        current = mine.get(key)
        if current is None:
            plan.add.append({"summary": summary, "description": description})
            continue
        copied = _SOURCE_LINE.search(current.get("description") or "")
        if (copied["text"] if copied else current.get("summary")) != summary:
            plan.update.append({"uid": current["uid"], "summary": summary, "description": description})
        else:
            plan.unchanged += 1
    return plan
