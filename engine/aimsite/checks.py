"""Checks over the rendered pages: no licensed standards text, no ticket numbers, no bare
inventory codes, no dashes the sources do not carry, and readable contrast."""
from __future__ import annotations

import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from .documents import Document
from .manifest import Manifest
from .text import TicketFilter

NGRAM = 12
DASH = re.compile("[\u2013\u2014]")
DASH_RUN = re.compile("[\u2013\u2014]+")
TAG = re.compile(r"<[^>]+>")
SCRIPT = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.S)
WORD = re.compile(r"[a-z0-9]+")
# Runs are compared over letters only: a control number plus its title is a citation, not
# reproduced text, and must not reach twelve words on the strength of its digits.
LETTERS = re.compile(r"[a-z]+")
READABLE = (".md", ".txt", ".xlsx")
UNIT_TAGS = {"tr", "p", "li", "dd", "dt", "summary", "h1", "h2", "h3", "h4", "h5", "h6", "caption", "figcaption"}
SKIP_TAGS = {"script", "style"}


def load_pages(site_dir: Path) -> dict[str, str]:
    site_dir = Path(site_dir)
    return {p.relative_to(site_dir).as_posix(): p.read_text(encoding="utf-8", errors="ignore") for p in sorted(site_dir.rglob("*.html"))}


def _text(html: str) -> str:
    return TAG.sub(" ", SCRIPT.sub(" ", html))


def _words(text: str) -> list[str]:
    return LETTERS.findall(text.lower())


def _xlsx_strings(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.startswith("xl/sharedStrings")]
            out = []
            for n in names:
                root = ElementTree.fromstring(z.read(n))
                for el in root.iter():
                    if el.tag.endswith("}t") and el.text:
                        out.append(el.text)
            return "\n".join(out)
    except (zipfile.BadZipFile, OSError, ElementTree.ParseError):
        return ""


def _iso_ngrams(iso_dirs: list[Path]) -> tuple[dict[tuple[str, ...], str], list[Path]]:
    """Twelve-word runs from every readable file, and the folders that had nothing readable."""
    grams: dict[tuple[str, ...], str] = {}
    unread: list[Path] = []
    for d in iso_dirs:
        d = Path(d)
        if not d.is_dir():
            continue
        before = len(grams)
        any_file = False
        for p in sorted(d.rglob("*")):
            if not p.is_file():
                continue
            any_file = True
            suffix = p.suffix.lower()
            if suffix in (".md", ".txt"):
                units = re.split(r"\n\s*\n", p.read_text(encoding="utf-8", errors="ignore"))
            elif suffix == ".xlsx":
                units = _xlsx_strings(p).split("\n")
            else:
                continue
            # A run never spans two cells or two paragraphs: short titles listed in
            # sequence (a table of contents) are not the text of the standard.
            for unit in units:
                w = _words(unit)
                for i in range(len(w) - NGRAM + 1):
                    grams.setdefault(tuple(w[i:i + NGRAM]), p.name)
        if any_file and len(grams) == before:
            unread.append(d)
    return grams, unread


def check_no_iso_text(pages: dict[str, str], iso_dirs: list[Path], root: Path | None = None) -> list[str]:
    """Any twelve-word sequence from a licensed standards folder found in a page. The
    files are read only for this comparison and never copied. A folder that holds only
    files the check cannot read (a PDF, say) is reported, so nobody assumes it is covered."""
    grams, unread = _iso_ngrams(iso_dirs)
    found: list[str] = []
    for d in unread:
        try:
            name = d.relative_to(root).as_posix() if root else d.name
        except ValueError:
            name = d.name
        found.append(f"{name}: the copy check cannot read anything in this folder (it reads {', '.join(READABLE)}), so its text is not being checked for")
    if not grams:
        return found
    for rel, html in pages.items():
        w = _words(_text(html))
        for i in range(len(w) - NGRAM + 1):
            hit = grams.get(tuple(w[i:i + NGRAM]))
            if hit:
                found.append(f"{rel}: contains text from {hit} (starting '{' '.join(w[i:i + 6])}')")
                break
    return found


def check_no_tickets(pages: dict[str, str], tickets: TicketFilter) -> list[str]:
    found: list[str] = []
    if not tickets.pattern:
        return found
    for rel, html in pages.items():
        hits = tickets.find(html)
        if hits:
            found.append(f"{rel}: ticket number shown ({', '.join(sorted(set(hits)))})")
    return found


class _Units(HTMLParser):
    """The text of a page split into the units a reader takes in at once: a table row, or
    else the innermost paragraph, list item, heading or definition."""

    def __init__(self) -> None:
        super().__init__()
        self.units: list[str] = []
        self._stack: list[list] = []       # [tag, text parts]
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag in UNIT_TAGS and not any(t == "tr" for t, _ in self._stack):
            self._stack.append([tag, []])

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                for _, parts in self._stack[i:]:
                    text = " ".join("".join(parts).split())
                    if text:
                        self.units.append(text)
                del self._stack[i:]
                break

    def handle_data(self, data):
        if self._skip:
            return
        if self._stack:
            self._stack[-1][1].append(data + " ")
        elif data.strip():
            self.units.append(" ".join(data.split()))


def text_units(html: str) -> list[str]:
    p = _Units()
    p.feed(html)
    p.close()
    return p.units + [" ".join("".join(parts).split()) for _, parts in p._stack if "".join(parts).strip()]


def bare_codes(html: str, code: re.Pattern, tool_words: list[str]) -> list[str]:
    """Inventory codes that never appear on the page beside a tool name. A code is
    introduced once per page: any unit that carries it with a tool name covers it."""
    tools = [t.lower() for t in tool_words]
    introduced: set[str] = set()
    seen: list[str] = []
    for unit in text_units(html):
        codes = code.findall(unit)
        if not codes:
            continue
        if any(t in unit.lower() for t in tools):
            introduced.update(codes)
        for c in codes:
            if c not in seen:
                seen.append(c)
    return [c for c in seen if c not in introduced]


def check_bare_codes(pages: dict[str, str], code_pattern: str | None, tool_words: list[str]) -> list[str]:
    if not code_pattern or not tool_words:
        return []
    try:
        code = re.compile(code_pattern)
    except re.error as exc:
        return [f"manifest: the inventory code pattern is not a valid expression ({exc})"]
    found: list[str] = []
    for rel, html in pages.items():
        if not code.search(html):
            continue
        bare = bare_codes(html, code, tool_words)
        if bare:
            found.append(f"{rel}: inventory code without a tool name nearby ({', '.join(bare)})")
    return found


def _dash_pairs(text: str) -> list[tuple[str, str]]:
    """Two keys per dash: the dash with the two words before it, and with the two words
    after it. A page dash is allowed when either side matches a source, because markdown
    rendering can swallow a word on one side (a list number, say)."""
    pairs = []
    for m in DASH_RUN.finditer(text):
        before = WORD.findall(text[max(0, m.start() - 40):m.start()].lower())[-2:]
        after = WORD.findall(text[m.end():m.end() + 40].lower())[:2]
        pairs.append(("B" + m.group(0)[0] + "|" + " ".join(before), "A" + m.group(0)[0] + "|" + " ".join(after)))
    return pairs


def _dash_keys(text: str) -> set[str]:
    return {k for pair in _dash_pairs(text) for k in pair}


def check_dashes(pages: dict[str, str], docs: dict[str, Document], m: Manifest, extra_sources: list[Path] = ()) -> list[str]:
    """Em or en dashes in a page's text that no source carries: those came from the
    engine or its templates, and house style allows none."""
    dashed = {rel: html for rel, html in pages.items() if DASH.search(html)}
    if not dashed:
        return []
    allowed_global: set[str] = set()
    per_doc: dict[str, set[str]] = {}
    sources = [(d.entry.id, m.root / d.entry.source) for d in docs.values()]
    sources += [(None, m.root / m.index_source), (None, m.root / m.open_items_source), (None, m.config_path)]
    sources += [(None, Path(p)) for p in extra_sources]
    for doc_id, src in sources:
        try:
            keys = _dash_keys(src.read_text(encoding="utf-8", errors="ignore")) if src.is_file() else set()
        except OSError:
            keys = set()
        if doc_id:
            per_doc[doc_id] = keys
        allowed_global |= keys
    found: list[str] = []
    for rel, html in dashed.items():
        pairs = _dash_pairs(_text(html))
        doc_id = rel[5:-5] if rel.startswith("docs/") else None
        allowed = per_doc[doc_id] if doc_id in per_doc else allowed_global
        # A document page also shows other documents' titles (sidebar, cited by).
        stray = [p for p in pairs if p[0] not in allowed and p[1] not in allowed
                 and p[0] not in allowed_global and p[1] not in allowed_global] if doc_id in per_doc else \
                [p for p in pairs if p[0] not in allowed and p[1] not in allowed]
        if stray:
            found.append(f"{rel}: {len(stray)} dash(es) not in the source document")
    return found


def _hex(c: str) -> tuple[float, float, float]:
    c = c.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _lum(c: str) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in _hex(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    a, b = _lum(fg), _lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _vars(block: str) -> dict[str, str]:
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block)}


_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def check_contrast(css_path: Path) -> list[str]:
    """Body text, quiet text and link text against both surfaces, in both themes."""
    css_path = Path(css_path)
    if not css_path.is_file():
        return [f"{css_path.name} was not found, so contrast was not checked"]
    css = css_path.read_text(encoding="utf-8")
    light_m = re.search(r":root\s*\{(.*?)\}", css, re.S)
    dark_m = re.search(r":root\[data-theme=\"dark\"\]\s*\{(.*?)\}", css, re.S)
    light = _vars(light_m.group(1)) if light_m else {}
    dark = {**light, **(_vars(dark_m.group(1)) if dark_m else {})}
    problems: list[str] = []
    for theme, v in (("light", light), ("dark", dark)):
        for bg in ("--paper", "--wash"):
            back = v.get(bg)
            if not v.get("--text") or not back:
                problems.append(f"{theme}: --text or {bg} is not defined")
                continue
            for fg_name in ("--text", "--text-soft", "--link"):
                fg = v.get(fg_name)
                if not fg or not _HEX.match(fg) or not _HEX.match(back):
                    continue
                ratio = contrast_ratio(fg, back)
                if ratio < 4.5:
                    problems.append(f"{theme}: {fg_name} on {bg} is {ratio:.2f}:1, below 4.5:1")
    return problems


def run_checks(m: Manifest, pages: dict[str, str], docs: dict[str, Document], css_path: Path,
               extra_sources: list[Path] = (), derived: dict[str, str] | None = None) -> list[str]:
    """`derived` maps a page built from one source (the overview from the index, a
    register from its document) to that source, so a finding names the file to fix."""
    source_of = {f"docs/{d.entry.id}.html": d.entry.source for d in docs.values()}
    source_of.update(derived or {})
    findings: list[str] = []
    findings += check_no_iso_text(pages, m.iso_dirs, m.root)
    findings += check_no_tickets(pages, m.tickets)
    by_source: dict[str, tuple[list[str], list[str]]] = {}
    for f in check_bare_codes(pages, m.code_pattern, m.tool_words):
        page, _, rest = f.partition(": ")
        src = source_of.get(page)
        if not src:
            findings.append(f)
            continue
        codes, seen_on = by_source.setdefault(src, ([], []))
        for c in rest[rest.rfind("(") + 1:rest.rfind(")")].split(", "):
            if c not in codes:
                codes.append(c)
        seen_on.append(page)
    for src, (codes, seen_on) in by_source.items():
        findings.append(f"{src}: inventory code without a tool name nearby ({', '.join(codes)}) (seen on {', '.join(seen_on)})")
    findings += check_dashes(pages, docs, m, extra_sources)
    findings += [f"{Path(css_path).name}: {p}" for p in check_contrast(css_path)]
    return findings
