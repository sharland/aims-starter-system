"""Reference texts: scanned folders of official text, and name-only entries for standards
that are licensed and so never reproduced."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import markdown

from .documents import MD_CONFIG, MD_EXTENSIONS, rewrite_links, wrap_tables
from .manifest import Entry, Manifest


@dataclass
class RefFolder:
    entry: Entry
    files: list[Entry] = field(default_factory=list)
    readme_md: str | None = None
    readme_html: str | None = None


def _file_entry(folder: Entry, path: Path, root: Path, group: str) -> Entry:
    return Entry(
        id=f"{folder.id}-{path.stem}",
        title=_title_of(path) or path.stem,
        group=group,
        source=path.relative_to(root).as_posix(),
        lives="local",
        attribution=folder.attribution,
    )


def _title_of(path: Path) -> str:
    try:
        with path.open(encoding="utf-8") as f:
            for _ in range(40):
                line = f.readline()
                if not line:
                    break
                if line.startswith("# "):
                    return line[2:].strip()
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def scan_reference(m: Manifest) -> list[RefFolder]:
    """Scan entries in manifest order; markdown files in file order; the README kept as the
    folder's note; name-only entries (no source) become folders with no files."""
    out: list[RefFolder] = []
    for e in m.entries:
        if e.group != m.reference_group:
            continue
        if not e.source:
            out.append(RefFolder(e))
            continue
        if not e.scan:
            continue
        folder = m.root / e.source
        files: list[Entry] = []
        readme_md = None
        if folder.is_dir():
            for p in sorted(folder.glob("*.md"), key=lambda p: p.name.lower()):
                if p.name.lower() == "readme.md":
                    try:
                        readme_md = p.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        readme_md = None
                    continue
                files.append(_file_entry(e, p, m.root, m.reference_group))
        out.append(RefFolder(e, files, readme_md))
    return out


def render_readmes(folders: list[RefFolder], m: Manifest) -> None:
    """Folder notes as HTML. Done after the link targets are known, so a note can link to
    any page the site renders."""
    for f in folders:
        if f.readme_md is None:
            continue
        e = f.entry
        md = m.fill(f.readme_md, f"{e.source}/README.md")
        html = markdown.markdown(md, extensions=MD_EXTENSIONS, extension_configs=MD_CONFIG)
        html, _ = rewrite_links(html, Entry(id=e.id, title=e.title, group=e.group, source=f"{e.source}/README.md"), m)
        f.readme_html = wrap_tables(html)


def reference_entries(folders: list[RefFolder]) -> list[Entry]:
    return [f for folder in folders for f in folder.files]
