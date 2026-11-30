"""Jinja2 environment and page rendering. Every function returns (path, html); the build
decides what is written."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import jinja2

from .clauses import ClauseRow, slug
from .crosswalks import Crosswalk
from .edit import CHANGE_SLOT, DATE_SLOT, ai_prompt, editable
from .documents import Document, LinkResolver, site_path, src_token
from .guide import Guide
from .header import date_words
from .manifest import Entry, Manifest
from .registers import Register
from .reset import RESET_WARNING, ResetPlan, removal_lines
from .standard import Standard
from .stats import review_state

IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")
STATUS_COLOURS = {"In use": "green", "Draft": "amber", "Not approved": "red", "Superseded": "grey"}
REVIEW_NAMES = {"overdue": "Review overdue", "soon": "Review due soon", "ok": "", "": ""}


@dataclass
class SiteContext:
    m: Manifest
    docs: dict[str, Document]
    cited: dict[str, list[str]]
    sat: dict[str, list[ClauseRow]]
    base_url: str
    built_on: date
    resolver: LinkResolver | None = None
    inventory: Register | None = None
    registers: list[Register] = field(default_factory=list)
    crosswalks: list[Crosswalk] = field(default_factory=list)
    guide: Guide | None = None
    standard: Standard | None = None
    theme_dir: Path | None = None
    templates_dir: Path | None = None
    handover: bool = False
    asset_v: str = ""          # changes when the theme or script does, so a browser never shows a stale copy
    index_v: str = ""          # the same for the search index

    def __post_init__(self) -> None:
        if self.resolver is None:
            self.resolver = LinkResolver(self.m, self.m.out_dir)
        self.registers = [r for r in self.registers if r.rows or r.columns]
        self.crosswalks = [c for c in self.crosswalks if c.rows]


def review_colour(kind: str | None) -> str:
    if not kind:
        return "none"
    if kind.startswith(("Independently reviewed", "Approved")):
        return "green"
    if kind.startswith("Author-reviewed"):
        return "amber"
    return "none"


def status_colour(status: str | None) -> str:
    return STATUS_COLOURS.get(status or "", "none")


def entry_href(e: Entry, reference_group: str = "Reference texts") -> str:
    """Site-root-relative link for an entry."""
    if e.scan or not e.source:
        return "reference.html"
    return site_path(e)


def group_href(group: str, reference_group: str = "Reference texts") -> str:
    return "reference.html" if group == reference_group else f"groups/{slug(group)}.html"


_ENVS: dict[Path, jinja2.Environment] = {}


def make_env(templates_dir: Path) -> jinja2.Environment:
    """One environment per templates folder; Jinja caches compiled templates inside it."""
    templates_dir = Path(templates_dir).resolve()
    env = _ENVS.get(templates_dir)
    if env is not None:
        return env
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(templates_dir)),
        autoescape=jinja2.select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["date_words"] = date_words
    env.filters["slug"] = slug
    env.filters["status_colour"] = status_colour
    env.filters["review_colour"] = review_colour
    _ENVS[templates_dir] = env
    return env


def default_templates_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "templates"


def nav_items(ctx: SiteContext) -> list[tuple[str, str, str]]:
    """(label, href, page key) for the top bar. Pages with nothing to show are left out."""
    items = [("Overview", "index.html", "index"), ("Clauses and controls", "clauses-and-controls.html", "standard"),
             ("Documents", "documents.html", "documents"), ("Registers", "registers.html", "registers")]
    if ctx.crosswalks:
        items.append(("Crosswalk", "crosswalk.html", "crosswalk"))
    items.append(("Open items", "open-items.html", "open-items"))
    return items


def standard_links(ctx: SiteContext) -> list[tuple[str, str, str]]:
    """(title, href, key) for the sidebar's first section: the ways into the standard."""
    links = [("Clauses 4 to 10", "clauses-and-controls.html#clauses", "std-clauses"),
             ("Annex A controls", "clauses-and-controls.html#controls", "std-controls")]
    if ctx.crosswalks:
        links.append(("Crosswalk", "crosswalk.html", "crosswalk"))
        links.append(("Frameworks", "frameworks.html", "frameworks"))       # shown as a sub entry of the one above
    if ctx.m.feature("guide") and ctx.guide and ctx.guide.steps:
        links.append(("Where to start", "guide.html", "guide"))
    if show_edit(ctx):
        links.append(("Editing this site", "editing.html", "editing"))
    return links


def register_links(ctx: SiteContext) -> list[tuple[str, str, str]]:
    """(title, href, key) for the sidebar's registers list."""
    links = [(ctx.m.inventory_label, "inventory.html", "inventory")]
    links += [(r.spec.title, r.href, f"register-{r.spec.id}") for r in ctx.registers]
    if ctx.m.feature("owners"):
        links.append(("Owners", "owners.html", "owners"))
    return links


def show_maintenance(ctx: SiteContext) -> bool:
    """The maintenance page and its footer link exist when rebuild or reset is on, except in a
    handover copy. Editing has its own page, so it alone does not make one."""
    return (ctx.m.action("rebuild") or ctx.m.action("reset")) and not ctx.handover


def show_edit(ctx: SiteContext) -> bool:
    """The editing page, the buttons and the script exist when editing is on, except in a handover copy."""
    return ctx.m.action("edit") and not ctx.handover


def base_vars(ctx: SiteContext, depth: int, page: str, current_group: str | None = None, key: str = "") -> dict:
    m = ctx.m
    rel = ctx.base_url if ctx.base_url else "../" * depth
    groups = []
    for g in m.groups:
        entries = [e for e in m.entries if e.group == g]
        groups.append({"name": g, "href": group_href(g, m.reference_group), "entries": entries, "current": g == current_group})
    theme = ctx.theme_dir
    return {
        "site_name": m.site_name,
        "lang": m.lang,
        "rel": rel,
        "page": page,
        "key": key or page,
        "nav": nav_items(ctx),
        "groups": groups,
        "register_links": register_links(ctx),
        "standard_links": standard_links(ctx),
        "has_guide": bool(ctx.m.feature("guide") and ctx.guide and ctx.guide.steps),
        "has_crosswalk": bool(ctx.crosswalks),
        "elsewhere": m.elsewhere,
        "built_on": ctx.built_on,
        "asset_v": ctx.asset_v,
        "index_v": ctx.index_v,
        "has_logo": bool(theme and (theme / "logo.svg").is_file()),
        "handover": ctx.handover,
        "reference_group": m.reference_group,
        "approver": m.approver,
        "soon_days": m.review_due_days,
        "show_health": m.feature("health") and not ctx.handover,
        "show_maintenance": show_maintenance(ctx),
        "show_edit": show_edit(ctx),
        "entry_href": lambda e: entry_href(e, m.reference_group),
        "group_href": lambda g: group_href(g, m.reference_group),
        "review_names": REVIEW_NAMES,
    }


def _page(ctx: SiteContext, relpath: str, template: str, variables: dict) -> tuple[str, str]:
    env = make_env(ctx.templates_dir or default_templates_dir())
    html = env.get_template(template).render(**variables)
    return relpath, ctx.resolver.resolve(html, variables["rel"])


def _doc_row(ctx: SiteContext, e: Entry) -> dict:
    doc = ctx.docs.get(e.id)
    state = review_state(doc, ctx.built_on, ctx.m.review_due_days) if doc else ""
    return {"entry": e, "doc": doc, "header": doc.header if doc else None,
            "href": entry_href(e, ctx.m.reference_group),
            "lives_in": Path(e.source).parent.as_posix() if e.source else "",
            "lives_name": ctx.m.lives_name(e.lives), "review_state": state}


def render_document(ctx: SiteContext, doc_or_entry: Document | Entry) -> tuple[str, str]:
    doc = doc_or_entry if isinstance(doc_or_entry, Document) else None
    entry = doc.entry if doc else doc_or_entry
    suffix = Path(entry.source).suffix.lower() if entry.source else ""
    cited = [ctx.docs[i] for i in ctx.cited.get(entry.id, []) if i in ctx.docs]
    v = base_vars(ctx, 1, "document", entry.group)
    is_image = suffix in IMAGE_SUFFIXES
    v.update({
        "entry": entry,
        "doc": doc,
        "title": doc.title if doc else entry.title,
        "header": doc.header if doc else None,
        "source_href": src_token(entry.source) if entry.source else "",
        "show_source": ctx.resolver.shows_source(entry),
        "lives_name": ctx.m.lives_name(entry.lives),
        "lives_in": Path(entry.source).parent.as_posix() if entry.source else "",
        "is_image": is_image,
        "is_pdf": suffix == ".pdf",
        "satisfies": ctx.sat.get(entry.id, []),
        "cited_by": cited,
        "review_state": review_state(doc, ctx.built_on, ctx.m.review_due_days) if doc else "",
    })
    # Only an entry the settings file lists: the server looks a document up there and nowhere
    # else, so a file found by the reference scan would get buttons that lead to a refusal.
    listed = any(e is entry for e in ctx.m.entries)
    can_edit = bool(show_edit(ctx) and doc is not None and listed and editable(ctx.m, entry))
    v.update({"editable": can_edit, "ai_prompt": ai_prompt(ctx.m, entry) if can_edit else "",
              "change_slot": CHANGE_SLOT, "date_slot": DATE_SLOT})
    return _page(ctx, site_path(entry), "document.html", v)


def render_group(ctx: SiteContext, group: str) -> tuple[str, str]:
    rows = [_doc_row(ctx, e) for e in ctx.m.entries if e.group == group]
    v = base_vars(ctx, 1, "group", group)
    v.update({"group": group, "rows": rows})
    return _page(ctx, group_href(group, ctx.m.reference_group), "group.html", v)


def render_index(ctx: SiteContext, ov) -> tuple[str, str]:
    v = base_vars(ctx, 0, "index")
    v.update({"ov": ov, "guide": ctx.guide if ctx.m.feature("guide") else None, "std": ctx.standard})
    return _page(ctx, "index.html", "index.html", v)


def render_standard(ctx: SiteContext) -> tuple[str, str]:
    """Clauses and controls: every clause and control, with what each source says about it."""
    v = base_vars(ctx, 0, "standard")
    v.update({"std": ctx.standard})
    return _page(ctx, "clauses-and-controls.html", "standard.html", v)


def render_forward(ctx: SiteContext, relpath: str, target: str, title: str, anchors: dict[str, str] | None = None) -> tuple[str, str]:
    """A page that only sends the reader on: left at an address that used to be a page, so
    that bookmarks and old links still arrive. `anchors` maps an old in-page link to the new one."""
    v = base_vars(ctx, relpath.count("/"), "forward")
    v.update({"target": target, "title": title, "anchors": anchors or {}})
    return _page(ctx, relpath, "_forward.html", v)


def render_open_items(ctx: SiteContext, o) -> tuple[str, str]:
    v = base_vars(ctx, 0, "open-items")
    v.update({"o": o})
    return _page(ctx, "open-items.html", "open_items.html", v)


def render_documents(ctx: SiteContext) -> tuple[str, str]:
    v = base_vars(ctx, 0, "documents")
    sections = []
    for g in ctx.m.groups:
        if g == ctx.m.reference_group:
            continue
        sections.append({"name": g, "href": group_href(g, ctx.m.reference_group),
                         "rows": [_doc_row(ctx, e) for e in ctx.m.entries if e.group == g]})
    v.update({"sections": sections})
    return _page(ctx, "documents.html", "documents.html", v)


def render_reference(ctx: SiteContext, folders) -> tuple[str, str]:
    v = base_vars(ctx, 0, "reference", ctx.m.reference_group)
    v.update({"folders": folders, "licensed_line": ctx.m.licensed_line,
              "lives_names": {f.entry.id: ctx.m.lives_name(f.entry.lives) for f in folders}})
    return _page(ctx, "reference.html", "reference.html", v)


def render_inventory(ctx: SiteContext) -> tuple[str, str]:
    v = base_vars(ctx, 0, "registers", key="inventory")
    v.update({"reg": ctx.inventory if ctx.inventory and ctx.inventory.columns else None,
              "inventory_url": ctx.m.inventory_url, "inventory_label": ctx.m.inventory_label,
              "data_dir": _rel_to_root(ctx.m.data_dir, ctx.m)})
    return _page(ctx, "inventory.html", "inventory.html", v)


def _rel_to_root(path: Path, m: Manifest) -> str:
    try:
        return Path(path).resolve().relative_to(m.root).as_posix()
    except ValueError:
        return Path(path).name


def render_register(ctx: SiteContext, reg: Register) -> tuple[str, str]:
    v = base_vars(ctx, 1, "registers", key=f"register-{reg.spec.id}")
    v.update({"reg": reg, "title": reg.spec.title})
    return _page(ctx, reg.href, "register.html", v)


def render_registers(ctx: SiteContext) -> tuple[str, str]:
    v = base_vars(ctx, 0, "registers")
    v.update({"registers": ctx.registers,
              "inventory": ctx.inventory if ctx.inventory and ctx.inventory.rows else None,
              "inventory_label": ctx.m.inventory_label, "data_dir": _rel_to_root(ctx.m.data_dir, ctx.m),
              "owners_on": ctx.m.feature("owners")})
    return _page(ctx, "registers.html", "registers.html", v)


def _crosswalk_vars(ctx: SiteContext) -> dict:
    """What the crosswalk and the frameworks page both need. The store key is the same on
    both, which is how a choice made on one is the choice shown on the other."""
    return {"crosswalks": ctx.crosswalks, "std": ctx.standard, "max_columns": ctx.m.crosswalk_max,
            "store_key": f"aims-crosswalks-{slug(ctx.m.site_name)}", "data_dir": _rel_to_root(ctx.m.data_dir, ctx.m)}


def render_crosswalk(ctx: SiteContext) -> tuple[str, str]:
    """One table: this standard down the side, the chosen frameworks across."""
    v = base_vars(ctx, 0, "crosswalk")
    v.update(_crosswalk_vars(ctx))
    return _page(ctx, "crosswalk.html", "crosswalk.html", v)


def render_frameworks(ctx: SiteContext) -> tuple[str, str]:
    """The frameworks a crosswalk can show: what each is, and which are chosen."""
    v = base_vars(ctx, 0, "crosswalk", key="frameworks")
    v.update(_crosswalk_vars(ctx))
    return _page(ctx, "frameworks.html", "frameworks.html", v)


def render_owners(ctx: SiteContext, groups) -> tuple[str, str]:
    v = base_vars(ctx, 0, "registers", key="owners")
    for g in groups:
        g.rows = [_doc_row(ctx, d.entry) for d in g.docs]
    v.update({"owner_groups": groups})
    return _page(ctx, "owners.html", "owners.html", v)


def render_guide(ctx: SiteContext) -> tuple[str, str]:
    v = base_vars(ctx, 0, "guide")
    v.update({"guide": ctx.guide})
    return _page(ctx, "guide.html", "guide.html", v)


def render_search(ctx: SiteContext) -> tuple[str, str]:
    v = base_vars(ctx, 0, "search")
    return _page(ctx, "search.html", "search.html", v)


def render_health(ctx: SiteContext, warnings: list[str]) -> tuple[str, str]:
    """The build's warnings, grouped by the file each one is about."""
    by_source: dict[str, list[str]] = {}
    for w in warnings:
        source, sep, message = w.partition(": ")
        if not sep:
            source, message = "Build", w
        by_source.setdefault(source, [])
        if message not in by_source[source]:
            by_source[source].append(message)
    targets = {d.entry.source: site_path(d.entry) for d in ctx.docs.values()}
    groups = [{"source": s, "messages": msgs, "href": targets.get(s, "")} for s, msgs in sorted(by_source.items())]
    v = base_vars(ctx, 0, "health")
    v.update({"health_groups": groups, "total": sum(len(g["messages"]) for g in groups)})
    return _page(ctx, "health.html", "health.html", v)


def render_maintenance(ctx: SiteContext, plan: ResetPlan | None) -> tuple[str, str]:
    """The actions this folder allows, and for the reset, exactly what it would do."""
    v = base_vars(ctx, 0, "maintenance")
    warning_word, _, warning_text = RESET_WARNING.partition(". ")
    v.update({"rebuild_on": ctx.m.action("rebuild"), "plan": plan,
              "removal_lines": removal_lines(plan) if plan else [],
              "warning_word": warning_word, "warning_text": warning_text})
    return _page(ctx, "maintenance.html", "maintenance.html", v)


def render_editing(ctx: SiteContext) -> tuple[str, str]:
    """How editing works here, for the one editor and for everyone who wants a change."""
    v = base_vars(ctx, 0, "editing")
    v.update({"editor": ctx.m.editor})
    return _page(ctx, "editing.html", "editing.html", v)


def render_edit(ctx: SiteContext) -> tuple[str, str]:
    """The one page where the editor changes a document; its script asks the local server for the rest."""
    return _page(ctx, "edit.html", "edit.html", base_vars(ctx, 0, "edit"))


def render_handover(ctx: SiteContext) -> tuple[str, str]:
    v = base_vars(ctx, 0, "handover")
    sections = []
    for g in ctx.m.groups:
        if g == ctx.m.reference_group:
            continue
        rows = [_doc_row(ctx, e) for e in ctx.m.entries if e.group == g]
        if rows:
            sections.append({"name": g, "rows": rows})
    v.update({"sections": sections})
    return _page(ctx, "handover.html", "handover.html", v)
