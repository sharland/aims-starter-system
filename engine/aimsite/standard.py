"""Clauses and controls: the whole standard, row by row, with what every source says.

The spine is the shipped catalogue (clauses 4 to 10, the Annex A areas and their
controls), so every clause and control has a row whether or not a document mentions it.
Onto each row are joined, by reference:

  the index's clause table rows                  (status, what satisfies it)
  registers that carry references (kind `soa`)   (applicability, implementation, evidence)
  tables inside documents the manifest points at (ratings, gaps, actions)
  the guide's plain-language notes
  and, later, each crosswalk's targets.

One rule places a reference: it goes to the longest catalogue reference that equals it or
is a prefix of it ("7.5.2" to 7.5, "4.1 (a)" to 4.1). A source that names a whole area or a
parent clause ("A.4", "6.1") is shown on that heading and, marked as inherited, on the rows
beneath it. Nothing is attached upward.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from html import escape

from .clauses import ClauseRow, clause_refs, index_entry, slug, split_status
from .documents import SITE, inline_html, site_path
from .header import tables
from .manifest import Entry, Manifest
from .registers import Register, _basenames, _name_pattern, autolink, status_colour
from .text import plain_text

RANK = {"red": 0, "amber": 1, "none": 2, "grey": 3, "green": 4}      # least complete first
COLOUR_ORDER = {"green": 0, "amber": 1, "red": 2, "grey": 3, "none": 4}
NOT_NAMED = "Not in the index yet"


@dataclass
class Detail:
    """What one source row says about a reference."""
    source: str                       # "Index", a register's title, a pointer's title
    kind: str                         # index | register | pointer
    href: str                         # where the source row can be read
    ref_text: str                     # the reference as the source wrote it
    fields: list[tuple[str, str]]     # label, inline HTML
    status: str = ""
    colour: str = "none"
    note: str = ""
    satisfied_html: str = ""
    inherited: bool = False


@dataclass
class StdRow:
    ref: str
    label: str
    kind: str                         # clause | control
    anchor: str
    details: list[Detail] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)       # guide steps that cover it
    maps: list[dict] = field(default_factory=list)        # filled by the crosswalks
    status: str = NOT_NAMED
    colour: str = "none"
    status_from: str = ""
    satisfied_html: str = ""

    @property
    def search_text(self) -> str:
        parts = [self.ref, self.label, self.status]
        for d in self.details:
            parts.append(d.ref_text)
            parts += [plain_text(v) for _, v in d.fields]
        return " ".join(parts).lower()


@dataclass
class StdGroup:
    id: str
    title: str
    kind: str                         # clause | control
    anchor: str
    rows: list[StdRow] = field(default_factory=list)
    details: list[Detail] = field(default_factory=list)   # sources that name the whole group
    counts: list[tuple[str, str, int]] = field(default_factory=list)


@dataclass
class Standard:
    clause_groups: list[StdGroup]
    control_groups: list[StdGroup]
    unplaced: list[Detail] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    rows: dict[str, StdRow] = field(default_factory=dict)
    anchors: dict[str, str] = field(default_factory=dict)  # catalogue id to its anchor on the page

    @property
    def groups(self) -> list[StdGroup]:
        return self.clause_groups + self.control_groups

    def totals(self, kind: str) -> list[tuple[str, str, int]]:
        return _counts([r for g in self.groups if g.kind == kind for r in g.rows])


def ref_anchor(ref: str) -> str:
    return f"ref-{slug(ref)}"


class Catalogue:
    """The references the standard has, in order, and where any written reference belongs."""

    def __init__(self, data: dict) -> None:
        self.labels: dict[str, str] = {str(r["id"]): str(r.get("label", "")) for r in data.get("refs") or [] if r.get("id")}
        self.ids: list[str] = list(self.labels)
        self.clause_groups: list[tuple[str, str]] = [(str(g["id"]), str(g.get("title", ""))) for g in data.get("groups") or []]
        self.areas: list[str] = [i for i in self.ids if re.fullmatch(r"A\.\d+", i)]

    def place(self, ref: str) -> str | None:
        """The longest catalogue reference that is this one or a prefix of it."""
        best = None
        for i in self.ids:
            if (ref == i or ref.startswith(i + ".")) and (best is None or len(i) > len(best)):
                best = i
        return best

    def children(self, ref: str) -> list[str]:
        return [i for i in self.ids if i.startswith(ref + ".")]

    def is_heading(self, ref: str) -> bool:
        """A clause that only heads its parts (6.1 heads 6.1.1 to 6.1.4) has no row of its own."""
        return not ref.startswith("A.") and bool(self.children(ref))

    def place_rows(self, ref: str) -> list[str] | None:
        """Where a reference shows: its own row or area, or, for a heading clause, each of
        its parts. None when the catalogue has nothing for it."""
        target = self.place(ref)
        if target is None:
            return None
        return self.children(target) if self.is_heading(target) else [target]

    def is_area(self, ref: str) -> bool:
        return ref in self.areas


def _counts(rows: list[StdRow]) -> list[tuple[str, str, int]]:
    tally: dict[str, list] = {}
    for r in rows:
        tally.setdefault(r.status.lower(), [r.status, r.colour, 0])[2] += 1
    return sorted(((label, colour, n) for label, colour, n in tally.values()),
                  key=lambda c: (COLOUR_ORDER.get(c[1], 9), -c[2], c[0]))


def _index_details(rows: list[ClauseRow], m: Manifest) -> list[tuple[Detail, list[str]]]:
    entry = index_entry(m)
    href = SITE + site_path(entry) if m.by_source(m.index_source) else ""
    out = []
    for r in rows:
        # The requirement and the status are plain text in the index; "Satisfied by" is already HTML.
        fields = [("Requirement", escape(r.requirement)), ("Satisfied by", r.satisfied_html), ("Status", escape(r.status_text))]
        d = Detail(source="Index", kind="index", href=href, ref_text=r.clause, fields=[f for f in fields if f[1]],
                   status=r.label or r.status_text, colour=r.colour, note=r.note, satisfied_html=r.satisfied_html)
        out.append((d, list(r.refs)))
    return out


def _register_details(reg: Register) -> list[tuple[Detail, list[str]]]:
    out = []
    for row in reg.rows:
        key = plain_text(row.cells[0]) if row.cells else ""
        fields = [(c, v) for c, v in list(zip(reg.columns, row.cells))[1:] if v]
        d = Detail(source=reg.spec.title, kind="register", href=f"{SITE}{reg.href}#{row.id}", ref_text=key,
                   fields=fields, status=row.status, colour=row.colour)
        out.append((d, list(row.refs) or clause_refs(key)))
    return out


def _pointer_details(spec: dict, m: Manifest, warnings: list[str]) -> list[tuple[Detail, list[str]]]:
    """Rows of the tables a manifest pointer names inside a listed document."""
    title = str(spec.get("title") or spec.get("doc") or "")
    entry = m.by_id(str(spec.get("doc") or ""))
    if entry is None or not entry.is_markdown or not (m.root / entry.source).is_file():
        warnings.append(f"manifest: the standard source '{title}' names document '{spec.get('doc')}', which is not a listed markdown file")
        return []
    try:
        md = m.fill((m.root / entry.source).read_text(encoding="utf-8"), entry.source)
    except UnicodeDecodeError:
        warnings.append(f"{entry.source}: not UTF-8 text; nothing was read from it for the clauses and controls page")
        return []
    keys = [str(t.get("key", "")).lower() for t in spec.get("tables") or [] if t.get("key")]
    want = [str(c).lower() for c in spec.get("columns") or []]
    status_col = str(spec.get("status_column") or "").lower()
    names = _basenames(m)
    pattern = _name_pattern(names)
    href = SITE + site_path(entry)
    out = []
    found = set()
    for t in tables(md):
        head = [c.replace("*", "").strip() for c in t[0]]
        low = [h.lower() for h in head]
        if not low or low[0] not in keys:
            continue
        found.add(low[0])
        for cells in t[1:]:
            cells = (cells + [""] * len(head))[:len(head)]
            key = plain_text(m.tickets.strip(cells[0])).strip("* ")
            if not key:
                continue
            fields, status, colour, note = [], "", "none", ""
            for i in range(1, len(head)):
                if not cells[i].strip() or (want and low[i] not in want and low[i] != status_col):
                    continue
                html = autolink(m.tickets.strip(inline_html(cells[i], entry, m)), names, pattern)
                fields.append((head[i], html))
                if low[i] == status_col:
                    status, note = split_status(plain_text(html))
                    colour = status_colour(status, {})
            out.append((Detail(source=title, kind="pointer", href=href, ref_text=key, fields=fields,
                               status=status, colour=colour, note=note), clause_refs(key)))
    for k in keys:
        if k not in found:
            warnings.append(f"{entry.source}: no table whose first column is '{k}' was found for '{title}'")
    return out


def _choose_status(row: StdRow) -> None:
    """The row's status is taken from the first kind of source that gives one: the index
    for a clause, a register for a control, then the others. Where several rows of that
    source disagree, the least complete is shown and the row says where it came from."""
    order = ("index", "pointer", "register") if row.kind == "clause" else ("register", "index", "pointer")
    for kind in order:
        for inherited in (False, True):
            found = [d for d in row.details if d.kind == kind and d.inherited == inherited and d.status]
            if not found:
                continue
            worst = min(found, key=lambda d: RANK.get(d.colour, 2))
            row.status, row.colour = worst.status, worst.colour
            # Say where the status came from whenever that is not obvious: a source other
            # than the usual one, a composite row, or one of several rows.
            usual = "index" if row.kind == "clause" else "register"
            if kind != usual or len(found) > 1 or worst.ref_text != row.ref:
                row.status_from = f"{'index' if worst.kind == 'index' else worst.source}, row {worst.ref_text}"
            return


def build_standard(catalogue_data: dict, clause_rows: list[ClauseRow], registers: list[Register], m: Manifest) -> Standard:
    cat = Catalogue(catalogue_data)
    rows: dict[str, StdRow] = {}
    clause_groups = [StdGroup(id=gid, title=title, kind="clause", anchor=f"group-{slug(gid)}") for gid, title in cat.clause_groups]
    control_groups = [StdGroup(id=a, title=cat.labels[a], kind="control", anchor=f"group-{slug(a)}") for a in cat.areas]
    by_group = {g.id: g for g in clause_groups + control_groups}
    anchors: dict[str, str] = {g.id: g.anchor for g in control_groups}
    for ref in cat.ids:
        if cat.is_area(ref) or cat.is_heading(ref):
            continue
        kind = "control" if ref.startswith("A.") else "clause"
        gid = ".".join(ref.split(".")[:2]) if kind == "control" else ref.split(".")[0]
        if gid not in by_group:
            continue
        row = StdRow(ref=ref, label=cat.labels[ref], kind=kind, anchor=ref_anchor(ref))
        rows[ref] = row
        anchors[ref] = row.anchor
        by_group[gid].rows.append(row)

    std = Standard(clause_groups=clause_groups, control_groups=control_groups, rows=rows, anchors=anchors)
    sources: list[tuple[str, list[tuple[Detail, list[str]]]]] = [(m.index_source, _index_details(clause_rows, m))]
    for reg in registers:
        if reg.rows and (reg.spec.kind == "soa" or reg.spec.by_ref):
            sources.append((reg.source_label, _register_details(reg)))
    for spec in m.standard_sources:
        sources.append((str(spec.get("title") or spec.get("doc")), _pointer_details(spec, m, std.warnings)))

    for label, items in sources:
        unknown: list[str] = []
        for detail, refs in items:
            placed = False
            for ref in refs:
                target = cat.place(ref)
                if target is None:
                    if ref not in unknown:
                        unknown.append(ref)
                    continue
                placed = True
                if cat.is_area(target):
                    by_group[target].details.append(detail)
                    for r in by_group[target].rows:
                        r.details.append(replace(detail, inherited=True))
                elif cat.is_heading(target):
                    for child in cat.children(target):
                        rows[child].details.append(replace(detail, inherited=True))
                elif detail not in rows[target].details:
                    rows[target].details.append(detail)
            if not placed:
                std.unplaced.append(detail)
        if unknown:
            std.warnings.append(f"{label}: names references the clause catalogue does not know ({', '.join(unknown[:8])}{', ...' if len(unknown) > 8 else ''})")

    for step in catalogue_data.get("steps") or []:
        for ref in step.get("refs") or []:
            for r in rows.values():
                if (r.ref == ref or r.ref.startswith(str(ref) + ".")) and step not in r.notes:
                    r.notes.append(step)

    for r in rows.values():
        _choose_status(r)
        seen: list[str] = []
        for inherited in (False, True):
            for d in r.details:
                if d.kind == "index" and d.inherited == inherited and d.satisfied_html and d.satisfied_html not in seen:
                    seen.append(d.satisfied_html)
            if seen:
                break
        r.satisfied_html = "; ".join(seen)
    for g in std.groups:
        g.counts = _counts(g.rows)

    # Each index row knows where it sits on the page, so other pages can link to it.
    for cr in clause_rows:
        places = next((cat.place_rows(ref) for ref in cr.refs if cat.place_rows(ref)), None)
        cr.anchor = anchors.get(places[0], "") if places else ""
    return std


def attach_crosswalks(std: Standard, crosswalks: list) -> None:
    """What each row maps to in each crosswalk, for the row's detail and for the links back."""
    for row in std.rows.values():
        row.maps = []
        for cw in crosswalks:
            cells = cw.cells.get(row.ref) or []
            if cells:
                row.maps.append({"id": cw.id, "title": cw.title, "targets": cells, "outline": cw.outline})
