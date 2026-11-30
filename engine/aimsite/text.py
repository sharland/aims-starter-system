"""Small text helpers shared by the parsers: work-tracker references and placeholders."""
from __future__ import annotations

import re

_PROTECTED = re.compile(r"<(pre|code)\b[^>]*>.*?</\1>", re.S)
_DANGLING = re.compile(r"\b(carried by|assessed in|see|held in|tracked in|recorded in|item in|item of|under|by|in|of|from)\s*(?=[.,;:)]|$)", re.I)
_PLACEHOLDER = re.compile(r"\{\{\s*org\.([A-Za-z0-9_]+)\s*\}\}")


# Example markers: <!-- example --> or <!-- example: replacement text --> opens a passage that is
# example content, <!-- /example --> closes it. The replacement text cannot contain "--".
# Matching is case-insensitive and whitespace inside the comment is free; the replacement
# text may wrap across lines and keeps its own case.
MARKER_OPEN = re.compile(r"<!--\s*example\s*(?::\s*(?P<text>(?s:(?:(?!--).)*?)))?\s*-->", re.I)
MARKER_CLOSE = re.compile(r"<!--\s*/\s*example\s*-->", re.I)
_MARKER_ANY = rf"(?:{MARKER_OPEN.pattern}|{MARKER_CLOSE.pattern})"
_MARKER_LINE = re.compile(rf"^[ \t]*{_MARKER_ANY}[ \t]*(?:\r?\n|\Z)", re.M | re.I)


def strip_markers(text: str) -> str:
    """Remove every example marker and keep what lies between them. A line that held
    only a marker goes with its line ending; an inline marker leaves its surroundings alone."""
    text = _MARKER_LINE.sub("", text)
    text = MARKER_OPEN.sub("", text)
    return MARKER_CLOSE.sub("", text)


def _tidy_around(text: str, at: int) -> str:
    """Tidy the few characters either side of a cut, and nothing else."""
    lo, hi = max(0, at - 3), min(len(text), at + 3)
    window = text[lo:hi]
    window = re.sub(r"[ \t]{2,}", " ", window)
    window = re.sub(r" +([,;.:)])", r"\1", window)
    window = re.sub(r"\( +", "(", window)
    window = window.replace("()", "")
    window = re.sub(r"\(\s*[,;]\s*", "(", window)
    window = re.sub(r"\s*[,;]\s*\)", ")", window)
    return text[:lo] + window + text[hi:]


class TicketFilter:
    """Removes work-tracker references (PREFIX-123) from text the site shows.

    The prefixes come from the manifest (`site.tickets`). With none configured every
    method is a no-op, so a site that has no tracker, or is happy to show its ticket
    numbers, loses nothing."""

    def __init__(self, prefixes: list[str] | tuple[str, ...] = ()) -> None:
        self.prefixes = [p for p in (str(x).strip() for x in prefixes) if p]
        if self.prefixes:
            ticket = r"(?:%s)-\d+" % "|".join(re.escape(p) for p in self.prefixes)
            self.pattern: str | None = ticket
            self._paren = re.compile(rf"\s*\((?:(?:see|cf\.|in|from|carried by)\s+)?{ticket}(?:\s*(?:,|and|;)\s*{ticket})*\)")
            self._one = re.compile(rf",?\s*\b{ticket}\b")
            self._any = re.compile(rf"\b{ticket}\b")
        else:
            self.pattern = None
            self._paren = self._one = self._any = None

    def _strip_plain(self, text: str) -> str:
        cuts: list[tuple[int, int]] = []
        for m in self._paren.finditer(text):
            cuts.append((m.start(), m.end()))
        for m in self._one.finditer(text):
            if not any(a <= m.start() < b for a, b in cuts):
                cuts.append((m.start(), m.end()))
        for a, b in sorted(cuts, reverse=True):
            text = text[:a] + text[b:]
            text = _tidy_around(text, a)
        return text.strip() if cuts else text

    def strip(self, text: str) -> str:
        """Remove ticket references and tidy only what they leave behind. Text inside
        <pre> and <code> elements is left exactly as it is."""
        if not self._any or not text:
            return text
        out: list[str] = []
        pos = 0
        for m in _PROTECTED.finditer(text):
            out.append(self._strip_plain(text[pos:m.start()]))
            out.append(m.group(0))
            pos = m.end()
        out.append(self._strip_plain(text[pos:]))
        return "".join(out)

    def has(self, text: str) -> bool:
        return bool(self._any and self._any.search(text))

    def find(self, text: str) -> list[str]:
        return self._any.findall(text) if self._any else []


def dangling_after_strip(stripped: str) -> list[str]:
    """Phrases a removed ticket reference leaves hanging ("carried by.", "assessed in)")."""
    plain = re.sub(r"<[^>]+>", " ", stripped)
    return [m.group(1) for m in _DANGLING.finditer(plain)]


def fill_placeholders(text: str, values: dict[str, str], source: str, warnings: list[str] | None = None) -> str:
    """Replace {{org.key}} with the value from the manifest's organisation block.
    An unknown key is left as written and reported once per source."""
    missing: list[str] = []

    def repl(m: re.Match) -> str:
        key = m.group(1)
        if key in values:
            return str(values[key])
        if key not in missing:
            missing.append(key)
        return m.group(0)

    out = _PLACEHOLDER.sub(repl, text)
    if warnings is not None:
        for key in missing:
            warnings.append(f"{source}: placeholder {{{{org.{key}}}}} has no value in the organisation block")
    return out


def plain_text(html: str) -> str:
    """Tags removed, entities left: enough for labels, sort keys and owner names."""
    return " ".join(re.sub(r"<[^>]+>", " ", html or "").split())
