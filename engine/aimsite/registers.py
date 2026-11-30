"""Registers: named tables the site shows with status marks, counts and links.

A register's rows come from a CSV, YAML or JSON file in the data folder, or from a table
that already sits inside a listed markdown document (found by its header row and only
ever read). The same renderer serves a Statement of Applicability, a register of AI
systems, a risk register, a corrective-action log or any other table."""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .clauses import clause_refs, slug
from .documents import SITE, inline_html, site_path, src_token
from .header import tables
from .manifest import STATUS_WORDS, Entry, Manifest, RegisterSpec

KIND_DEFAULTS = {
    "soa": {"match": ["Control"], "status_column": "Implementation status"},
    "systems": {"status_column": "Status"},
    "risks": {"status_column": "Status"},
    "actions": {"status_column": "Status"},
    "table": {"status_column": "Status"},
}
DATA_SUFFIXES = (".csv", ".yaml", ".yml", ".json")
_TAGS = re.compile(r"(<[^>]+>)")


@dataclass
class RegRow:
    id: str
    cells: list[str]                 # inline HTML, one per column
    colour: str = "none"
    status: str = ""
    missing: list[str] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)
    maps: list[dict] = field(default_factory=list)


@dataclass
class Register:
    spec: RegisterSpec
    columns: list[str] = field(default_factory=list)
    rows: list[RegRow] = field(default_factory=list)
    counts: list[tuple[str, str, int]] = field(default_factory=list)     # label, colour, n
    status_index: int | None = None
    source_label: str = ""
    source_href: str = ""
    warnings: list[str] = field(default_factory=list)
    href: str = ""

    @property
    def missing_total(self) -> int:
        return sum(1 for r in self.rows if r.missing)


def read_data_file(path: Path) -> tuple[dict, list[str], list[dict[str, str]], list[str]]:
    """A data file as (meta, columns, rows, problems).

    CSV: lines that start with '#' before the header row are `# key: value` meta lines.
    YAML or JSON: either a list of rows, or a mapping with a `rows` list and any other
    keys as meta. Rows shorter or longer than the header are kept, never fatal."""
    path = Path(path)
    problems: list[str] = []
    meta: dict = {}
    suffix = path.suffix.lower()
    if suffix == ".csv":
        text = path.read_text(encoding="utf-8-sig")
        body: list[str] = []
        for line in text.splitlines():
            if not body and line.lstrip().startswith("#"):
                key, _, value = line.lstrip()[1:].partition(":")
                if key.strip() and value.strip():
                    meta[key.strip().lower()] = value.strip()
                continue
            body.append(line)
        reader = csv.reader(io.StringIO("\n".join(body)))
        table = [r for r in reader if any(c.strip() for c in r)]
        if not table:
            return meta, [], [], problems
        columns = [c.strip() for c in table[0]]
        rows: list[dict[str, str]] = []
        for n, r in enumerate(table[1:], start=2):
            if len(r) > len(columns):
                problems.append(f"row {n} has {len(r)} cells for {len(columns)} columns; the extra cells are not shown")
            rows.append({c: (r[i].strip() if i < len(r) else "") for i, c in enumerate(columns)})
        return meta, columns, rows, problems
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if suffix in (".yaml", ".yml") else json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        raw_rows = data.get("rows") or data.get("items") or data.get("data") or []
        meta = {str(k).lower(): v for k, v in data.items() if k not in ("rows", "items", "data")}
    else:
        raw_rows = data or []
    rows = []
    columns = []
    for n, r in enumerate(raw_rows, start=1):
        if not isinstance(r, dict):
            problems.append(f"entry {n} is not a set of named values; left out")
            continue
        row = {str(k): "" if v is None else str(v) for k, v in r.items()}
        rows.append(row)
        for k in row:
            if k not in columns:
                columns.append(k)
    return meta, columns, rows, problems


def find_table(md: str, match: list[str]) -> tuple[list[str], list[list[str]], int]:
    """The first table whose header row opens with the given cells (case ignored), as
    (columns, rows, how many tables matched)."""
    want = [c.strip().lower() for c in match]
    hits = []
    for t in tables(md):
        head = [c.replace("*", "").strip() for c in t[0]]
        if want and [h.lower() for h in head[:len(want)]] == want:
            hits.append((head, t[1:]))
    if not hits:
        return [], [], 0
    return hits[0][0], hits[0][1], len(hits)


def status_colour(text: str, status_map: dict[str, list[str]]) -> str:
    low = re.sub(r"<[^>]+>", "", text).strip().lower().strip("*")
    if not low:
        return "none"
    words = status_map or STATUS_WORDS
    best, best_len = "none", 0
    for colour, names in words.items():
        for name in names:
            whole = low.startswith(name) and (len(low) == len(name) or not low[len(name)].isalnum())
            if whole and len(name) > best_len:
                best, best_len = colour, len(name)
    return best


def _basenames(m: Manifest) -> dict[str, Entry]:
    """File name to entry, for the names that belong to exactly one page."""
    seen: dict[str, Entry | None] = {}
    for e in m.link_targets.values():
        name = e.source.rsplit("/", 1)[-1].lower()
        seen[name] = None if name in seen else e
    return {k: v for k, v in seen.items() if v is not None}


def autolink(html: str, names: dict[str, Entry], pattern: re.Pattern | None, links_out: list[str] | None = None) -> str:
    """A bare file name of a listed document, written in a cell, becomes a link to its
    page. Text already inside a link or code span is left alone."""
    if not pattern:
        return html
    out: list[str] = []
    depth = 0
    for part in _TAGS.split(html):
        if part.startswith("<"):
            low = part.lower()
            if low.startswith(("<a ", "<a>", "<code")):
                depth += 1
            elif low.startswith(("</a", "</code")):
                depth = max(0, depth - 1)
            out.append(part)
            continue
        if depth:
            out.append(part)
            continue

        def repl(match: re.Match) -> str:
            e = names[match.group(2).lower()]
            if links_out is not None and e.id not in links_out:
                links_out.append(e.id)
            return f'<a href="{SITE}{site_path(e)}">{match.group(0)}</a>'

        out.append(pattern.sub(repl, part))
    return "".join(out)


def _name_pattern(names: dict[str, Entry]) -> re.Pattern | None:
    if not names:
        return None
    alt = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<![\w/.-])((?:[\w.-]+/)*)({alt})(?![\w-])", re.I)


def _spec_with_defaults(spec: RegisterSpec) -> RegisterSpec:
    d = KIND_DEFAULTS.get(spec.kind, {})
    if not spec.match and d.get("match"):
        spec.match = list(d["match"])
    if not spec.status_column and d.get("status_column"):
        spec.status_column = d["status_column"]
    return spec


def load_register(spec: RegisterSpec, m: Manifest, href: str) -> Register:
    spec = _spec_with_defaults(spec)
    spec.title = m.fill(spec.title, "manifest")
    spec.intro = m.fill(spec.intro, "manifest") if spec.intro else spec.intro
    reg = Register(spec=spec, href=href)
    where = f"register '{spec.id}'"
    columns: list[str] = []
    raw_rows: list[list[str]] = []
    cell_entry: Entry
    if spec.doc:
        entry = m.by_id(spec.doc)
        if entry is None or not entry.is_markdown or not (m.root / entry.source).is_file():
            reg.warnings.append(f"manifest: {where} names document '{spec.doc}', which is not a listed markdown file")
            return reg
        try:
            md = m.fill((m.root / entry.source).read_text(encoding="utf-8"), entry.source)
        except UnicodeDecodeError:
            reg.warnings.append(f"{entry.source}: not UTF-8 text; {where} is empty")
            return reg
        columns, raw_rows, hits = find_table(md, spec.match)
        if not columns:
            reg.warnings.append(f"{entry.source}: {where} found no table whose header starts with {', '.join(spec.match) or '(nothing given)'}")
            return reg
        if hits > 1:
            reg.warnings.append(f"{entry.source}: {where} matches {hits} tables; the first is shown")
        for n, r in enumerate(raw_rows, start=1):
            if len(r) != len(columns):
                reg.warnings.append(f"{entry.source}: {where} row {n} has {len(r)} cells for {len(columns)} columns")
        raw_rows = [(r + [""] * len(columns))[:len(columns)] for r in raw_rows]
        cell_entry = entry
        reg.source_label = entry.title
        reg.source_href = SITE + site_path(entry)
    elif spec.file:
        path = m.data_dir / spec.file
        rel = _rel(path, m)
        if not path.is_file():
            return reg                          # no data yet: the page simply does not appear
        try:
            _, columns, dict_rows, problems = read_data_file(path)
        except (ValueError, UnicodeDecodeError, yaml.YAMLError, csv.Error) as exc:
            reg.warnings.append(f"{rel}: could not be read ({exc}); {where} is empty")
            return reg
        reg.warnings += [f"{rel}: {p}" for p in problems]
        raw_rows = [[m.fill(r.get(c, ""), rel) for c in columns] for r in dict_rows]
        cell_entry = Entry(id=spec.id, title=spec.title, group="", source=rel)
        reg.source_label = rel
        reg.source_href = src_token(rel)
    else:
        return reg

    reg.columns = columns
    low = [c.lower() for c in columns]
    if spec.status_column and spec.status_column.lower() in low:
        reg.status_index = low.index(spec.status_column.lower())
    key_index = low.index(spec.key_column.lower()) if spec.key_column and spec.key_column.lower() in low else 0
    required = [(low.index(c.lower()), c) for c in spec.required if c.lower() in low]
    for c in spec.required:
        if c.lower() not in low:
            reg.warnings.append(f"manifest: {where} requires a column '{c}' that the table does not have")
    names = _basenames(m)
    pattern = _name_pattern(names)
    taken: set[str] = set()
    tally: dict[str, list] = {}
    for cells in raw_rows:
        html_cells = [autolink(m.tickets.strip(inline_html(c, cell_entry, m)), names, pattern) for c in cells]
        key_text = re.sub(r"<[^>]+>", "", html_cells[key_index]) if html_cells else ""
        row_id, n = slug(key_text), 2
        while row_id in taken:
            row_id, n = f"{slug(key_text)}-{n}", n + 1
        taken.add(row_id)
        row = RegRow(id=row_id, cells=html_cells, refs=clause_refs(key_text) if spec.kind == "soa" or spec.by_ref else [])
        if reg.status_index is not None:
            row.status = re.sub(r"<[^>]+>", "", html_cells[reg.status_index]).strip()
            row.colour = status_colour(row.status, spec.status_map)
            if row.status:
                tally.setdefault(row.status.lower(), [row.status, row.colour, 0])[2] += 1
        row.missing = [name for i, name in required if not cells[i].strip()]
        reg.rows.append(row)
    order = {"green": 0, "amber": 1, "red": 2, "grey": 3, "none": 4}
    reg.counts = sorted(((label, colour, n) for label, colour, n in tally.values()), key=lambda c: (order.get(c[1], 9), -c[2], c[0]))
    for name in {x for r in reg.rows for x in r.missing}:
        n = sum(1 for r in reg.rows if name in r.missing)
        reg.warnings.append(f"{reg.source_label}: {where} has {n} row{'s' if n != 1 else ''} with no {name}")
    return reg


def _rel(path: Path, m: Manifest) -> str:
    try:
        return Path(path).resolve().relative_to(m.root).as_posix()
    except ValueError:
        return Path(path).name


def inventory_spec(m: Manifest) -> RegisterSpec | None:
    """The register of AI systems: the one the manifest declares with kind `systems`, or
    else an export named inventory.csv, .yaml or .json in the data folder."""
    declared = next((r for r in m.registers if r.kind == "systems"), None)
    if declared:
        return declared
    for name in ("inventory.csv", "inventory.yaml", "inventory.yml", "inventory.json"):
        if (m.data_dir / name).is_file():
            return RegisterSpec(id="inventory", title=m.inventory_label, kind="systems", file=name)
    return None


def load_registers(m: Manifest) -> tuple[Register | None, list[Register]]:
    """(the AI system register or None, every other register that has rows)."""
    inv_spec = inventory_spec(m)
    inventory = load_register(inv_spec, m, "inventory.html") if inv_spec else None
    if inventory is not None and inventory.columns and not any("name" in c.lower() for c in inventory.columns):
        inventory.warnings.append(f"{inventory.source_label}: the inventory has no column named like 'name' (columns: {', '.join(inventory.columns)})")
    others = []
    for spec in m.registers:
        if inv_spec is not None and spec is inv_spec:
            continue
        others.append(load_register(spec, m, f"registers/{spec.id}.html"))
    return inventory, others
