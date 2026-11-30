"""The search index: a script file the pages load, scored in the browser."""
from __future__ import annotations

import json
from pathlib import Path

from .documents import Document, site_path
from .manifest import Entry


def _doc_record(d: Document, kind: str) -> dict:
    return {
        "id": d.entry.id,
        "title": d.title,
        "alt": d.entry.title,
        "group": d.entry.group,
        "href": site_path(d.entry),
        "kind": kind,
        "sections": [{"a": s.anchor, "h": s.heading, "t": s.text} for s in d.sections],
    }


def _file_record(e: Entry) -> dict:
    """A listed file that is not markdown (a deck, a spreadsheet, an image): found by its
    title and file name, since its content is not read."""
    name = e.source.rsplit("/", 1)[-1]
    return {"id": e.id, "title": e.title, "alt": name, "group": e.group, "href": site_path(e), "kind": "aims",
            "sections": [{"a": "", "h": "", "t": f"File: {name}"}]}


def build_index(docs: list[Document], reference_docs: list[Document], files: list[Entry] = ()) -> dict:
    """The organisation's documents first, then the legal texts, so the page can list them apart."""
    return {"docs": [_doc_record(d, "aims") for d in docs] + [_file_record(e) for e in files]
            + [_doc_record(d, "legal") for d in reference_docs]}


def index_script(index: dict) -> str:
    return "window.AIMS_SEARCH=" + json.dumps(index, ensure_ascii=False, separators=(",", ":")) + ";\n"


def write_index(index: dict, out_dir: Path) -> Path:
    path = Path(out_dir) / "assets" / "search-index.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(index_script(index), encoding="utf-8")
    return path
