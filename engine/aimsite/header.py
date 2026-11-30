"""The standard document header: a two-column table under the title. Also the table reader
every other parser uses."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

STATUSES = ("Draft", "In use", "Superseded", "Not approved")
LABELS = {"status": "Status", "review": "Review", "owner": "Owner", "last edited": "Last edited"}
OPTIONAL_DATES = {"next review": "Next review"}

# Month names are fixed here, not taken from the machine's locale, so a date reads and
# prints the same way on every machine.
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")
_MONTH_NUM = {name.lower(): i + 1 for i, name in enumerate(MONTHS)}
_DATE_WORDS = re.compile(r"^\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s*$")
_DATE_ISO = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})\s*$")
DATE_IN_TEXT = re.compile(r"\b(\d{1,2} (?:%s) \d{4})\b" % "|".join(MONTHS))


@dataclass
class Header:
    status: str | None = None
    review: str | None = None
    review_kind: str | None = None
    owner: str | None = None
    last_edited: date | None = None
    next_review: date | None = None
    extra: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def version(self) -> str:
        return next((v for label, v in self.extra if label.lower() == "version"), "")


def parse_date(text: str) -> date | None:
    """Read a date written as day month year in words (16 October 2026) or as
    year-month-day (2026-10-16); anything else is None."""
    if not isinstance(text, str):
        return None
    m = _DATE_WORDS.match(text)
    try:
        if m:
            month = _MONTH_NUM.get(m.group(2).lower())
            return date(int(m.group(3)), month, int(m.group(1))) if month else None
        m = _DATE_ISO.match(text)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None
    return None


def date_words(d: date | None) -> str:
    if not d:
        return "not recorded"
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def split_cells(line: str) -> list[str]:
    """The cells of one table line. A pipe that is escaped (\\|) or sits inside a code span
    belongs to its cell and does not end it."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    cells: list[str] = []
    cur: list[str] = []
    ticks = 0                      # length of the backtick run that opened the current code span
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "`":
            j = i
            while j < len(s) and s[j] == "`":
                j += 1
            run = j - i
            if ticks == 0:
                if s.find("`" * run, j) != -1:      # only a span if it closes on this line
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


def _is_table_line(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 2


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{1,}:?", c) or c == "" for c in cells) and any("-" in c for c in cells)


def tables(md: str) -> list[list[list[str]]]:
    """Every table in the text, as lists of rows of cells (separator rows removed).
    Lines inside fenced code blocks are not tables."""
    found: list[list[list[str]]] = []
    current: list[list[str]] = []
    fenced = False
    for line in md.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced and _is_table_line(line):
            cells = split_cells(line)
            if not _is_separator(cells) and any(c for c in cells):
                current.append(cells)
        else:
            if current:
                found.append(current)
            current = []
    if current:
        found.append(current)
    return found


def _after_title(md: str) -> str:
    m = re.search(r"^# .*$", md, re.M)
    return md[m.end():] if m else md


def _label(cell: str) -> str:
    return cell.replace("*", "").strip()


def parse_header(md: str, source: str) -> Header:
    """Read the first two-column, bold-label table after the title."""
    h = Header()
    body = _after_title(md)
    table = None
    for t in tables(body):
        if t and all(len(r) == 2 for r in t) and all(r[0].strip().startswith("*") for r in t):
            table = t
            break
    if table is None:
        h.warnings.append(f"{source}: no standard header table found after the title")
        return h
    seen: dict[str, str] = {}
    for raw_label, value in table:
        label = _label(raw_label)
        key = label.lower()
        if (key in LABELS or key in OPTIONAL_DATES) and key not in seen:
            seen[key] = value
        else:
            h.extra.append((label, value))
    for key, name in LABELS.items():
        if key not in seen:
            h.warnings.append(f"{source}: header has no {name} row")
    status = seen.get("status")
    if status is not None:
        canonical = next((s for s in STATUSES if s.lower() == status.strip().lower()), None)
        if canonical:
            h.status = canonical
        else:
            h.warnings.append(f"{source}: Status '{status}' is not one of {', '.join(STATUSES)}")
    review = seen.get("review")
    if review is not None:
        h.review = review
        h.review_kind = review.split(";", 1)[0].strip()
    owner = seen.get("owner")
    if owner is not None:
        h.owner = owner
    edited = seen.get("last edited")
    if edited is not None:
        h.last_edited = parse_date(edited)
        if h.last_edited is None:
            h.warnings.append(f"{source}: Last edited '{edited}' is not a date written as day month year")
    nxt = seen.get("next review")
    if nxt is not None:
        h.next_review = parse_date(nxt)
        if h.next_review is None:
            h.warnings.append(f"{source}: Next review '{nxt}' is not a date written as day month year")
    return h


def latest_change(md: str) -> str | None:
    """The Change cell of the last row of a revision history table."""
    for t in tables(md):
        head = [_label(c).lower() for c in t[0]]
        if head[:3] == ["version", "date", "change"] and len(t) > 1:
            last = t[-1]
            return last[2].strip() if len(last) > 2 else None
    return None
