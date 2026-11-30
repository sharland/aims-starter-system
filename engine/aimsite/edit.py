"""Editing a document from the site: which documents may be edited; reading, composing,
previewing and saving one; and the instruction an editor can give an AI assistant instead."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path, PurePosixPath

from .documents import LinkResolver, link_targets, parse_document
from .header import _is_separator, _is_table_line, date_words, parse_date, split_cells
from .manifest import Entry, Manifest, is_excluded, load_manifest
from .reference import reference_entries, scan_reference

MAX_TEXT = 2_000_000                       # bytes of UTF-8
_REFUSED = "That document cannot be edited here."
_BOM = "\ufeff"


class EditRefused(Exception):
    """str(exc) is the message for the page."""


def editable(m: Manifest, e: Entry) -> bool:
    src = e.source
    if not src or not src.lower().endswith(".md") or e.scan or e.lives != "local":
        return False
    if is_excluded(m, src):
        return False
    if "\\" in src or PurePosixPath(src).is_absolute() or Path(src).is_absolute() or ".." in PurePosixPath(src).parts:
        return False
    try:
        root = m.root.resolve()
        path = (m.root / src).resolve()
        return path.is_file() and path.is_relative_to(root)
    except (OSError, ValueError):
        return False


@dataclass
class Parts:
    head: str                              # everything before the header table's first line
    table: list[str]                       # the table's lines, each with its line ending
    rest: str                              # everything after the table's last line
    title: str                             # the text of the "# " line
    rows: list[tuple[str, str]]            # (label, raw cell text) in file order, separator left out


def _raw_cells(line: str) -> list[str]:
    """Like header.split_cells, but an escaped pipe stays as written (\\|)."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    cells: list[str] = []
    cur: list[str] = []
    ticks = 0
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("\\|")
            i += 2
            continue
        if ch == "`":
            j = i
            while j < len(s) and s[j] == "`":
                j += 1
            run = j - i
            if ticks == 0:
                if s.find("`" * run, j) != -1:
                    ticks = run
            elif run == ticks:
                ticks = 0
            cur.append(s[i:j])
            i = j
            continue
        if ch == "|" and ticks == 0:
            cells.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        cells.append(tail)
    return cells


def split_source(text: str) -> Parts | None:
    lines = text.splitlines(keepends=True)
    fenced = False
    title_at = -1
    title = ""
    for i, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced and line.startswith("# "):
            title_at = i
            title = line[2:].strip()
            break
    if title_at < 0:
        return None
    fenced = False
    run: list[int] = []
    runs: list[list[int]] = []
    for i in range(title_at + 1, len(lines)):
        line = lines[i]
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced and _is_table_line(line):
            run.append(i)
        else:
            if run:
                runs.append(run)
            run = []
    if run:
        runs.append(run)
    for idxs in runs:
        data = []
        for i in idxs:
            cells = split_cells(lines[i])
            if not _is_separator(cells) and any(c for c in cells):
                data.append(i)
        if not data:
            continue
        if all(len(c := split_cells(lines[i])) == 2 and c[0].strip().startswith("*") for i in data):
            rows = []
            for i in data:
                raw = _raw_cells(lines[i])
                rows.append((raw[0].replace("*", "").strip(), raw[1]))
            return Parts(head="".join(lines[:idxs[0]]), table=[lines[i] for i in idxs],
                         rest="".join(lines[idxs[-1] + 1:]), title=title, rows=rows)
    return None


def without_header(text: str) -> str:
    p = split_source(text)
    return text if p is None else p.head + p.rest


def review_parts(value: str, approver: str) -> dict:
    kind, sep, note = value.partition(";")
    kind = kind.strip()
    note = note.strip()
    date = ""
    if kind.startswith("Approved by"):
        head, comma, tail = kind.rpartition(",")
        if comma and parse_date(tail.strip()):
            kind, date = head.strip(), tail.strip()
    known = kind in ("Author-reviewed", "Independently reviewed") or kind.startswith("Approved by")
    back = kind + (f", {date}" if date else "") + (f"; {note}" if note else "")
    return {"kind": kind, "date": date, "note": note, "exact": known and back == value}


@dataclass
class Source:
    entry: Entry
    rel: str
    raw: bytes
    bom: str
    text: str
    newline: str
    fingerprint: str
    parts: Parts | None
    mixed: bool = False                    # the file holds both \r\n and a bare \n line ending


def read_source(m: Manifest, doc_id: str) -> Source:
    e = m.by_id(doc_id) if isinstance(doc_id, str) and doc_id else None
    if e is None or not editable(m, e):
        raise EditRefused(_REFUSED)
    try:
        raw = (m.root / e.source).read_bytes()
    except OSError:
        raise EditRefused(_REFUSED) from None
    if len(raw) > MAX_TEXT:
        raise EditRefused(_REFUSED)
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise EditRefused(_REFUSED) from None
    bom = _BOM if decoded.startswith(_BOM) else ""
    text = decoded[len(bom):]
    m1 = re.search(r"\r\n|\n|\r", text)
    newline = "\r\n" if m1 and m1.group() == "\r\n" else "\n"
    mixed = "\r\n" in text and "\n" in text.replace("\r\n", "")
    return Source(entry=e, rel=e.source, raw=raw, bom=bom, text=text, newline=newline,
                  fingerprint=hashlib.sha256(raw).hexdigest(), parts=split_source(text), mixed=mixed)


_NOT_UNDERSTOOD = "The request was not understood."
_TOO_LARGE = "The text is too large to save here."
_NEEDS_CHOICE = "This document is recorded as approved. Choose whether the approval still stands."


def _lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _text(value, *, single_line: bool = False) -> str:
    """A string from the page, with line endings as \\n; anything else is refused."""
    if not isinstance(value, str) or "\0" in value:
        raise EditRefused(_NOT_UNDERSTOOD)
    value = _lf(value)
    if single_line and "\n" in value:
        raise EditRefused(_NOT_UNDERSTOOD)
    return value


def _cut(text: str) -> tuple[str, str]:
    """The text without its trailing blank lines, and those trailing blank lines."""
    core = text.rstrip(" \t\n")
    at = text.find("\n", len(core))
    at = len(text) if at < 0 else at
    return text[:at], text[at:]


def _ending(line: str) -> str:
    return line[len(line.rstrip("\r\n")):]


def _data_lines(p: Parts) -> list[int]:
    """Indexes into p.table of the lines that hold rows, in the order of p.rows."""
    out = []
    for i, line in enumerate(p.table):
        cells = split_cells(line)
        if not _is_separator(cells) and any(c for c in cells):
            out.append(i)
    return out


def _row_line(label: str, value: str, ending: str) -> str:
    escaped = re.sub(r"(?<!\\)\|", r"\\|", value)
    return f"| **{label}** | {escaped} |{ending}"


def _join(p: Parts, table: list[str]) -> str:
    return p.head + "".join(table) + p.rest


def _row_value(p: Parts, label: str) -> str | None:
    """The first row of that label, matched whatever its case, as the build matches it."""
    return next((v for k, v in p.rows if k.lower() == label.lower()), None)


def _set_row(p: Parts, label: str, value: str) -> str:
    """The text with one row set: its line rewritten under its own spelling of the label, or
    a new line added at the end of the table."""
    table = list(p.table)
    lines = _data_lines(p)
    for k, (name, _) in enumerate(p.rows):
        if name.lower() == label.lower():
            table[lines[k]] = _row_line(name, value, _ending(table[lines[k]]))
            return _join(p, table)
    if table and not _ending(table[-1]):
        table[-1] += "\n"
    table.append(_row_line(label, value, "\n"))
    return _join(p, table)


def _form_text(old: str, p: Parts, change: dict) -> str:
    title, rows, body = change.get("title"), change.get("rows"), change.get("body")
    if not isinstance(rows, list):
        raise EditRefused(_NOT_UNDERSTOOD)
    title = _text(title, single_line=True).strip()
    body = _text(body)
    if not title:
        raise EditRefused(_NOT_UNDERSTOOD)
    head = p.head
    if title != p.title:
        lines = head.splitlines(keepends=True)
        fenced = False
        for i, line in enumerate(lines):
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
            elif not fenced and line.startswith("# "):
                lines[i] = f"# {title}{_ending(line)}"
                break
        head = "".join(lines)
    table: list[str | None] = list(p.table)
    # Labels are matched whatever their case, as the build matches them; a row that is
    # rewritten keeps its own spelling of the label.
    index: dict[str, list[int]] = {}
    lines = _data_lines(p)
    for k, (name, _) in enumerate(p.rows):
        index.setdefault(name.lower(), []).append(k)
    seen: dict[str, int] = {}
    add = None
    for row in rows:
        if not (isinstance(row, (list, tuple)) and len(row) == 2):
            raise EditRefused(_NOT_UNDERSTOOD)
        label, value = _text(row[0], single_line=True).strip(), _text(row[1], single_line=True).strip()
        key = label.lower()
        n = seen[key] = seen.get(key, -1) + 1
        if n < len(index.get(key, [])):
            k = index[key][n]
            at = lines[k]
            if key == "next review" and not value:
                if p.rows[k][1].strip():           # an empty row that was empty before stays
                    table[at] = None
            elif value != p.rows[k][1]:
                table[at] = _row_line(p.rows[k][0], value, _ending(table[at]))
        elif key == "next review" and n == 0:
            if value:
                add = value
        else:
            raise EditRefused(_NOT_UNDERSTOOD)
    if add is not None:
        after = lines[index["last edited"][0]] + 1 if "last edited" in index else len(table)
        if after and table[after - 1] is not None and not _ending(table[after - 1]):
            table[after - 1] += "\n"
        table.insert(after, _row_line("Next review", add, "\n"))
    kept = [l for l in table if l is not None]
    if body and kept and not _ending(kept[-1]):
        kept[-1] += "\n"                           # typed text never joins the table's last row
    return head + "".join(kept) + body


def compose(src: Source, change: dict, today: date) -> str:
    """The new text of the document: what the editor sent, with the header rules applied.
    No byte order mark; every line ends with src.newline."""
    if not isinstance(change, dict) or change.get("mode") not in ("form", "whole"):
        raise EditRefused(_NOT_UNDERSTOOD)
    choice = change.get("approved")
    if choice not in (None, "keep", "author"):
        raise EditRefused(_NOT_UNDERSTOOD)
    old = _lf(src.text)
    old_parts = split_source(old)
    if change["mode"] == "form":
        if old_parts is None:
            raise EditRefused(_NOT_UNDERSTOOD)
        new = _form_text(old, old_parts, change)
    else:
        new = _text(change.get("text"))
        new = new[1:] if new.startswith(_BOM) else new
    old_core, old_tail = _cut(old)
    if _cut(new)[0] == old_core:
        return src.text
    new_parts = split_source(new)
    body_changed = True
    if old_parts and new_parts:
        body_changed = _cut(without_header(old))[0] != _cut(without_header(new))[0]
    if old_parts and new_parts and body_changed:
        new = _set_row(new_parts, "Last edited", date_words(today))
        old_review = _row_value(old_parts, "Review")
        if (old_review is not None and review_parts(old_review, "")["kind"].startswith("Approved")
                and _row_value(new_parts, "Review") == old_review):
            if choice == "author":
                new = _set_row(split_source(new), "Review", "Author-reviewed")
            elif choice != "keep":
                raise EditRefused(_NEEDS_CHOICE)
    # Only when the text itself changed is its end normalised to one line break;
    # a header-only change leaves the end of the file as it was.
    end = "\n" if body_changed else old_tail
    result = (_cut(new)[0] + end).replace("\n", src.newline)
    if len((src.bom + result).encode("utf-8")) > MAX_TEXT:
        raise EditRefused(_TOO_LARGE)
    return result


# Saving ---------------------------------------------------------------------------------

CLASH = "This file has changed since you opened it. Nothing was saved."
_OFF = "Editing is switched off in this site's settings."
_SWAP_TRIES = 6                            # the first try and five retries
_SWAP_WAIT = 0.2                           # seconds between tries

_BACKUP_README = """This folder holds copies made by the site's editor.

Each copy is the file as it was just before a save, kept under the date and time of the save.
To put one back, copy it over the document it came from, keeping the same name, and build the
site again.

Nothing reads this folder. It can be deleted at any time.
"""


@dataclass
class EditResult:
    changed: bool                          # False when the new file equals the old one
    rel: str                               # the document's path from the root
    backup: str                            # the copy's path from the root, forward slashes; "" when nothing changed
    fingerprint: str                       # of the file as it now is
    warnings: list[str]                    # the build's warnings for this document, its path removed
    built: bool                            # False when the rebuild failed; then warnings holds the one reason


def _posix_from(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _refuse_write(exc: BaseException) -> EditRefused:
    return EditRefused(f"The file could not be written ({str(exc) or type(exc).__name__}). Nothing was changed.")


class _Copy:
    """The copy of a document made just before a save, and what is needed to take it away
    again if the save does not go ahead."""

    def __init__(self, backups: Path):
        self.backups = backups
        self.folder: Path | None = None
        self.readme: Path | None = None

    def make(self, root: Path, rel: str, original: bytes, now: datetime) -> Path:
        day = self.backups / now.strftime("%Y-%m-%d")
        stamp = now.strftime("%H%M%S")
        n = 1
        while True:
            folder = day / (stamp if n == 1 else f"{stamp}-{n}")
            try:
                folder.mkdir(parents=True, exist_ok=False)
            except FileExistsError:
                # Taken as a time folder only when its parent really is a folder; a file where a
                # folder should be is a fault, not a clash of names. The count is bounded as well.
                if n >= 100 or not folder.parent.is_dir():
                    raise
                n += 1
                continue
            self.folder = folder
            break
        dest = folder / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, dest)
        if dest.read_bytes() != original:
            raise _Changed()               # the file moved on between reading it and copying it
        readme = self.backups / "README.txt"
        if not readme.exists():
            readme.write_text(_BACKUP_README, encoding="utf-8")
            self.readme = readme
        return dest

    def undo(self) -> None:
        """Remove what this save made, and any folder it made that is now empty."""
        if self.folder is not None:
            shutil.rmtree(self.folder, ignore_errors=True)
        if self.readme is not None:
            try:
                self.readme.unlink(missing_ok=True)
            except OSError:
                pass
        for folder in ([self.folder.parent] if self.folder is not None else []) + [self.backups]:
            try:
                folder.rmdir()             # only succeeds when empty
            except OSError:
                pass


class _Changed(Exception):
    pass


def _swap_in(target: Path, data: bytes) -> None:
    """Replace the file with `data` through a temporary file beside it. Any failure leaves
    the file as it was and no temporary file behind; raises EditRefused."""
    tmp: Path | None = None
    try:
        try:
            fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".edit", dir=target.parent)
            tmp = Path(name)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            shutil.copymode(target, tmp)
        except OSError as exc:
            raise _refuse_write(exc) from None
        for attempt in range(_SWAP_TRIES):
            try:
                os.replace(tmp, target)
                tmp = None
                return
            except PermissionError as exc:
                if attempt == _SWAP_TRIES - 1:
                    raise _refuse_write(exc) from None
                time.sleep(_SWAP_WAIT)
            except OSError as exc:
                raise _refuse_write(exc) from None
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def save(config: Path, doc_id: str, base: str, change: dict, today: date | None = None,
         now: datetime | None = None, build=None) -> EditResult:
    """Write an edited document. Every refusal raises EditRefused with the file exactly as it
    was and nothing left behind. `base` is the fingerprint of the file as the editor opened
    it. `build`, when given, is called as build(config=..., today=...) afterwards and must
    return something with .warnings; a build that fails does not undo the save."""
    today = today or date.today()
    now = now or datetime.now()
    try:
        m = load_manifest(Path(config))
    except Exception as exc:  # noqa: BLE001  any fault in the settings file is reported the same way
        raise EditRefused(f"The settings file could not be read ({exc}).") from None
    if not m.action("edit"):
        raise EditRefused(_OFF)
    src = read_source(m, doc_id)
    try:
        same = isinstance(base, str) and hmac.compare_digest(base.encode("utf-8"), src.fingerprint.encode("ascii"))
    except UnicodeEncodeError:             # a lone surrogate, which JSON can carry
        same = False
    if not same:
        raise EditRefused(CLASH)
    new_text = compose(src, change, today)
    if new_text == src.text:
        return EditResult(changed=False, rel=src.rel, backup="", fingerprint=src.fingerprint, warnings=[], built=True)
    data = (src.bom + new_text).encode("utf-8")

    copy = _Copy(m.edit_backups_dir)
    try:
        try:
            dest = copy.make(m.root, src.rel, src.raw, now)
        except _Changed:
            raise EditRefused(CLASH) from None
        except OSError as exc:
            raise EditRefused(f"A copy of the file could not be made first ({exc}). Nothing was changed.") from None
        _swap_in(m.root / src.rel, data)
    except BaseException:
        # The copy is taken away only when the document has not been replaced; an interrupt
        # that lands just after the swap must not delete the only copy of the old file.
        # A file that cannot be read back counts as replaced.
        try:
            replaced = (m.root / src.rel).read_bytes() == data
        except OSError:
            replaced = True
        if not replaced:
            copy.undo()
        raise

    warnings: list[str] = []
    built = True
    if build is not None:
        try:
            report = build(config=m.config_path, today=today)
            prefix = src.rel + ": "
            warnings = [w[len(prefix):] for w in report.warnings if w.startswith(prefix)]
        except Exception as exc:  # noqa: BLE001  the save is done; a failed build is reported, not undone
            built = False
            warnings = [f"The page could not be rebuilt ({exc}). The change is saved."]
    return EditResult(changed=True, rel=src.rel, backup=_posix_from(m.root, dest),
                      fingerprint=hashlib.sha256(data).hexdigest(), warnings=warnings, built=built)


# Preview and the AI instruction ---------------------------------------------------------

CHANGE_SLOT = "<what should change>"       # stands where the change goes until the editor types one
DATE_SLOT = "<today's date>"               # stands where the example date goes; the page fills it on the day


def prepare_links(m: Manifest) -> None:
    """What a build does before it loads documents, so links in a preview resolve as they do there."""
    link_targets(m, reference_entries(scan_reference(m)))


def preview(m: Manifest, src: Source, change: dict, today: date) -> dict:
    """The edited document as the build would render it, without writing anything."""
    # Whether the choice is needed is decided as if none had been made, so it stays offered
    # once the editor has made it; the text shown then follows the choice, or "keep" until one is made.
    if not isinstance(change, dict):
        raise EditRefused(_NOT_UNDERSTOOD)
    needs_choice = False
    try:
        compose(src, {**change, "approved": None}, today)
    except EditRefused as exc:
        if str(exc) != _NEEDS_CHOICE:
            raise
        needs_choice = True
    sent = change.get("approved")
    text = compose(src, {**change, "approved": sent or "keep"} if needs_choice else change, today)
    doc = parse_document(src.entry, m, text.encode("utf-8"), True)
    prefix = f"{src.rel}: "
    return {
        "title": doc.title,
        "html": LinkResolver(m, m.out_dir).resolve(doc.html, ""),
        "warnings": [w[len(prefix):] for w in doc.warnings if w.startswith(prefix)],
        "approved_choice": needs_choice,
        "changed": text != src.text,
        "text": text.replace("\r\n", "\n").replace("\r", "\n"),
    }


def ai_prompt(m: Manifest, e: Entry, change: str = "", today: date | None = None) -> str:
    """The instruction an editor can give an AI assistant to change one document."""
    example = date_words(today) if today else DATE_SLOT
    rules = [
        "Change only this file unless I ask for more.",
        'Keep the table directly under the title. If you change the text below it, set its\n'
        f'  "Last edited" row to today\'s date, written like {example}.',
        *m.edit_ai_rules,
    ]
    if m.edit_build_command:
        rules.append(f"When you have finished, rebuild the site: {m.edit_build_command}")
    rules.append("Tell me what you changed.")
    lines = ["Please edit one document in this folder.", "",
             f"File: {e.source}  ({e.title})", f"Change wanted: {change or CHANGE_SLOT}", "", "Rules:"]
    lines += [f"- {r}" for r in rules]
    return "\n".join(lines) + "\n"
