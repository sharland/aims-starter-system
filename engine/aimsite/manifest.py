"""The manifest: the single list of what the site shows, and every setting that is
particular to the organisation whose management system this is."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import yaml

from .text import TicketFilter, fill_placeholders, strip_markers

SOURCE_LINKS = ("relative", "copy", "none")
FEATURES = ("guide", "owners", "health")
ACTIONS = ("rebuild", "reset", "edit")
REGISTER_KINDS = ("table", "soa", "systems", "risks", "actions")
# Status words a register column may carry, by the colour they show as. A register can
# replace or extend this with its own `status_map`.
STATUS_WORDS = {
    "green": ["implemented", "in use", "met", "approved", "done", "closed", "complete", "completed", "yes", "accepted",
              "treated", "low", "current"],
    "amber": ["partly implemented", "partly", "partial", "draft", "in progress", "planned", "medium", "under review",
              "due soon"],
    "red": ["not implemented", "open", "not met", "overdue", "missing", "high", "not started", "not approved",
            "declined", "rejected"],
    "grey": ["not applicable", "n/a", "superseded", "retired", "no"],
}


@dataclass
class Entry:
    id: str
    title: str
    group: str
    source: str                      # relative to root, forward slashes; "" for name-only entries
    lives: str = "local"
    url: str | None = None
    clauses: list[str] = field(default_factory=list)
    scan: bool = False
    attribution: str | None = None
    example: bool = False            # the whole document is an example, removed by a reset

    @property
    def is_markdown(self) -> bool:
        return self.source.lower().endswith(".md")


@dataclass
class RegisterSpec:
    id: str
    title: str
    kind: str = "table"
    file: str | None = None           # CSV or YAML under the data folder
    doc: str | None = None            # or: the id of a listed document holding the table
    match: list[str] = field(default_factory=list)   # the table's first header cells
    status_column: str | None = None
    status_map: dict[str, list[str]] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)
    key_column: str | None = None
    intro: str | None = None
    by_ref: bool = False              # its key column holds clause or control references
    example: str = ""                 # "" | "rows" (all data rows are examples) | "keep" (rows stay, other columns clear)
    example_keep: list[str] = field(default_factory=list)   # with "keep": the columns that stay


@dataclass
class CrosswalkSpec:
    id: str
    title: str
    version: str = ""
    attribution: str = ""
    note: str = ""
    url: str = ""                     # the framework's home page
    kind: str = ""                    # standard | law | framework | guidance
    jurisdiction: str = ""
    access: str = ""                  # open | paid (the text has to be bought)
    depth: str = ""                   # full | outline (mapped at the level of whole clauses only)
    obtain: list[tuple[str, str]] = field(default_factory=list)   # label, address: where the text can be had officially
    file: str | None = None           # a file under data/crosswalks/
    doc: str | None = None            # or: the id of a listed document
    tables: list[dict] = field(default_factory=list)   # {key, target, note} column names


@dataclass
class Manifest:
    site_name: str
    root: Path
    groups: list[str]
    entries: list[Entry]
    elsewhere: list[tuple[str, str]]
    exclude: list[str]
    # Where things are. Defaults keep the layout the engine was first built for.
    config_path: Path = Path("manifest.yaml")
    content: str = "company"
    data_dir: Path = Path("data")
    out_dir: Path = Path("site")
    state_dir: Path = Path(".")
    handover_dir: Path = Path("handover")
    index_source: str = "company/aims/README.md"
    open_items_source: str = "company/records/aims-open-items.md"
    # Who and what the organisation is.
    lang: str = "en-GB"
    company_line: str | None = None
    approver: str = ""
    queue_heading: str = "waiting for"
    lives: dict[str, str] = field(default_factory=dict)
    ticket_prefixes: list[str] = field(default_factory=list)
    code_pattern: str | None = None
    tool_words: list[str] = field(default_factory=list)
    licensed_line: str = "Licensed copy; not reproduced here"
    inventory_url: str | None = None
    inventory_label: str = "AI inventory"
    reference_group: str = "Reference texts"
    copy_check: list[str] | None = None
    theme: str = "plain"
    source_links: str = "relative"
    review_due_days: int = 30
    features: dict[str, bool] = field(default_factory=dict)
    actions: dict[str, bool] = field(default_factory=dict)       # absent means off
    reset_organisation: bool = False                             # a reset also blanks the organisation block
    reset_prompts: dict[str, str] = field(default_factory=dict)
    backups_dir: Path = Path("reset-backups")
    editor: str = ""                                             # named as the editor on the Editing this site page
    edit_build_command: str = ""                                 # the command that builds the site again
    edit_ai_rules: list[str] = field(default_factory=list)       # house rules given to the AI with every edit request
    edit_backups_dir: Path = Path("edit-backups")
    organisation: dict[str, str] = field(default_factory=dict)
    placeholders: bool = False
    registers: list[RegisterSpec] = field(default_factory=list)
    crosswalks: list[CrosswalkSpec] = field(default_factory=list)
    crosswalk_library: list[str] = field(default_factory=list)   # entries of the engine's library to switch on
    crosswalk_default: list[str] = field(default_factory=list)   # the ones shown to someone who has not chosen
    crosswalk_max: int = 3                                       # how many can be shown beside ISO/IEC 42001 at once; 0 is no limit
    standard_sources: list[dict] = field(default_factory=list)   # tables in documents read into the clauses and controls page
    problems: list[str] = field(default_factory=list)
    link_targets: dict = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self.tickets = TicketFilter(self.ticket_prefixes)

    def by_id(self, id: str) -> Entry | None:
        return next((e for e in self.entries if e.id == id), None)

    def by_source(self, source: str) -> Entry | None:
        source = source.replace("\\", "/")
        return next((e for e in self.entries if e.source == source), None)

    def feature(self, name: str) -> bool:
        return bool(self.features.get(name, True))

    def action(self, name: str) -> bool:
        return bool(self.actions.get(name, False))

    def fill(self, text: str, source: str, warnings: list[str] | None = None) -> str:
        """Example markers removed, then placeholders filled from the organisation block
        when the site has opted in."""
        text = strip_markers(text)
        if not self.placeholders or "{{" not in text:
            return text
        return fill_placeholders(text, self.organisation, source, warnings)

    def lives_name(self, lives: str) -> str:
        return self.lives.get(lives, "")

    @property
    def iso_dirs(self) -> list[Path]:
        """Folders holding licensed standards text: read only by the copy check."""
        names = self.copy_check if self.copy_check is not None else [x for x in self.exclude if "iso" in Path(x).name.lower()]
        return [self.root / x for x in names]


def _posix(value) -> str:
    return str(value or "").replace("\\", "/").strip("/") if value not in (".", "./") else ""


def _flag(value, problems: list[str], problem: str) -> bool:
    """A switch that only the YAML boolean true turns on. Absent or false is off; anything
    else (such as "yes" in quotes, or "disabled") is off too, and is reported."""
    if value is True:
        return True
    if value is not False and value is not None:
        problems.append(problem)
    return False


def _settings_block(raw: dict, key: str, problems: list[str], consequence: str) -> dict:
    """A top-level block of named settings; one that is not a mapping counts as absent."""
    block = raw.get(key)
    if block is None:
        return {}
    if not isinstance(block, dict):
        problems.append(f"manifest: '{key}' is not a set of named settings; {consequence}")
        return {}
    return block


def _entry(raw: dict, problems: list[str]) -> Entry:
    return Entry(
        id=str(raw["id"]),
        title=str(raw.get("title", raw["id"])),
        group=str(raw.get("group", "")),
        source=str(raw.get("source") or "").replace("\\", "/"),
        lives=str(raw.get("lives", "local")),
        url=raw.get("url") or None,
        clauses=[str(c) for c in raw.get("clauses") or []],
        scan=bool(raw.get("scan", False)),
        attribution=raw.get("attribution") or None,
        example=_flag(raw.get("example"), problems,
                      f"manifest: entry '{raw['id']}' has an example setting that is not true or false; ignored"),
    )


def _pairs(raw, problems: list[str], what: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for x in raw or []:
        if isinstance(x, dict) and x.get("label") and x.get("url"):
            out.append((str(x["label"]), str(x["url"])))
        elif isinstance(x, (list, tuple)) and len(x) >= 2:
            out.append((str(x[0]), str(x[1])))
        else:
            problems.append(f"manifest: {what} entry {x!r} is not a [label, url] pair; left out")
    return out


_LABEL_URL = re.compile(r"^(.*?)\s*(https?://\S+)$")


def link_pairs(raw) -> list[tuple[str, str]]:
    """Labelled addresses, however they were written: a list of [label, url] pairs, a
    mapping of label to url, or one line of "Label https://www.example.org/a; Label https://www.example.org/b"."""
    if isinstance(raw, dict):
        return [(str(k), str(v)) for k, v in raw.items() if v]
    if isinstance(raw, str):
        out = []
        for part in re.split(r";\s+", raw.strip()):
            m = _LABEL_URL.match(part.strip())
            if m:
                out.append((m.group(1).strip(" :,") or m.group(2), m.group(2)))
        return out
    return _pairs(raw, [], "")


def _example_setting(raw: dict, problems: list[str]) -> tuple[str, list[str]]:
    setting = raw.get("example")
    if setting is None:
        return "", []
    if setting == "rows":
        return "rows", []
    if isinstance(setting, dict) and set(setting) == {"keep"} and isinstance(setting["keep"], list):
        return "keep", [str(c) for c in setting["keep"]]
    problems.append(f"manifest: register '{raw['id']}' has an example setting that is not 'rows' or {{keep: [...]}}")
    return "", []


def _register(raw: dict, problems: list[str]) -> RegisterSpec:
    status_map = {str(k).lower(): [str(v).lower() for v in (vals or [])] for k, vals in (raw.get("status_map") or {}).items()}
    example, example_keep = _example_setting(raw, problems)
    return RegisterSpec(
        id=str(raw["id"]), title=str(raw.get("title", raw["id"])), kind=str(raw.get("kind", "table")),
        file=_posix(raw.get("file")) or None, doc=str(raw["doc"]) if raw.get("doc") else None,
        match=[str(c) for c in raw.get("match") or []], status_column=raw.get("status_column") or None,
        status_map=status_map, required=[str(c) for c in raw.get("required") or []],
        key_column=raw.get("key_column") or None, intro=raw.get("intro") or None,
        by_ref=bool(raw.get("by_ref", False)), example=example, example_keep=example_keep,
    )


def _crosswalk(raw: dict) -> CrosswalkSpec:
    return CrosswalkSpec(
        id=str(raw["id"]), title=str(raw.get("title", raw["id"])), version=str(raw.get("version") or ""),
        attribution=str(raw.get("attribution") or ""), note=str(raw.get("note") or ""),
        url=str(raw.get("url") or ""), kind=str(raw.get("kind") or ""), jurisdiction=str(raw.get("jurisdiction") or ""),
        access=str(raw.get("access") or ""), depth=str(raw.get("depth") or ""), obtain=link_pairs(raw.get("obtain")),
        file=_posix(raw.get("file")) or None, doc=str(raw["doc"]) if raw.get("doc") else None,
        tables=[dict(t) for t in raw.get("tables") or []],
    )


def load_manifest(path: Path) -> Manifest:
    """Read the manifest. Unless `paths.root` says otherwise, the folder root is the parent
    of the manifest's own folder."""
    path = Path(path).resolve()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("the manifest is not a mapping of settings")
    here = path.parent
    site = raw.get("site") or {}
    paths = raw.get("paths") or {}
    sources = raw.get("sources") or {}
    problems: list[str] = []

    root = (here / str(paths.get("root", ".."))).resolve()
    content = _posix(paths.get("content", "company"))

    def under_root(key: str, default: Path) -> Path:
        return (root / str(paths[key])).resolve() if paths.get(key) else default

    approver = site.get("approver") or {}
    if isinstance(approver, str):
        approver = {"name": approver}
    codes = site.get("codes") or {}
    inventory = site.get("inventory") or {}
    source_links = str(site.get("source_links", "relative"))
    if source_links not in SOURCE_LINKS:
        problems.append(f"manifest: unknown source_links '{source_links}'; using relative")
        source_links = "relative"
    prefix = f"{content}/" if content else ""
    organisation = {str(k): str(v) for k, v in (raw.get("organisation") or {}).items()}
    placeholders = bool(site.get("placeholders", False))

    def named(value) -> str:
        """A display string from the manifest, with placeholders filled when the site uses them."""
        text = str(value or "")
        return fill_placeholders(text, organisation, "manifest", problems) if placeholders and "{{" in text else text

    # `crosswalks` is either a plain list of sources, or a block of settings with the
    # sources under `sources`.
    cw_raw = raw.get("crosswalks") or []
    cw_settings = cw_raw if isinstance(cw_raw, dict) else {}
    cw_sources = (cw_settings.get("sources") or []) if isinstance(cw_raw, dict) else cw_raw
    entries = [_entry(e, problems) for e in raw.get("entries") or []]
    for e in entries:
        e.title = named(e.title)
    actions: dict[str, bool] = {}
    for k, v in _settings_block(raw, "actions", problems, "every action is off").items():
        name = str(k)
        if name not in ACTIONS:
            problems.append(f"manifest: unknown action '{name}'")
        actions[name] = _flag(v, problems, f"manifest: action '{name}' must be true or false; treated as off")
    reset = _settings_block(raw, "reset", problems, "the reset's settings are ignored")
    edit = _settings_block(raw, "edit", problems, "the edit settings are ignored")
    ai_rules = edit.get("ai_rules")
    if ai_rules is None:
        ai_rules = []
    elif not isinstance(ai_rules, list):
        problems.append("manifest: edit.ai_rules must be a list; ignored")
        ai_rules = []
    ai_rules = [str(x) for x in ai_rules]
    registers = [_register(r, problems) for r in raw.get("registers") or []]
    return Manifest(
        site_name=named(site.get("name", "AIMS")),
        root=root,
        groups=[str(g) for g in raw.get("groups") or []],
        entries=entries,
        elsewhere=_pairs(raw.get("elsewhere"), problems, "elsewhere"),
        exclude=[str(x).replace("\\", "/").rstrip("/") for x in raw.get("exclude") or []],
        config_path=path,
        content=content,
        data_dir=under_root("data", here / "data"),
        out_dir=under_root("out", here / "site"),
        state_dir=under_root("state", here),
        handover_dir=under_root("handover", under_root("state", here) / "handover"),
        index_source=_posix(sources.get("index", f"{prefix}aims/README.md")),
        open_items_source=_posix(sources.get("open_items", f"{prefix}records/aims-open-items.md")),
        lang=str(site.get("lang", "en-GB")),
        company_line=named(site.get("company_line")) or None,
        approver=named(approver.get("name")),
        queue_heading=str(approver.get("queue_heading") or "waiting for").lower(),
        lives={str(k): str(v) for k, v in (site.get("lives") or {}).items()},
        ticket_prefixes=[str(p) for p in site.get("tickets") or []],
        code_pattern=codes.get("pattern") or None,
        tool_words=[str(w) for w in codes.get("tool_words") or []],
        licensed_line=str(site.get("licensed_line") or "Licensed copy; not reproduced here"),
        inventory_url=inventory.get("url") or None,
        inventory_label=named(inventory.get("label") or "AI inventory"),
        reference_group=str(site.get("reference_group") or "Reference texts"),
        copy_check=[_posix(x) for x in site["copy_check"]] if site.get("copy_check") is not None else None,
        theme=str(site.get("theme") or "plain"),
        source_links=source_links,
        review_due_days=int(site.get("review_due_days", 30)),
        features={str(k): bool(v) for k, v in (raw.get("features") or {}).items()},
        actions=actions,
        reset_organisation=_flag(reset.get("organisation"), problems,
                                 "manifest: reset.organisation must be true or false; treated as off"),
        reset_prompts={str(k): str(v) for k, v in (reset.get("prompts") or {}).items()},
        backups_dir=under_root("backups", root / "reset-backups"),
        editor=named(edit.get("editor")),
        edit_build_command=str(edit.get("build_command") or ""),
        edit_ai_rules=ai_rules,
        edit_backups_dir=under_root("edit_backups", here / "edit-backups"),
        organisation=organisation,
        placeholders=placeholders,
        registers=registers,
        crosswalks=[_crosswalk(c) for c in cw_sources],
        crosswalk_library=[str(x) for x in cw_settings.get("library") or []],
        crosswalk_default=[str(x) for x in cw_settings.get("default") or []],
        crosswalk_max=max(0, int(cw_settings.get("max_columns", 3))),
        standard_sources=[dict(s) for s in (raw.get("standard") or {}).get("sources") or [] if isinstance(s, dict)],
        problems=problems,
    )


def _under(rel: str, folder: str) -> bool:
    return rel == folder or rel.startswith(folder + "/")


def is_excluded(m: Manifest, rel: str) -> bool:
    return any(_under(rel, x) for x in m.exclude)


def structure_files(m: Manifest) -> list[str]:
    """Markdown the build reads as structure rather than as documents: the index, the open
    items file, and the README of every scanned folder and of the folders above it."""
    known = [m.index_source, m.open_items_source]
    for e in m.entries:
        if not (e.scan and e.source):
            continue
        parts = e.source.split("/")
        floor = len(m.content.split("/")) if m.content else 0
        for i in range(len(parts), floor, -1):
            known.append("/".join(parts[:i]) + "/README.md")
    return known


def validate(m: Manifest, known: Iterable[str] = ()) -> list[str]:
    """Warnings about the manifest: never fatal, always visible."""
    warnings: list[str] = list(m.problems)
    seen: set[str] = set()
    for e in m.entries:
        if e.id in seen:
            warnings.append(f"manifest: duplicate id '{e.id}'")
        seen.add(e.id)
        if e.source and not (m.root / e.source).exists():
            warnings.append(f"manifest: source missing for '{e.id}': {e.source}")
        if e.group and e.group not in m.groups:
            warnings.append(f"manifest: unknown group '{e.group}' on '{e.id}'")
        if e.lives != "local" and e.lives not in m.lives:
            warnings.append(f"manifest: unknown lives '{e.lives}' on '{e.id}'")
    for r in m.registers:
        if r.kind not in REGISTER_KINDS:
            warnings.append(f"manifest: register '{r.id}' has unknown kind '{r.kind}'")
        if not r.file and not r.doc:
            warnings.append(f"manifest: register '{r.id}' names neither a file nor a doc")
    if m.action("edit") and not m.editor:
        warnings.append("manifest: actions.edit is on but edit.editor names nobody")
    listed = {e.source for e in m.entries if e.source}
    scan_folders = [e.source for e in m.entries if e.scan and e.source]
    known_set = {k.replace("\\", "/") for k in known} | set(structure_files(m))
    content_dir = m.root / m.content if m.content else m.root
    if content_dir.is_dir():
        for p in sorted(content_dir.rglob("*.md")):
            rel = p.relative_to(m.root).as_posix()
            if is_excluded(m, rel):
                continue
            if rel in listed or rel in known_set or any(_under(rel, f) for f in scan_folders):
                continue
            warnings.append(f"manifest: {rel} is not listed")
    return warnings
