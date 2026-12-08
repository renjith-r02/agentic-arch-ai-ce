"""Requirement status: the lifecycle status of a requirement (human-managed) and the delivery progress taken from its tickets, which also suggests the next
status (it never changes a status by itself)."""
from __future__ import annotations

from .tickets import Ticket

OPEN_STATUSES = ("In Review", "Approved")


def delivery(tickets: list[Ticket]) -> dict[str, dict]:
    """requirement id -> {done, total, started}: its Task tickets (created from the implementation brief) and how far they are."""
    out: dict[str, dict] = {}
    for t in tickets:
        rid = t.source.get("requirement_id")
        if t.type != "task" or not rid:
            continue
        d = out.setdefault(rid, {"done": 0, "total": 0, "started": 0})
        d["total"] += 1
        d["done"] += t.status == "done"
        d["started"] += t.status != "incoming"
    return out


def suggest(status: str, progress: dict | None) -> str | None:
    """The status the ticket progress points to, when it differs from the current one: every task done -> Implemented; work started on an in-review /
    approved requirement -> In Progress. Deferred requirements are left alone."""
    if not progress or not progress["total"] or status == "Deferred":
        return None
    if progress["done"] == progress["total"] and status != "Implemented":
        return "Implemented"
    if progress["started"] and status in OPEN_STATUSES:
        return "In Progress"
    return None
