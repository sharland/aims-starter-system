"""Build state (content hashes and dates) and the cache of parsed documents.

Turning markdown into HTML is the slow part of a build, so each parsed document is kept
and reused while its source, the manifest and the engine's own code are all unchanged.
Pages are always rendered afresh from the parsed documents; nothing rendered is cached."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from .documents import Document, Section
from .header import Header
from .manifest import Entry


STATE_FILE = ".build-state.json"            # the build's memory, in the state folder


def org_hash(organisation: dict) -> str:
    """A hash of the organisation block as loaded. Each document's hash is of its text with
    the names filled in, so when this changes every hash changes with it."""
    return hashlib.sha256(json.dumps(organisation, sort_keys=True).encode("utf-8")).hexdigest()


def load_state(path: Path) -> dict:
    """The state saved by the last build. `org` is None when it was not recorded (a state
    file from before it was)."""
    path = Path(path)
    empty = {"bodies": {}, "dates": {}, "org": None}
    if not path.exists():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    if not isinstance(data, dict):
        return empty
    org = data.get("org")
    return {"bodies": dict(data.get("bodies") or {}), "dates": dict(data.get("dates") or {}),
            "org": org if isinstance(org, str) else None}


def save_state(path: Path, state: dict) -> None:
    write_if_changed(Path(path), json.dumps(state, indent=1, sort_keys=True))


def write_if_changed(path: Path, text: str | bytes) -> bool:
    """Write only when the bytes differ, so an unchanged page is not touched and a synced
    folder has nothing to upload. Returns True when the file was written."""
    data = text.encode("utf-8") if isinstance(text, str) else text
    path = Path(path)
    try:
        if path.is_file() and path.read_bytes() == data:
            return False
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def engine_salt(engine_dir: Path, config_path: Path) -> str:
    """A hash of everything a parsed document depends on besides its own source: the
    engine's code and data files, and the manifest."""
    h = hashlib.sha256()
    engine_dir = Path(engine_dir)
    files = [engine_dir / "build.py"] + sorted((engine_dir / "aimsite").rglob("*.py")) + sorted((engine_dir / "aimsite").rglob("*.yaml"))
    for p in files + [Path(config_path)]:
        if p.is_file():
            h.update(p.name.encode())
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def cache_key(raw: bytes, salt: str, require_header: bool) -> str:
    return hashlib.sha256(raw + b"\0" + salt.encode() + (b"h" if require_header else b"n")).hexdigest()


def _cache_path(cache_dir: Path, id: str) -> Path:
    return Path(cache_dir) / f"{id}.json"


def cache_put(cache_dir: Path, doc: Document, key: str = "") -> None:
    h = asdict(doc.header)
    h["last_edited"] = doc.header.last_edited.isoformat() if doc.header.last_edited else None
    h["next_review"] = doc.header.next_review.isoformat() if doc.header.next_review else None
    data = {
        "key": key or doc.content_hash,
        "title": doc.title,
        "header": h,
        "html": doc.html,
        "headings": doc.headings,
        "links_out": doc.links_out,
        "sections": [asdict(s) for s in doc.sections],
        "latest_change": doc.latest_change,
        "content_hash": doc.content_hash,
        "body_hash": doc.body_hash,
        "warnings": doc.warnings,
    }
    write_if_changed(_cache_path(cache_dir, doc.entry.id), json.dumps(data, ensure_ascii=False))


def cache_get(cache_dir: Path, entry: Entry, key: str) -> Document | None:
    p = _cache_path(cache_dir, entry.id)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("key") != key:
            return None
        h = data["header"]
        header = Header(
            status=h.get("status"), review=h.get("review"), review_kind=h.get("review_kind"), owner=h.get("owner"),
            last_edited=date.fromisoformat(h["last_edited"]) if h.get("last_edited") else None,
            next_review=date.fromisoformat(h["next_review"]) if h.get("next_review") else None,
            extra=[tuple(x) for x in h.get("extra") or []], warnings=list(h.get("warnings") or []),
        )
        return Document(
            entry=entry,
            title=data["title"],
            header=header,
            html=data["html"],
            headings=[tuple(x) for x in data.get("headings") or []],
            links_out=list(data.get("links_out") or []),
            sections=[Section(**s) for s in data.get("sections") or []],
            latest_change=data.get("latest_change"),
            content_hash=data["content_hash"],
            warnings=list(data.get("warnings") or []),
            body_hash=data.get("body_hash") or "",
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None      # an unreadable or old-format cache file is simply rebuilt


def prune_cache(cache_dir: Path, keep_ids: set[str]) -> None:
    cache_dir = Path(cache_dir)
    if cache_dir.is_dir():
        for p in cache_dir.glob("*.json"):
            if p.stem not in keep_ids:
                p.unlink()
