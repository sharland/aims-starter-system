"""Overview numbers, changed this week, the due list, reviews, owners, cited by and satisfies."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .clauses import ClauseRow
from .documents import Document, site_path
from .manifest import Manifest
from .openitems import OpenItems
from .text import plain_text

REVIEWED_PREFIXES = ("Independently reviewed", "Approved")
WEEK = timedelta(days=7)


@dataclass
class DueEntry:
    label: str
    due: date
    note: str
    href: str
    overdue: bool = False


@dataclass
class Changed:
    doc: Document
    on: date
    note: str


@dataclass
class Overview:
    documents: int
    independently_reviewed: int
    open_items: int
    waiting: int
    waiting_label: str
    next_due: DueEntry | None
    changed: list[Changed]
    due: list[DueEntry]
    reviews_overdue: int = 0
    reviews_soon: int = 0
    reviews_dated: int = 0


@dataclass
class OwnerGroup:
    name: str
    anchor: str
    docs: list[Document] = field(default_factory=list)
    overdue: int = 0


def review_state(d: Document, today: date, soon_days: int) -> str:
    """'' when no review date is recorded or the document is superseded; else overdue, soon or ok."""
    nr = d.header.next_review
    if not nr or d.header.status == "Superseded":
        return ""
    if nr < today:
        return "overdue"
    if nr <= today + timedelta(days=soon_days):
        return "soon"
    return "ok"


def compute_overview(docs: list[Document], open_items: OpenItems, today: date, m: Manifest | None = None) -> Overview:
    soon_days = m.review_due_days if m else 30
    approver = m.approver if m else ""
    reviewed = sum(1 for d in docs if d.header.review_kind and d.header.review_kind.startswith(REVIEWED_PREFIXES))
    waiting = sum(1 for q in open_items.queue if not q.resolved)
    since = today - WEEK
    changed = [Changed(d, d.header.last_edited, d.latest_change or "")
               for d in docs if d.header.last_edited and since <= d.header.last_edited <= today]
    changed.sort(key=lambda c: (-c.on.toordinal(), c.doc.title.lower()))
    waiting_label = f"waiting for {approver}" if approver else "waiting for sign-off"
    due: list[DueEntry] = []
    for item in open_items.items:
        if item.due:
            due.append(DueEntry(plain_text(item.html), item.due, "", f"open-items.html#{item.id}", item.due < today))
    for q in open_items.queue:
        if not q.resolved and q.needed_by:
            due.append(DueEntry(plain_text(q.amendment_html), q.needed_by, waiting_label, f"open-items.html#{q.id}", q.needed_by < today))
    states = [review_state(d, today, soon_days) for d in docs]
    for d, state in zip(docs, states):
        if state in ("overdue", "soon"):
            due.append(DueEntry(d.entry.title, d.header.next_review, "review overdue" if state == "overdue" else "review due",
                                site_path(d.entry), state == "overdue"))
    due.sort(key=lambda d: (d.due.toordinal(), d.label.lower()))
    return Overview(
        documents=len(docs),
        independently_reviewed=reviewed,
        open_items=len(open_items.items),
        waiting=waiting,
        waiting_label=waiting_label,
        next_due=due[0] if due else None,
        changed=changed,
        due=due,
        reviews_overdue=states.count("overdue"),
        reviews_soon=states.count("soon"),
        reviews_dated=sum(1 for s in states if s),
    )


def owners(docs: list[Document], today: date, soon_days: int = 30) -> list[OwnerGroup]:
    """Documents grouped by the name in their Owner row; those with none come last."""
    from .clauses import slug
    groups: dict[str, OwnerGroup] = {}
    for d in docs:
        name = plain_text(d.header.owner or "") or "No owner recorded"
        g = groups.setdefault(name.lower(), OwnerGroup(name=name, anchor=f"owner-{slug(name)}"))
        g.docs.append(d)
        if review_state(d, today, soon_days) == "overdue":
            g.overdue += 1
    out = sorted(groups.values(), key=lambda g: (g.name == "No owner recorded", g.name.lower()))
    for g in out:
        g.docs.sort(key=lambda d: d.entry.title.lower())
    return out


def review_warnings(docs: list[Document], today: date) -> list[str]:
    """One warning per live document whose Next review date has passed."""
    from .header import date_words
    return [f"{d.entry.source}: review was due on {date_words(d.header.next_review)}"
            for d in docs if review_state(d, today, 0) == "overdue"]


def cited_by(docs: list[Document]) -> dict[str, list[str]]:
    titles = {d.entry.id: d.title for d in docs}
    out: dict[str, list[str]] = {d.entry.id: [] for d in docs}
    for d in docs:
        for target in d.links_out:
            if target in out and d.entry.id not in out[target]:
                out[target].append(d.entry.id)
    for ids in out.values():
        ids.sort(key=lambda i: titles.get(i, i).lower())
    return out


def satisfies(rows: list[ClauseRow]) -> dict[str, list[ClauseRow]]:
    out: dict[str, list[ClauseRow]] = {}
    for r in rows:
        for id in r.satisfied_ids:
            out.setdefault(id, []).append(r)
    return out
