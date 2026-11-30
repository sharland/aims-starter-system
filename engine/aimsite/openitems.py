"""The open items file: canonical sources, open items, the sign-off queue, the rest."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date

import markdown

from .documents import MD_CONFIG, MD_EXTENSIONS, rewrite_links, wrap_tables
from .header import DATE_IN_TEXT, parse_date, tables
from .manifest import Entry, Manifest

RESOLVED_PREFIXES = ("Approved", "Done", "Closed", "Not approved")
H_SOURCES = "canonical sources"
H_ITEMS = "open items"


@dataclass
class OpenItem:
    id: str
    html: str
    due: date | None


@dataclass
class QueueRow:
    id: str
    amendment_html: str
    state_html: str
    needed_by_text: str
    needed_by: date | None
    resolved: bool


@dataclass
class OpenItems:
    sources: list[dict[str, str]]
    items: list[OpenItem]
    queue: list[QueueRow]
    rest_html: str
    updated: date | None
    warnings: list[str] = field(default_factory=list)
    queue_intro_html: str = ""
    queue_heading: str = ""
    has_queue: bool = False


def stable_id(prefix: str, text: str, taken: set[str], m: Manifest | None = None) -> str:
    """An id derived from the row's own text, so it survives rows being closed, added or
    reordered (a positional id would not). Rewording a row gives it a new id, which is
    right: anything attached to the old wording should not silently transfer."""
    if m is not None:
        text = m.tickets.strip(text)
    plain = " ".join(text.replace("*", "").split()).lower()
    base = f"{prefix}-{hashlib.sha1(plain.encode('utf-8')).hexdigest()[:8]}"
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    taken.add(out)
    return out


def _first_date(text: str) -> date | None:
    m = DATE_IN_TEXT.search(text)
    return parse_date(m.group(1)) if m else None


def _entry(m: Manifest) -> Entry:
    return m.by_source(m.open_items_source) or Entry(id="open-items", title="Open items", group="", source=m.open_items_source)


def _render(md_text: str, m: Manifest, inline: bool) -> str:
    html = markdown.markdown(md_text, extensions=MD_EXTENSIONS, extension_configs=MD_CONFIG)
    if inline and html.startswith("<p>") and html.endswith("</p>") and html.count("<p>") == 1:
        html = html[3:-4]
    html, _ = rewrite_links(html, _entry(m), m)
    html = m.tickets.strip(html)
    return html if inline else wrap_tables(html)


def _sections(md: str) -> list[tuple[str, str]]:
    """(heading, body) pairs for each '## ' section; the preamble has heading ''."""
    parts = re.split(r"^## (.*)$", md, flags=re.M)
    out = [("", parts[0])]
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out


def _table_rows(body: str) -> tuple[list[str], list[list[str]], str, str]:
    """Header names, rows, the text before the table and the text after it."""
    lines = body.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip().startswith("|")), None)
    if start is None:
        return [], [], body, ""
    end = start
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    table = tables("\n".join(lines[start:end]))
    if not table:
        return [], [], body, ""
    head = [c.strip() for c in table[0][0]]
    rows = [r + [""] * (len(head) - len(r)) for r in table[0][1:]]
    return head, rows, "\n".join(lines[:start]), "\n".join(lines[end:])


def _col(head: list[str], name: str) -> int | None:
    low = [h.lower() for h in head]
    return low.index(name) if name in low else None


def parse_open_items(md: str, m: Manifest) -> OpenItems:
    source = m.open_items_source
    warnings: list[str] = []
    md = m.fill(md, source, warnings)
    updated = None
    um = re.search(r"\bUpdated (\d{1,2} \w+ \d{4})", md)
    if um:
        updated = parse_date(um.group(1))
    sources: list[dict[str, str]] = []
    items: list[OpenItem] = []
    queue: list[QueueRow] = []
    rest_md = ""
    queue_intro = ""
    queue_heading = ""
    seen_queue = False
    for heading, body in _sections(md):
        low = heading.lower()
        if not heading:
            continue                              # the preamble: title and the Updated line
        if low.startswith(H_SOURCES):
            head, rows, _, _ = _table_rows(body)
            for r in rows:
                sources.append({h: _render(c, m, inline=True) for h, c in zip(head, r) if h.lower() != "ticket"})
        elif low.startswith(H_ITEMS):
            head, rows, _, _ = _table_rows(body)
            item_col = _col(head, "item")
            due_col = _col(head, "due")
            if item_col is None:
                warnings.append(f"{source}: open items table has no Item column")
                continue
            taken: set[str] = set()
            for r in rows:
                due = _first_date(r[due_col]) if due_col is not None else None
                items.append(OpenItem(stable_id("item", r[item_col], taken, m), _render(r[item_col], m, inline=True), due))
        elif not seen_queue and m.queue_heading and low.startswith(m.queue_heading):
            seen_queue = True
            queue_heading = m.tickets.strip(heading)
            head, rows, before, after = _table_rows(body)
            queue_intro = _render(before, m, inline=False) if before.strip() else ""
            a_col, s_col, n_col = _col(head, "amendment"), _col(head, "state"), _col(head, "needed by")
            if a_col is None or s_col is None:
                warnings.append(f"{source}: sign-off queue table lacks Amendment or State columns")
            else:
                taken_q: set[str] = set()
                for r in rows:
                    state = r[s_col]
                    plain = state.replace("*", "").strip()
                    needed_text = r[n_col].strip() if n_col is not None else ""
                    queue.append(QueueRow(
                        id=stable_id("queue", r[a_col], taken_q, m),
                        amendment_html=_render(r[a_col], m, inline=True),
                        state_html=_render(state, m, inline=True),
                        needed_by_text=m.tickets.strip(needed_text),
                        needed_by=_first_date(needed_text),
                        resolved=plain.startswith(RESOLVED_PREFIXES),
                    ))
            rest_md += "\n\n" + after
        else:
            # Any other section is shown as written, after the tables, wherever it sits
            # in the file. Nothing in the file is dropped.
            rest_md += f"\n\n## {heading}\n{body}"
    rest_html = _render(rest_md, m, inline=False) if rest_md.strip() else ""
    return OpenItems(sources, items, queue, rest_html, updated, warnings, queue_intro, queue_heading, seen_queue)
