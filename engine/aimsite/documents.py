"""Documents: markdown to HTML, link rewriting, headings and sections."""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit

import markdown

from .header import Header, latest_change, parse_header
from .manifest import Entry, Manifest, is_excluded
from .text import dangling_after_strip

MD_EXTENSIONS = ["tables", "fenced_code", "toc", "attr_list"]
MD_CONFIG = {"toc": {"anchorlink": False, "toc_depth": "2-3"}}

# Links are stored with one of two markers in place of a path prefix, so that parsed HTML
# is the same on every machine and at every page depth. Each page resolves them when it
# is written (resolve_links):
#   SITE  the way back to the site's own root, for links to other pages
#   SRC   a file in the folder, by its path from the folder root
SITE = "@@SITE@@/"
SRC = "@@SRC@@/"
_ATTR = re.compile(r'\b(href|src)="([^"]*)"')
_SRC_ANCHOR = re.compile(r'<a\b[^>]*\bhref="@@SRC@@/([^"#]*)(#[^"]*)?"[^>]*>(.*?)</a>', re.S)
_SRC_ATTR = re.compile(r'\b(href|src)="@@SRC@@/([^"#]*)(#[^"]*)?"')


@dataclass
class Section:
    anchor: str
    heading: str
    text: str


@dataclass
class Document:
    entry: Entry
    title: str
    header: Header
    html: str
    headings: list[tuple[int, str, str]]
    links_out: list[str]
    sections: list[Section]
    latest_change: str | None
    content_hash: str
    warnings: list[str] = field(default_factory=list)
    body_hash: str = ""            # the title and text without the header table


def site_path(entry) -> str:
    return f"docs/{entry.id}.html"


def src_token(source: str) -> str:
    """The stored form of a link to a file in the folder."""
    return SRC + quote(source.replace("\\", "/"))


def _split_title_and_body(md: str, drop_header: bool, company_line: str | None = None) -> tuple[str, str]:
    """The first '# ' heading is the title. The header table, the company line and any
    horizontal rule before the first '## ' are dropped; intro paragraphs are kept."""
    lines = md.splitlines()
    title = ""
    start = 0
    fenced = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced and line.startswith("# "):
            title = line[2:].strip()
            start = i + 1
            break
    if not drop_header:
        return title, "\n".join(lines[start:])
    first_section = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    pre: list[str] = []
    in_table = False
    table_done = False
    for line in lines[start:first_section]:
        s = line.strip()
        if s == "---" or (company_line and s == company_line.strip()):
            continue
        if s.startswith("|") and not table_done:
            in_table = True
            continue
        if in_table and not s.startswith("|"):
            in_table = False
            table_done = True
        pre.append(line)
    return title, "\n".join(pre + lines[first_section:])


def link_targets(m: Manifest, extra: list[Entry] = ()) -> dict[Path, Entry]:
    """Resolved source path to entry, for every page the site renders. Built once per
    build and kept on the manifest (resolving every path on every call cost most of a
    build)."""
    by_path: dict[Path, Entry] = {}
    for other in list(m.entries) + list(extra):
        if other.source and not other.scan:
            by_path[(m.root / other.source).resolve()] = other
    m.link_targets = by_path
    return by_path


def rewrite_links(html: str, entry: Entry, m: Manifest, warnings: list[str] | None = None) -> tuple[str, list[str]]:
    """Relative hrefs and image sources: one that names a listed document becomes a site
    link; any other becomes a link to the file by its path in the folder. Absolute,
    mailto and in-page references are untouched."""
    base = (m.root / entry.source).parent if entry.source else m.root
    by_path = m.link_targets or link_targets(m)
    out: list[str] = []

    def repl(match: re.Match) -> str:
        attr, href = match.group(1), match.group(2)
        parts = urlsplit(href)
        if parts.scheme or href.startswith(("#", "//", SITE, SRC)):
            return match.group(0)
        path_part, anchor = (href.split("#", 1) + [""])[:2]
        if not path_part:
            return match.group(0)
        resolved = (base / PurePosixPath(unquote(path_part)).as_posix()).resolve()
        target = by_path.get(resolved) if attr == "href" else None
        if target is not None:
            if target.id not in out:
                out.append(target.id)
            new = SITE + site_path(target)
        else:
            try:
                new = src_token(resolved.relative_to(m.root).as_posix())
            except ValueError:
                if warnings is not None:
                    warnings.append(f"{entry.source}: link '{href}' points outside the folder; left as written")
                return match.group(0)
        return f'{attr}="{new}{"#" + anchor if anchor else ""}"'

    return _ATTR.sub(repl, html), out


class LinkResolver:
    """Turns the stored markers into real links for one build: where the folder root is
    from the site, which mode source links are in, and which files were asked for."""

    def __init__(self, m: Manifest, out_dir: Path, mode: str | None = None) -> None:
        self.m = m
        self.mode = mode or m.source_links
        self.out_dir = Path(out_dir)
        self.used: set[str] = set()         # files to copy into files/
        try:
            up = os.path.relpath(m.root, self.out_dir).replace("\\", "/")
            self.to_root = "" if up == "." else quote(up) + "/"
        except ValueError:                  # another drive: no relative path exists
            self.to_root = m.root.as_uri() + "/"
        self._absolute = "://" in self.to_root

    def _copyable(self, rel: str) -> bool:
        """Only files under the content folder, outside every excluded folder, are ever
        copied into the site, so a licensed text can never be published by a link."""
        m = self.m
        if m.content and not (rel == m.content or rel.startswith(m.content + "/")):
            return False
        return not is_excluded(m, rel) and (m.root / rel).is_file()

    def shows_source(self, entry: Entry) -> bool:
        """Whether a page offers a link to its own source file."""
        if not entry.source or self.mode == "none":
            return False
        if self.mode == "copy":
            return not entry.is_markdown and self._copyable(entry.source)
        return True

    def resolve(self, html: str, rel: str) -> str:
        html = html.replace(SITE, rel)
        if SRC not in html:
            return html
        if self.mode == "relative":
            prefix = self.to_root if self._absolute else rel + self.to_root
            return html.replace(SRC, prefix)

        def attr(match: re.Match) -> str:
            path = unquote(match.group(2))
            if self._copyable(path) and not (self.mode == "copy" and match.group(1) == "href" and path.lower().endswith(".md")):
                self.used.add(path)
                return f'{match.group(1)}="{rel}files/{quote(path)}{match.group(3) or ""}"'
            return match.group(0)

        def anchor(match: re.Match) -> str:
            path = unquote(match.group(1))
            keep = self.mode == "copy" and self._copyable(path) and not path.lower().endswith(".md")
            return match.group(0) if keep else match.group(3)

        html = _SRC_ANCHOR.sub(anchor, html)      # links that cannot be kept become plain text
        html = _SRC_ATTR.sub(attr, html)          # kept links and every image point into files/
        return html.replace(SRC, "#")


def _inline(md_text: str, entry: Entry, m: Manifest, links_out: list[str]) -> str:
    """A header cell as inline HTML: markdown rendered, links rewritten, tickets removed."""
    html = inline_html(md_text, entry, m, links_out)
    return m.tickets.strip(html)


def inline_html(md_text: str, entry: Entry, m: Manifest, links_out: list[str] | None = None) -> str:
    """A cell or a line as inline HTML with its links rewritten."""
    html = markdown.markdown(md_text)
    if html.startswith("<p>") and html.endswith("</p>") and html.count("<p>") == 1:
        html = html[3:-4]
    html, ids = rewrite_links(html, entry, m)
    if links_out is not None:
        for i in ids:
            if i not in links_out:
                links_out.append(i)
    return html


class _Walker(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.headings: list[tuple[int, str, str]] = []
        self.sections: list[Section] = [Section("", "", "")]
        self._in_heading: tuple[int, str] | None = None
        self._heading_text: list[str] = []
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self._flush()
            self._in_heading = (int(tag[1]), dict(attrs).get("id", ""))
            self._heading_text = []
        elif tag in ("p", "li", "tr", "br", "div"):
            self._text.append(" ")

    def handle_endtag(self, tag):
        if tag in ("h2", "h3") and self._in_heading:
            level, anchor = self._in_heading
            heading = " ".join("".join(self._heading_text).split())
            self.headings.append((level, heading, anchor))
            self.sections.append(Section(anchor, heading, ""))
            self._in_heading = None
        elif tag in ("p", "li", "tr", "td", "th", "div"):
            self._text.append(" ")

    def handle_data(self, data):
        if self._in_heading:
            self._heading_text.append(data)
        else:
            self._text.append(data)

    def _flush(self):
        text = " ".join("".join(self._text).split())
        self.sections[-1].text = (self.sections[-1].text + " " + text).strip()
        self._text = []

    def finish(self, title: str):
        """Sections are the headed parts; intro text before the first heading rides with the
        first section (a search hit there links to that heading, one screen below at most)."""
        self._flush()
        intro, rest = self.sections[0], self.sections[1:]
        if not rest:
            return [Section("", title, intro.text)] if intro.text else []
        if intro.text:
            rest[0].text = (intro.text + " " + rest[0].text).strip()
        return rest


_TABLE = re.compile(r"<table>(.*?)</table>", re.S)


def wrap_tables(html: str) -> str:
    """Each table in its own scrolling box, so a wide one never pushes the page sideways."""
    return _TABLE.sub(lambda t: f'<div class="table-wrap" tabindex="0"><table>{t.group(1)}</table></div>', html)


def load_document(entry: Entry, m: Manifest, require_header: bool = True) -> Document:
    return parse_document(entry, m, (m.root / entry.source).read_bytes(), require_header)


def parse_document(entry: Entry, m: Manifest, raw: bytes, require_header: bool = True) -> Document:
    md = raw.decode("utf-8-sig")     # a byte order mark is not part of the text
    content_hash = hashlib.sha256(raw).hexdigest()
    warnings: list[str] = []
    md = m.fill(md, entry.source, warnings)
    if require_header:
        header = parse_header(md, entry.source)
        warnings += header.warnings
    else:
        header = Header()
    title, body = _split_title_and_body(md, drop_header=require_header, company_line=m.company_line)
    if not title:
        title = entry.title
        warnings.append(f"{entry.source}: no '# ' title; using the manifest title")
    body_hash = hashlib.sha256((title + chr(10) + body).encode("utf-8")).hexdigest()
    converter = markdown.Markdown(extensions=MD_EXTENSIONS, extension_configs=MD_CONFIG)
    html = converter.convert(body)
    html, links_out = rewrite_links(html, entry, m, warnings)
    had_ticket = m.tickets.has(html)
    html = m.tickets.strip(html)
    if had_ticket:
        for phrase in dangling_after_strip(html):
            warnings.append(f"{entry.source}: removing a ticket number leaves '{phrase}' hanging; reword the source")
    # Header values are inline markdown too: links work, tickets go, and the links count
    # towards Cited by.
    header.extra = [(label, _inline(value, entry, m, links_out)) for label, value in header.extra]
    if header.review:
        header.review = _inline(header.review, entry, m, links_out)
        header.review_kind = m.tickets.strip(header.review_kind or "")
    if header.owner:
        header.owner = _inline(header.owner, entry, m, links_out)
    title = m.tickets.strip(title)
    walker = _Walker()
    walker.feed(html)
    sections = walker.finish(title)
    return Document(
        entry=entry,
        title=title,
        header=header,
        html=wrap_tables(html),
        headings=walker.headings,
        links_out=links_out,
        sections=sections,
        latest_change=m.tickets.strip(latest_change(md) or "") or None,
        content_hash=content_hash,
        warnings=warnings,
        body_hash=body_hash,
    )
