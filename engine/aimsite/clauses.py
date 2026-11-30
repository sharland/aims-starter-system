"""The index's clause table: rows, status colours, grouping and group summaries."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .documents import inline_html
from .header import tables
from .manifest import Entry, Manifest

GREEN = ("in use", "met", "approved", "implemented", "done")
AMBER = ("partly", "draft", "in progress")
RED = ("open", "not met", "not started")
MARKER = "## The AIMS by clause"
# An annex control (A.8.3), a numbered clause (6.1.2) or a whole clause (9), never a number
# that is part of some other reference (the 9 of "Z.9" or of "cl.9").
_REF = re.compile(r"(?<![\w.])A\.\d+(?:\.\d+)*|(?<![\w.])\d+(?:\.\d+)+|(?<![\w.])(?:[4-9]|10)(?![\w.])")


@dataclass
class ClauseRow:
    id: str
    clause: str
    requirement: str
    satisfied_html: str
    satisfied_ids: list[str]
    status_text: str
    colour: str
    label: str = ""
    note: str = ""
    refs: list[str] = field(default_factory=list)
    maps: list[dict] = field(default_factory=list)      # kept for older templates; no longer filled
    anchor: str = ""                                     # where the row sits on the clauses and controls page


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "row"


def classify_status(text: str) -> str:
    low = text.strip().lower().lstrip("*")
    if low.startswith(RED):
        return "red"
    if low.startswith(GREEN):
        return "green"
    if low.startswith(AMBER):
        return "amber"
    return "none"


def split_status(text: str) -> tuple[str, str]:
    """A status cell as a short label and the rest as a note. The label is the recognised
    status word the cell opens with ("In use", "Partly", "Open"); punctuation inside the
    note is never used to cut it. A cell that opens with no known word is cut at its first
    sentence, if that is short, and is otherwise all note."""
    clean = text.strip().strip("*").strip()
    low = clean.lower()
    for word in sorted(RED + GREEN + AMBER, key=len, reverse=True):
        if low.startswith(word) and (len(low) == len(word) or not low[len(word)].isalnum()):
            return clean[:len(word)], clean[len(word):].lstrip(" .:;,").strip()
    m = re.match(r"^([^.:;]{1,28})(?:[.:;]\s+(.*))?$", clean, re.S)
    if m:
        return m.group(1).strip(), (m.group(2) or "").strip()
    return "", clean


def clause_refs(cell: str) -> list[str]:
    """The clause and control references a cell names: "5.3, 7.5.2, A.3.2" gives three;
    "A.8.3 to A.8.5" gives the three in the range; "A.2" stays as the area A.2."""
    refs: list[str] = []
    for part in re.split(r"[,;]", cell):
        found = _REF.findall(part)
        rng = re.search(r"(A\.\d+(?:\.\d+)*|\d+(?:\.\d+)+)\s+to\s+(A\.\d+(?:\.\d+)*|\d+(?:\.\d+)+)", part)
        if rng:
            a, b = rng.group(1), rng.group(2)
            pa, pb = a.rsplit(".", 1), b.rsplit(".", 1)
            if pa[0] == pb[0] and pa[1].isdigit() and pb[1].isdigit() and int(pa[1]) <= int(pb[1]):
                found = [f"{pa[0]}.{n}" for n in range(int(pa[1]), int(pb[1]) + 1)]
        for r in found:
            if r not in refs:
                refs.append(r)
    return refs


def ref_matches(ref: str, other: str) -> bool:
    """Whether two references name the same thing or one contains the other
    ("A.8" covers "A.8.3"; "6.1" covers "6.1.2")."""
    return ref == other or other.startswith(ref + ".") or ref.startswith(other + ".")


def index_entry(m: Manifest) -> Entry:
    return m.by_source(m.index_source) or Entry(id="aims-index", title="AIMS index", group="", source=m.index_source)


def parse_clause_table(readme_md: str, m: Manifest) -> list[ClauseRow]:
    """The table under '## The AIMS by clause'."""
    start = readme_md.find(MARKER)
    section = readme_md[start + len(MARKER):] if start >= 0 else readme_md
    nxt = re.search(r"^## ", section, re.M)
    if nxt:
        section = section[: nxt.start()]
    entry = index_entry(m)
    rows: list[ClauseRow] = []
    taken: set[str] = set()
    for table in tables(section):
        head = [c.strip().lower() for c in table[0]]
        if head[:1] != ["clause"]:
            continue
        col = {name: i for i, name in enumerate(head)}
        for cells in table[1:]:
            if len(cells) < len(head):
                cells = cells + [""] * (len(head) - len(cells))
            clause = cells[col["clause"]].strip()
            requirement = cells[col.get("requirement", 1)].strip()
            satisfied_md = cells[col.get("satisfied by", 2)].strip()
            status = m.tickets.strip(cells[col.get("status", 3)].strip())
            ids: list[str] = []
            satisfied_html = m.tickets.strip(inline_html(satisfied_md, entry, m, ids))
            label, note = split_status(status)
            row_id, n = slug(clause), 2
            while row_id in taken:                    # two rows for one clause keep distinct anchors
                row_id, n = f"{slug(clause)}-{n}", n + 1
            taken.add(row_id)
            rows.append(ClauseRow(
                id=row_id, clause=clause, requirement=requirement,
                satisfied_html=satisfied_html, satisfied_ids=ids,
                status_text=status, colour=classify_status(status),
                label=label, note=note, refs=clause_refs(clause),
            ))
        break
    return rows
