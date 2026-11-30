"""Reset a site to empty templates: find what is marked as example content, say what a
reset would do (plan_reset, which only reads), and do it (run_reset, which first copies
every file it will change and puts them all back if anything goes wrong)."""
from __future__ import annotations

import csv
import io
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import yaml

from .header import date_words
from .manifest import Manifest, load_manifest
from .registers import read_data_file
from .text import MARKER_CLOSE, MARKER_OPEN


class ResetRefused(Exception):
    """A reset that cannot go ahead. str(exc) is the plain message shown to the person."""


# Any comment that opens like a marker ("example" or "/example" as a whole word). One that
# is not a well-formed marker is reported rather than passed over.
_MARKERISH = re.compile(r"<!--\s*/?\s*example\b(?s:.*?)-->", re.I)
_LINES = re.compile(r"[^\n]*\n|[^\n]+")
_ONLY_LIST_MARKER = re.compile(r"(?:[-*+]|\d+[.)])")
_ONLY_PIPES = re.compile(r"[\s|]*")


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _passages(text: str) -> list[tuple[int, int, str]]:
    """Each marked passage as (start, end, replacement), the replacement being "" for a
    plain removal. Raises ValueError("line N: ...") for a marker that does not pair up."""
    found: list[tuple[int, int, str | None]] = []
    opened: tuple[int, int, str] | None = None
    for hit in _MARKERISH.finditer(text):
        line = _line_of(text, hit.start())
        as_open = MARKER_OPEN.fullmatch(hit.group(0))
        if as_open:
            if opened:
                raise ValueError(f"line {line}: an example opens inside the example that opened on line {_line_of(text, opened[0])}")
            replacement = " ".join((as_open.group("text") or "").split())
            opened = (hit.start(), hit.end(), replacement)
        elif MARKER_CLOSE.fullmatch(hit.group(0)):
            if not opened:
                raise ValueError(f"line {line}: a closing example marker with no opening one")
            found.append((opened[0], hit.end(), opened[2]))
            opened = None
        else:
            raise ValueError(f"line {line}: this is not a well-formed example marker (a marker is written "
                             "<!-- example -->, <!-- example: replacement text --> or <!-- /example -->, "
                             "and a replacement text cannot contain two hyphens in a row)")
    if opened:
        raise ValueError(f"line {_line_of(text, opened[0])}: an example opens here and is never closed")
    return found


def _is_empty_line(line: str) -> bool:
    return not line.strip()


def _is_leftover(line: str) -> bool:
    """A line with nothing left worth keeping: blank, a bare list marker, or bare pipes."""
    body = line.strip()
    return not body or bool(_ONLY_LIST_MARKER.fullmatch(body)) or bool(_ONLY_PIPES.fullmatch(body))


def reset_text(text: str) -> tuple[str, int]:
    """Each marked passage removed, or replaced by its replacement text (a wrapped one with
    its whitespace collapsed to single spaces). Returns the new text and the number of
    passages. Lines the cuts touched are then tidied: one left with only whitespace, a list
    marker or pipes is dropped, and no more than one blank line is left where a passage was.
    Line endings are kept as found."""
    passages = _passages(text)
    if not passages:
        return text, 0

    pieces: list[str] = []
    spans: list[tuple[int, int]] = []        # where each cut sits in the new text
    pos = out_len = 0
    for start, end, replacement in passages:
        pieces.append(text[pos:start])
        out_len += start - pos
        spans.append((out_len, out_len + len(replacement)))
        pieces.append(replacement)
        out_len += len(replacement)
        pos = end
    pieces.append(text[pos:])
    new = "".join(pieces)

    lines = _LINES.findall(new)
    starts, at = [], 0
    for line in lines:
        starts.append(at)
        at += len(line)

    def line_index(offset: int) -> int:
        idx = 0
        for i, s in enumerate(starts):
            if s <= offset:
                idx = i
            else:
                break
        return idx

    touched: set[int] = set()
    cut_at_end = False                        # a cut past the last line touches the end of the file
    for a, b in spans:
        if not lines:
            continue
        if a >= len(new) and new.endswith("\n"):
            cut_at_end = True
            continue
        touched.update(range(line_index(a), line_index(max(a, b - 1)) + 1))

    kept: list[tuple[str, bool]] = []         # (line, next to a cut)
    after_drop = False
    for i, line in enumerate(lines):
        if i in touched and _is_leftover(line):
            if kept:
                kept[-1] = (kept[-1][0], True)
            after_drop = True
            continue
        kept.append((line, i in touched or after_drop))
        after_drop = False
    if cut_at_end and kept:
        kept[-1] = (kept[-1][0], True)

    result: list[tuple[str, bool]] = []
    blanks_near_cut = False
    run = 0
    for line, near in kept:
        if _is_empty_line(line):
            run += 1
            blanks_near_cut = blanks_near_cut or near
            if run > 1 and blanks_near_cut:
                continue
        else:
            run = 0
            blanks_near_cut = False
        result.append((line, near))

    # A blank run a cut left touching the start or the end of the file goes; one no cut
    # touched stays as it was.
    def blank_run(items: list[tuple[str, bool]]) -> int:
        n = 0
        while n < len(items) and _is_empty_line(items[n][0]):
            n += 1
        return n

    lead = blank_run(result)
    if lead and any(near for _, near in result[:lead]):
        result = result[lead:]
    trail = blank_run(result[::-1])
    if trail and any(near for _, near in result[-trail:]):
        result = result[:-trail]
    return "".join(line for line, _ in result), len(passages)


@dataclass
class ResetPlan:
    site_name: str
    config: str                                   # the settings file, relative to the root
    delete: dict[str, str] = field(default_factory=dict)       # entry id -> source
    documents: dict[str, int] = field(default_factory=dict)    # source -> passages
    registers: dict[str, tuple[str, int]] = field(default_factory=dict)   # file -> ("rows" | "keep", rows)
    organisation: dict[str, str] = field(default_factory=dict)  # key -> the prompt it becomes
    problems: list[str] = field(default_factory=list)
    backup_to: str = ""

    @property
    def empty(self) -> bool:
        return not (self.delete or self.documents or self.registers or self.organisation)

    def summary(self) -> dict[str, int]:
        """Counts. `registers` and `rows` are the registers emptied of their rows;
        `registers_cleared` and `rows_cleared` are those whose rows stay with their answers
        cleared."""
        emptied = [n for how, n in self.registers.values() if how == "rows"]
        cleared = [n for how, n in self.registers.values() if how != "rows"]
        return {
            "registers": len(emptied),
            "rows": sum(emptied),
            "registers_cleared": len(cleared),
            "rows_cleared": sum(cleared),
            "documents_removed": len(self.delete),
            "passages": sum(self.documents.values()),
            "documents_changed": len(self.documents),
            "settings": len(self.organisation),
        }


# Shown on the Site maintenance page and by the command before it asks for the name.
RESET_WARNING = ("Warning. This removes all example material from this site: every example register row, the example "
                 "decision records, log entries and open items, and the names in your settings. It is for starting "
                 "your own system from the templates. Do not run it on a site that holds your real records.")


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def removal_lines(plan: ResetPlan) -> list[str]:
    """What a reset would remove, one line each, as the page, the command and the server's
    answer all word it; a count of zero leaves its line out."""
    s = plan.summary()
    lines = []
    if s["registers"]:
        lines.append(f"{_count(s['registers'], 'register')} emptied ({_count(s['rows'], 'row')})")
    if s["registers_cleared"]:
        whose = "its answers" if s["registers_cleared"] == 1 else "their answers"
        lines.append(f"{_count(s['registers_cleared'], 'register')} cleared of {whose} ({_count(s['rows_cleared'], 'row')})")
    if s["documents_removed"]:
        lines.append(f"{_count(s['documents_removed'], 'document')} removed")
    if s["passages"]:
        lines.append(f"{_count(s['passages'], 'passage')} in {_count(s['documents_changed'], 'document')}")
    if s["settings"]:
        lines.append(f"{_count(s['settings'], 'name')} in the settings")
    return lines


def _rel(m: Manifest, path: Path) -> str:
    try:
        return Path(path).relative_to(m.root).as_posix()
    except ValueError:
        return Path(path).as_posix()


def plan_reset(m: Manifest) -> ResetPlan:
    """What a reset would do to this site. Reads only; changes nothing."""
    plan = ResetPlan(site_name=m.site_name, config=_rel(m, m.config_path), backup_to=_rel(m, m.backups_dir))

    # An example entry is removed from the settings even when its file is already gone.
    plan.delete = {e.id: e.source for e in m.entries if e.example and e.source}
    deleting = set(plan.delete.values())

    sources: list[str] = []
    for e in m.entries:
        if e.is_markdown and not e.scan and e.source not in deleting:
            sources.append(e.source)
    sources += [m.index_source, m.open_items_source]
    for source in dict.fromkeys(sources):
        path = m.root / source
        if source in deleting or not path.is_file():
            continue
        try:
            _, count = reset_text(path.read_bytes().decode("utf-8"))
        except ValueError as exc:
            plan.problems.append(f"{source}: {exc}")
            continue
        except UnicodeDecodeError:
            plan.problems.append(f"{source}: the file is not valid UTF-8 text")
            continue
        if count:
            plan.documents[source] = count

    for spec in m.registers:
        if not spec.example or not spec.file:
            continue
        path = m.data_dir / spec.file
        if not path.is_file():
            continue
        try:
            _, _, rows, _ = read_data_file(path)
        except Exception as exc:                   # a damaged data file is reported, not fatal
            plan.problems.append(f"{_rel(m, path)}: could not be read ({exc})")
            continue
        plan.registers[_rel(m, path)] = (spec.example, len(rows))

    if m.reset_organisation:
        plan.organisation = {key: m.reset_prompts.get(key, "[" + key.replace("_", " ") + "]") for key in m.organisation}
    return plan


def plan_or_refuse(m: Manifest) -> ResetPlan:
    """The plan, when a reset may go ahead once the name is confirmed. Raises ResetRefused
    when the reset is switched off, a marker or register has a problem, or nothing is
    marked. Reads only."""
    if not m.action("reset"):
        raise ResetRefused("The reset is switched off in the settings file (actions: reset).")
    plan = plan_reset(m)
    if plan.problems:
        raise ResetRefused("The reset cannot run until these are fixed:\n" + "\n".join(f"- {p}" for p in plan.problems))
    if plan.empty:
        raise ResetRefused("Nothing on this site is marked as example material, so there is nothing to reset.")
    return plan


# Applying the reset ---------------------------------------------------------------------

BOM = "\ufeff"
_SETTINGS_UNSAFE = "The settings file could not be changed safely; nothing was changed."


@dataclass
class ResetResult:
    plan: ResetPlan
    backup: Path                # the folder the copies went to
    warnings: list[str]         # from the build that follows


def _decode(rel: str, raw: bytes) -> tuple[str, str]:
    """(byte order mark or "", text) of a UTF-8 file."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ResetRefused(f"{rel} is not valid UTF-8 text; nothing was changed.") from None
    return (BOM, text[1:]) if text.startswith(BOM) else ("", text)


def _ending(line: str) -> str:
    return line[len(line.rstrip("\r\n")):]


def _set_last_edited(text: str, words: str) -> str:
    lines = _LINES.findall(text)
    for i, line in enumerate(lines):
        if line.startswith("| **Last edited** |"):
            lines[i] = f"| **Last edited** | {words} |{_ending(line)}"
            break
    return "".join(lines)


def _csv_table(text: str) -> list[list[str]]:
    """The rows of a CSV register as read_data_file sees them: '#' lines before the
    header skipped, blank rows dropped. The first row is the header."""
    body: list[str] = []
    for line in text.splitlines():
        if not body and line.lstrip().startswith("#"):
            continue
        body.append(line)
    return [r for r in csv.reader(io.StringIO("\n".join(body))) if any(c.strip() for c in r)]


def _reset_register(rel: str, raw: bytes, how: str, keep: list[str]) -> bytes:
    """The register with its example rows gone ("rows") or with every column but the
    kept ones blanked ("keep"). Everything up to and including the header line is kept
    byte for byte."""
    if not rel.lower().endswith(".csv"):
        raise ResetRefused(f"{rel}: only a register kept as a CSV file can be reset; nothing was changed.")
    bom, text = _decode(rel, raw)
    if re.search(r"\r(?!\n)", text):
        raise ResetRefused(f"{rel} ends its lines with a carriage return alone (old Mac line endings), which the "
                           "reset cannot keep; save it with ordinary line endings and try again. Nothing was changed.")
    try:
        new_text = _reset_csv_text(rel, text, how, keep)
    except csv.Error as exc:
        raise ResetRefused(f"{rel} could not be read as a CSV file ({exc}); nothing was changed.") from None
    return (bom + new_text).encode("utf-8")


def _reset_csv_text(rel: str, text: str, how: str, keep: list[str]) -> str:
    lines = _LINES.findall(text)
    head = None
    in_body = False
    for i, line in enumerate(lines):
        if not in_body and line.lstrip().startswith("#"):
            continue
        in_body = True
        if any(c.strip() for c in next(csv.reader([line.rstrip("\r\n")]), [])):
            head = i
            break
    if head is None:
        if _csv_table(text):                       # a table the line scan missed: never pass over it
            raise ResetRefused(f"{rel} could not be changed safely; nothing was changed.")
        return text                                # no header, so no rows
    columns = [c.strip() for c in next(csv.reader([lines[head].rstrip("\r\n")]))]
    kept_text = "".join(lines[:head + 1])
    if how == "rows":
        new_text = kept_text
    else:
        missing = [c for c in keep if c not in columns]
        if missing:
            raise ResetRefused(f"{rel}: the columns to keep ({', '.join(missing)}) are not in its header; nothing was changed.")
        kept = {i for i, c in enumerate(columns) if c in keep}
        out = io.StringIO()
        writer = csv.writer(out, lineterminator=_ending(lines[head]) or "\n")
        for row in csv.reader(io.StringIO("".join(lines[head + 1:]), newline="")):
            if any(c.strip() for c in row):
                writer.writerow([row[i] if i in kept and i < len(row) else "" for i in range(len(columns))])
        new_text = kept_text + out.getvalue()

    # The new file must read back as the same table with only the example content gone.
    before, after = _csv_table(text), _csv_table(new_text)
    ok = bool(after) and after[0] == before[0]
    if ok and how == "rows":
        ok = len(after) == 1
    elif ok:
        idx = [i for i, c in enumerate(columns) if c in keep]
        ok = len(after) == len(before) and all(
            [(a[i] if i < len(a) else "") for i in idx] == [(b[i] if i < len(b) else "") for i in idx]
            and not any(c.strip() for i, c in enumerate(a) if i not in idx)
            for a, b in zip(after[1:], before[1:]))
    if not ok:
        raise ResetRefused(f"{rel} could not be changed safely; nothing was changed.")
    return new_text


# The settings file is changed as text, so that its comments and layout survive, and the
# result is then read back as YAML and checked.

_TRUE = r"(?:true|True|TRUE|yes|Yes|YES|on|On|ON)"
_VALUE = r"""(?P<value>"(?:[^"\\\r\n]|\\.)*"|'(?:[^'\r\n]|'')*'|[^\s#][^\r\n]*?)?"""


def _block(lines: list[str], key: str) -> tuple[int, int] | None:
    """The lines (start, end) of a top-level key's block, its own line excluded."""
    head = re.compile(rf"{re.escape(key)}:(?:\s|$)")
    for i, line in enumerate(lines):
        if head.match(line):
            j = i + 1
            while j < len(lines) and (lines[j][:1] in (" ", "\t", "#", "-") or not lines[j].strip()):
                j += 1
            return i + 1, j
    return None


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _is_note(line: str) -> bool:
    """Blank, or only a comment."""
    s = line.strip()
    return not s or s.startswith("#")


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _reset_settings(text: str, deleted: set[str], prompts: dict[str, str], reset_organisation: bool) -> str:
    lines = _LINES.findall(text)
    drop: set[int] = set()

    span = _block(lines, "entries")
    if span and deleted:
        start, end = span
        item = re.compile(r"(\s*)-\s+id:\s*(.*?)\s*(?:#.*)?$")
        for k in range(start, end):
            hit = item.fullmatch(lines[k].rstrip("\r\n"))
            if not hit or _unquote(hit.group(2)) not in deleted:
                continue
            indent, stop = len(hit.group(1)), k + 1
            while stop < end and (_is_note(lines[stop]) or _indent(lines[stop]) > indent):
                stop += 1
            while stop > k + 1 and _is_note(lines[stop - 1]):
                stop -= 1                          # comments and blank lines between groups stay
            drop.update(range(k, stop))

    span = _block(lines, "registers")
    if span:
        start, end = span
        key_indent = list_indent = None
        for k in range(start, end):
            line = lines[k]
            hit = re.match(r"([ \t]*-[ \t]+)", line)
            if hit:
                # Only a register item sets the indent of its keys; a "- " line of a list
                # nested inside the register (such as required:) does not.
                if list_indent is None:
                    list_indent = _indent(line)
                if _indent(line) == list_indent:
                    key_indent = len(hit.group(1))
                continue
            if key_indent is not None and re.match(r"\s*example\s*:", line) and _indent(line) == key_indent:
                drop.add(k)
                n = k + 1
                while n < end and lines[n].strip() and _indent(lines[n]) > key_indent:
                    drop.add(n)
                    n += 1

    span = _block(lines, "organisation")
    if span and prompts:
        start, end = span
        firsts = [_indent(lines[k]) for k in range(start, end) if not _is_note(lines[k])]
        level = firsts[0] if firsts else None
        done: set[str] = set()
        for k in range(start, end):
            line = lines[k]
            hit = re.fullmatch(rf"(?P<lead>[ \t]+)(?P<key>[A-Za-z0-9_-]+):(?P<sp>[ \t]*){_VALUE}(?P<note>[ \t]+#.*)?[ \t]*",
                               line.rstrip("\r\n"))
            if not hit or len(hit.group("lead")) != level or hit.group("key") not in prompts or hit.group("key") in done:
                continue
            key = hit.group("key")
            done.add(key)
            lines[k] = (f"{hit.group('lead')}{key}:{hit.group('sp') or ' '}{_quoted(prompts[key])}"
                        f"{hit.group('note') or ''}{_ending(line)}")

    span = _block(lines, "reset")
    if span and reset_organisation:
        start, end = span
        for k in range(start, end):
            line = lines[k]
            hit = re.fullmatch(rf"(?P<lead>[ \t]+organisation:[ \t]*){_TRUE}(?P<rest>[ \t]*(?:#.*)?)", line.rstrip("\r\n"))
            if hit:
                lines[k] = f"{hit.group('lead')}false{hit.group('rest')}{_ending(line)}"
                break

    return "".join(line for k, line in enumerate(lines) if k not in drop)


def _settings_changed_safely(old_text: str, new_text: str, deleted: set[str], prompts: dict[str, str],
                             reset_organisation: bool) -> bool:
    """The new settings say exactly what the old ones did, less the example material."""
    try:
        old, new = yaml.safe_load(old_text), yaml.safe_load(new_text)
    except yaml.YAMLError:
        return False
    if not isinstance(old, dict) or not isinstance(new, dict) or set(old) != set(new):
        return False
    expected = dict(old)
    if "entries" in old:
        expected["entries"] = [e for e in old["entries"] or []
                               if not (isinstance(e, dict) and str(e.get("id")) in deleted)]
    if "registers" in old:
        expected["registers"] = [{k: v for k, v in r.items() if k != "example"} if isinstance(r, dict) else r
                                 for r in old["registers"] or []]
    if prompts:
        if not isinstance(old.get("organisation"), dict):
            return False
        expected["organisation"] = {k: prompts[str(k)] for k in old["organisation"]}
    if reset_organisation:
        if not isinstance(old.get("reset"), dict):
            return False
        expected["reset"] = {**old["reset"], "organisation": False}
    for key in ("entries", "registers"):
        if (new.get(key) or []) != (expected.get(key) or []):
            return False
        if any(isinstance(x, dict) and "example" in x for x in new.get(key) or []):
            return False
    rest = [k for k in old if k not in ("entries", "registers")]
    return all(new[k] == expected[k] for k in rest)


def _inside(root: Path, rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        raise ResetRefused(f"{rel} is outside the site's folder, so the reset will not touch it; nothing was changed.")
    return root / p


def _prepare(m: Manifest, plan: ResetPlan, today: date) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """(the new bytes of every file the reset rewrites, the current bytes of every file it
    touches), worked out in memory before anything is written."""
    originals: dict[str, bytes] = {}
    for rel in dict.fromkeys([*plan.documents, *plan.registers, *plan.delete.values(), plan.config]):
        try:
            path = _inside(m.root, rel)
            if rel in plan.delete.values() and not path.exists():
                continue                           # already gone: only its entry is removed
            originals[rel] = path.read_bytes()
        except OSError as exc:
            raise ResetRefused(f"{rel} could not be read ({exc}); nothing was changed.") from None

    changes: dict[str, bytes] = {}
    words = date_words(today)
    for rel in plan.documents:
        bom, text = _decode(rel, originals[rel])
        try:
            new, _ = reset_text(text)
        except ValueError as exc:
            raise ResetRefused(f"The reset cannot run until these are fixed:\n- {rel}: {exc}") from None
        changes[rel] = (bom + _set_last_edited(new, words)).encode("utf-8")

    specs = {_rel(m, m.data_dir / s.file): s for s in m.registers if s.file}
    for rel, (how, _) in plan.registers.items():
        changes[rel] = _reset_register(rel, originals[rel], how, specs[rel].example_keep)

    bom, text = _decode(plan.config, originals[plan.config])
    deleted = set(plan.delete)
    new_text = _reset_settings(text, deleted, plan.organisation, m.reset_organisation)
    if not _settings_changed_safely(text, new_text, deleted, plan.organisation, m.reset_organisation):
        raise ResetRefused(_SETTINGS_UNSAFE)
    changes[plan.config] = (bom + new_text).encode("utf-8")     # the settings file last
    return changes, originals


def _readme(plan: ResetPlan, originals: dict[str, bytes], now: datetime) -> str:
    deleting = set(plan.delete.values())
    lines = [f"Reset of {plan.site_name} to empty templates, {date_words(now.date())} at {now:%H:%M}.", "",
             "This folder holds a copy of each file below as it was just before the reset:", ""]
    for rel in originals:
        what = ("deleted" if rel in deleting else "settings file" if rel == plan.config
                else "register" if rel in plan.registers else "document")
        lines.append(f"  {rel} ({what})")
    gone = [rel for rel in plan.delete.values() if rel not in originals]
    if gone:
        lines += ["", "These example documents were already missing; only their entries were removed:", ""]
        lines += [f"  {rel}" for rel in gone]
    lines += ["", "To undo the reset, copy everything in this folder except this README.txt back over the",
              "site's folder, keeping the same folders, and build the site again.", ""]
    return "\n".join(lines)


def _back_up(m: Manifest, plan: ResetPlan, originals: dict[str, bytes], now: datetime) -> Path:
    stamp = now.strftime("%Y-%m-%d-%H%M")
    folder, n = m.backups_dir / stamp, 1
    while True:
        try:
            folder.mkdir(parents=True, exist_ok=False)
            break
        except FileExistsError:
            n += 1
            folder = m.backups_dir / f"{stamp}-{n}"
        except OSError as exc:
            raise ResetRefused(f"The folder for the copies could not be made ({exc}); nothing was changed.") from None
    try:
        for rel, data in originals.items():
            dest = folder / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(m.root / rel, dest)
            if dest.read_bytes() != data:
                raise OSError(f"the copy of {rel} does not match it; was it being edited?")
        (folder / "README.txt").write_text(_readme(plan, originals, now), encoding="utf-8")
    except OSError as exc:
        shutil.rmtree(folder, ignore_errors=True)        # made just now by this reset, and holding only its copies
        raise ResetRefused(f"The copies could not be made before the reset ({exc}); nothing was changed.") from None
    return folder


def _put_back(root: Path, backup: Path, rels: list[str]) -> list[str]:
    """Copy each backed-up file back where it differs. Uses plain copies, not os.replace,
    so whatever stopped the reset part way cannot stop this too. Returns the files that
    could not be put back."""
    failed: list[str] = []
    for rel in rels:
        src, dest = backup / rel, root / rel
        try:
            want = src.read_bytes()
            if dest.is_file() and dest.read_bytes() == want:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            if dest.read_bytes() != want:
                failed.append(rel)
        except OSError:
            failed.append(rel)
    return failed


def _apply(root: Path, changes: dict[str, bytes], delete: list[str], backup: Path, backed_up: list[str]) -> None:
    temps: dict[str, Path] = {}
    try:
        for rel, data in changes.items():
            target = root / rel
            fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".reset", dir=target.parent)
            temps[rel] = Path(name)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            shutil.copymode(target, temps[rel])
        for rel in changes:
            os.replace(temps[rel], root / rel)
            del temps[rel]
        for rel in delete:
            (root / rel).unlink()
    except BaseException as exc:
        stray = []
        for tmp in temps.values():
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                stray.append(tmp.name)
        failed = _put_back(root, backup, backed_up)
        reason = str(exc) or type(exc).__name__
        if failed:
            message = (f"The reset stopped part way ({reason}), and these files could not be put back: "
                       f"{', '.join(failed)}. Copy them back by hand from {backup}.")
        else:
            message = f"The reset stopped part way ({reason}). Everything has been put back from {backup}."
        if stray:
            message += f" These unfinished files can be deleted: {', '.join(stray)}."
        if not isinstance(exc, Exception):
            raise                                       # an interrupt still stops the program, after the put-back
        raise ResetRefused(message) from exc


def run_reset(config: Path, confirm: str, today: date | None = None, now: datetime | None = None,
              build=None) -> ResetResult:
    """Reset the site to empty templates. Any refusal raises ResetRefused and leaves every
    file as it was. `build`, when given, is called afterwards as build(config=..., all=True,
    today=...) and must return something with .warnings."""
    today = today or date.today()
    now = now or datetime.now()
    try:
        m = load_manifest(Path(config))
    except Exception as exc:  # noqa: BLE001  any fault in the settings file is reported the same way
        raise ResetRefused(f"The settings file could not be read ({exc}).") from None
    plan = plan_or_refuse(m)
    if (confirm or "").strip() != plan.site_name:
        raise ResetRefused(f"The name typed does not match the site's name, {plan.site_name}.")

    changes, originals = _prepare(m, plan, today)
    backup = _back_up(m, plan, originals, now)
    _apply(m.root, changes, [rel for rel in plan.delete.values() if rel in originals], backup, list(originals))

    warnings: list[str] = []
    if build is not None:
        try:
            warnings += list(build(config=m.config_path, all=True, today=today).warnings)
        except Exception as exc:  # noqa: BLE001  the reset is done; a failed build is reported, not undone
            warnings.append(f"reset: the site could not be built after the reset ({exc})")
    return ResetResult(plan=plan, backup=backup, warnings=warnings)
