"""Crosswalks: how this management system's clauses and controls line up with the
references of other frameworks and laws.

The engine knows nothing about any target framework. A crosswalk is a data file (a few
header lines, then rows of ref, target, relation, note) or a pointer in the manifest at a
table that already sits in a listed document. Files come from three places, and where two
have the same id the later one in this list wins:

  the library shipped with the engine   (aimsite/data/crosswalks/, switched on by id)
  the site's own data folder            (<data>/crosswalks/, every file not starting "_")
  a pointer at a document               (the manifest's crosswalk sources)

Adding a framework is adding a file.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import yaml

from .clauses import clause_refs, slug
from .documents import SITE, site_path, src_token
from .header import tables
from .manifest import CrosswalkSpec, Manifest, link_pairs
from .registers import DATA_SUFFIXES, read_data_file

LIBRARY = Path(__file__).resolve().parent / "data" / "crosswalks"
NONE_WORDS = ("", "none", "n/a", "na", "-", "not applicable", "no counterpart")
KINDS = ("standard", "law", "framework", "guidance")
ACCESS = ("", "open", "paid")
DEPTHS = ("", "full", "outline")
_SPLIT = re.compile(r"[,;](?![^()]*\))")                    # commas and semicolons outside brackets
# A remark in brackets after a space is a note; brackets with no space before them belong
# to the reference itself ("Article 9(2)").
_TARGET = re.compile(r"^(.*?)(?:\s+\((.*)\))?\s*$", re.S)
_NUMBER = re.compile(r"\d+")


@dataclass
class CrossRow:
    ref: str                 # the reference as the source wrote it ("4.1 (a)")
    ref_id: str              # the clause or control it names ("4.1")
    target: str              # one reference in the other framework; "" when there is none
    relation: str = ""
    note: str = ""
    url: str = ""            # where that reference can be read


@dataclass
class Crosswalk:
    id: str
    title: str
    version: str = ""
    attribution: str = ""
    note: str = ""
    url: str = ""            # the framework's home page
    kind: str = ""
    jurisdiction: str = ""
    access: str = ""         # "paid" when the text has to be bought, so nothing here can link into it
    depth: str = ""          # "outline" when only whole clauses are mapped
    obtain: list[tuple[str, str]] = field(default_factory=list)   # label, address: official places to get the text
    links: dict[str, str] = field(default_factory=dict)      # reference prefix (lower case) to link pattern; "" is the default
    rows: list[CrossRow] = field(default_factory=list)
    cells: dict[str, list[CrossRow]] = field(default_factory=dict)   # catalogue reference to its rows
    origin: str = "site"     # library | site | document
    source_label: str = ""
    source_href: str = ""
    source_file: str = ""
    default: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def mapped(self) -> int:
        return sum(1 for rows in self.cells.values() if any(r.target for r in rows))

    @property
    def outline(self) -> bool:
        return self.depth == "outline"

    @property
    def flags(self) -> list[tuple[str, str]]:
        """Short labels a reader should see beside this framework's name, each with the
        sentence that explains it."""
        out = []
        if self.access == "paid":
            out.append(("Paid standard", "The text is sold, not published, so a reference here cannot link to the clause itself."))
        if self.outline:
            out.append(("Outline only", "Mapped at the level of whole clauses" + (", without the text to hand" if self.access == "paid" else "")
                        + ". Check it against " + ("a licensed copy" if self.access == "paid" else "the text") + " before relying on it."))
        return out

    def link_for(self, target: str) -> str:
        """The address for one reference: the pattern whose prefix the reference starts
        with (the longest wins), else the default pattern, else the framework's home."""
        low = target.lower()
        best = None
        for prefix in self.links:
            if prefix and low.startswith(prefix) and (best is None or len(prefix) > len(best)):
                best = prefix
        pattern = self.links.get(best if best is not None else "", "")
        if not pattern:
            return self.url
        number = _NUMBER.search(target)
        words = target.split()
        return (pattern.replace("{number}", number.group(0) if number else "")
                .replace("{word}", quote(re.sub(r"[^\w.-].*$", "", words[1])) if len(words) > 1 else "")
                .replace("{target}", quote(target)))


def _targets(cell: str) -> list[tuple[str, str]]:
    """One (target, note) per reference in the cell. A cell that says "none" gives one
    empty target, which records that there is no counterpart."""
    out: list[tuple[str, str]] = []
    for part in _SPLIT.split(cell):
        part = part.strip().strip("*").strip()
        if part.lower() in NONE_WORDS:
            continue
        m = _TARGET.match(part)
        out.append(((m.group(1) or part).strip(), (m.group(2) or "").strip()))
    return out or [("", "")]


def _add(cw: Crosswalk, ref_cell: str, target_cell: str, relation: str, note: str, url: str = "") -> None:
    ref_cell = re.sub(r"<[^>]+>", "", ref_cell).strip().strip("*").strip()
    if not ref_cell:
        return
    ids = clause_refs(ref_cell) or [ref_cell]
    for target, remark in _targets(target_cell):
        both = "; ".join(x for x in (remark, note) if x)
        for ref_id in ids:
            cw.rows.append(CrossRow(ref=ref_cell if len(ids) == 1 else ref_id, ref_id=ref_id, target=target,
                                    relation=relation.strip(), note=both, url=url.strip()))


def _apply_meta(cw: Crosswalk, meta: dict, spec: CrosswalkSpec | None) -> None:
    def pick(key: str, fallback: str = "") -> str:
        return str(meta.get(key) or (getattr(spec, key, "") if spec else "") or fallback)

    cw.title = pick("title", cw.title)
    cw.id = slug(pick("id", cw.id))
    cw.version = pick("version")
    cw.attribution = pick("attribution")
    cw.note = pick("note")
    cw.url = pick("url")
    cw.kind = pick("kind").lower()
    cw.jurisdiction = pick("jurisdiction")
    cw.access = pick("access").lower()
    cw.depth = pick("depth").lower()
    cw.obtain = link_pairs(meta.get("obtain")) or (list(spec.obtain) if spec else [])
    if cw.access not in ACCESS:
        cw.warnings.append(f"{cw.source_label}: access '{cw.access}' is not one of {', '.join(a for a in ACCESS if a)}")
        cw.access = ""
    if cw.depth not in DEPTHS:
        cw.warnings.append(f"{cw.source_label}: depth '{cw.depth}' is not one of {', '.join(d for d in DEPTHS if d)}")
        cw.depth = ""
    links = meta.get("links")
    if isinstance(links, dict):
        cw.links.update({str(k).strip().lower(): str(v) for k, v in links.items()})
    for key, value in meta.items():
        key = str(key).strip().lower()
        if key == "link":
            cw.links[""] = str(value)
        elif key.startswith("link "):
            cw.links[key[5:].strip()] = str(value)
    if cw.kind and cw.kind not in KINDS:
        cw.warnings.append(f"{cw.source_label}: kind '{cw.kind}' is not one of {', '.join(KINDS)}")


def _from_file(path: Path, m: Manifest, spec: CrosswalkSpec | None, origin: str) -> Crosswalk:
    try:
        rel = path.resolve().relative_to(m.root).as_posix()
    except ValueError:
        rel = f"engine library: {path.name}"
    cw = Crosswalk(id=spec.id if spec else slug(path.stem), title=spec.title if spec else path.stem, origin=origin,
                   source_label=rel, source_file=rel, source_href=src_token(rel) if origin == "site" else "")
    try:
        meta, columns, rows, problems = read_data_file(path)
    except (ValueError, UnicodeDecodeError, yaml.YAMLError, csv.Error) as exc:
        cw.warnings.append(f"{rel}: could not be read ({exc})")
        return cw
    cw.warnings += [f"{rel}: {p}" for p in problems]
    _apply_meta(cw, meta, spec)
    low = {c.lower(): c for c in columns}
    if "ref" not in low or "target" not in low:
        if columns:
            cw.warnings.append(f"{rel}: a crosswalk needs columns named ref and target (found: {', '.join(columns)})")
        return cw

    def cell(r: dict, name: str) -> str:
        return r.get(low[name], "") if name in low else ""

    for r in rows:
        _add(cw, cell(r, "ref"), cell(r, "target"), cell(r, "relation"), cell(r, "note"), cell(r, "url"))
    return cw


def _from_doc(spec: CrosswalkSpec, m: Manifest) -> Crosswalk:
    cw = Crosswalk(id=slug(spec.id), title=spec.title, origin="document")
    entry = m.by_id(spec.doc or "")
    if entry is None or not entry.is_markdown or not (m.root / entry.source).is_file():
        cw.source_label = "manifest"
        cw.warnings.append(f"manifest: crosswalk '{spec.id}' names document '{spec.doc}', which is not a listed markdown file")
        return cw
    cw.source_label = entry.title
    cw.source_href = SITE + site_path(entry)
    cw.source_file = entry.source
    _apply_meta(cw, {}, spec)
    try:
        md = (m.root / entry.source).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        cw.warnings.append(f"{entry.source}: not UTF-8 text; crosswalk '{spec.id}' is empty")
        return cw
    found = 0
    for t in tables(md):
        head = [c.replace("*", "").strip().lower() for c in t[0]]
        for want in spec.tables:
            key, target = str(want.get("key", "")).lower(), str(want.get("target", "")).lower()
            if not key or not target or head[:1] != [key] or target not in head:
                continue
            found += 1
            ti = head.index(target)
            ri = head.index(str(want["relation"]).lower()) if want.get("relation") and str(want["relation"]).lower() in head else None
            ni = head.index(str(want["note"]).lower()) if want.get("note") and str(want["note"]).lower() in head else None
            for cells in t[1:]:
                cells = cells + [""] * (len(head) - len(cells))
                _add(cw, m.tickets.strip(cells[0]), m.tickets.strip(cells[ti]), cells[ri] if ri is not None else "",
                     m.tickets.strip(cells[ni]) if ni is not None else "")
            break
    if not found:
        cw.warnings.append(f"{entry.source}: crosswalk '{spec.id}' found no table with the columns the manifest names")
    return cw


def _place_rows(cw: Crosswalk, place) -> None:
    """Each row goes under the catalogue reference it belongs to; its link is worked out."""
    unknown: list[str] = []
    for r in cw.rows:
        targets = place(r.ref_id) if place else [r.ref_id]
        if targets is None:
            if r.ref_id not in unknown:
                unknown.append(r.ref_id)
            continue
        if r.target and not r.url:
            r.url = cw.link_for(r.target)
        for target in targets:
            cw.cells.setdefault(target, []).append(r)
    if unknown:
        cw.warnings.append(f"{cw.source_label}: crosswalk '{cw.id}' uses references the clause catalogue does not know ({', '.join(unknown[:8])}{', ...' if len(unknown) > 8 else ''})")


def library_files() -> list[Path]:
    if not LIBRARY.is_dir():
        return []
    return sorted(p for p in LIBRARY.iterdir() if p.is_file() and p.suffix.lower() in DATA_SUFFIXES and not p.name.startswith(("_", ".")))


def load_crosswalks(m: Manifest, place=None) -> list[Crosswalk]:
    """Every crosswalk the site has, the default ones first. `place` maps a reference to
    the catalogue rows it shows on (or None when the catalogue has nothing for it)."""
    found: dict[str, Crosswalk] = {}
    extra_warnings: list[str] = []

    def take(cw: Crosswalk) -> None:
        # A later source replaces an earlier one with the same id; within one kind of
        # source the first file keeps the id and the second is reported.
        old = found.get(cw.id)
        if old is not None and old.origin == cw.origin:
            extra_warnings.append(f"{cw.source_label}: a second crosswalk with the id '{cw.id}'; left out")
            return
        found[cw.id] = cw

    by_stem = {slug(p.stem): p for p in library_files()}
    for wanted in m.crosswalk_library:
        path = by_stem.get(slug(wanted))
        if path is None:
            extra_warnings.append(f"manifest: crosswalk library has no entry '{wanted}' (it has: {', '.join(sorted(by_stem)) or 'none'})")
            continue
        take(_from_file(path, m, None, "library"))
    folder = m.data_dir / "crosswalks"
    claimed: dict[str, CrosswalkSpec] = {spec.file.lower(): spec for spec in m.crosswalks if spec.file}
    if folder.is_dir():
        for p in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
            if p.is_file() and p.suffix.lower() in DATA_SUFFIXES and not p.name.startswith(("_", ".")):
                take(_from_file(p, m, claimed.get(p.name.lower()), "site"))
    for spec in m.crosswalks:
        if spec.doc:
            take(_from_doc(spec, m))
        elif spec.file and not (folder / spec.file).is_file():
            extra_warnings.append(f"manifest: crosswalk '{spec.id}' names the file '{spec.file}', which is not in the crosswalks folder")

    out = [cw for cw in found.values()]
    for cw in out:
        _place_rows(cw, place)
    order = {slug(i): n for n, i in enumerate(m.crosswalk_default)}
    for wanted in m.crosswalk_default:
        if slug(wanted) not in found:
            extra_warnings.append(f"manifest: the default crosswalk '{wanted}' is not one the site has")
    live = [cw for cw in out if cw.rows]
    cap = m.crosswalk_max or 3                  # no limit: still show only the first few by default
    for cw in live:
        cw.default = cw.id in order and (not m.crosswalk_max or order[cw.id] < cap)
    if live and not any(cw.default for cw in live):
        for cw in sorted(live, key=lambda c: c.title.lower())[:cap]:
            cw.default = True                   # nothing chosen: show the first few rather than an empty table
    out.sort(key=lambda c: (order.get(c.id, len(order)), c.title.lower()))
    if out:
        out[0].warnings = extra_warnings + out[0].warnings
    elif extra_warnings:
        out.append(Crosswalk(id="none", title="", warnings=extra_warnings))
    return out
