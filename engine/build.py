"""Build the management system site from the folder of documents.

    python build.py              build; only pages whose content changed are rewritten
    python build.py --all        ignore the cache of parsed documents and parse everything again
    python build.py --handover   also write a self-contained zip for an auditor or reviewer
    python build.py --reset --dry-run       say what a reset to empty templates would do
    python build.py --reset --confirm NAME  do it (NAME is the site's name), then build

Options: --config <manifest file>  --root <folder root>  --out <folder>  --base-url <prefix>
         --today YYYY-MM-DD
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import re
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from aimsite.checks import run_checks  # noqa: E402
from aimsite.clauses import parse_clause_table, slug  # noqa: E402
from aimsite.crosswalks import library_files, load_crosswalks  # noqa: E402
from aimsite.documents import Document, LinkResolver, link_targets, load_document, site_path  # noqa: E402
from aimsite.guide import build_guide, load_catalogue  # noqa: E402
from aimsite.header import date_words  # noqa: E402
from aimsite.manifest import Entry, Manifest, load_manifest, validate  # noqa: E402
from aimsite.openitems import OpenItems, parse_open_items  # noqa: E402
from aimsite.reference import reference_entries, render_readmes, scan_reference  # noqa: E402
from aimsite.registers import load_registers  # noqa: E402
from aimsite.reset import RESET_WARNING, ResetPlan, ResetRefused, plan_or_refuse, plan_reset, removal_lines, run_reset  # noqa: E402
from aimsite import render as R  # noqa: E402
from aimsite.search import build_index, index_script  # noqa: E402
from aimsite.standard import Catalogue, attach_crosswalks, build_standard  # noqa: E402
from aimsite.state import (STATE_FILE, cache_get, cache_key, cache_put, engine_salt, load_state, org_hash,  # noqa: E402
                           prune_cache, save_state, write_if_changed)
from aimsite.stats import cited_by, compute_overview, owners, review_warnings, satisfies  # noqa: E402

MANAGED_DIRS = ("docs", "groups", "registers", "crosswalks", "files", "assets")


@dataclass
class Report:
    rendered: list[str] = field(default_factory=list)     # written this run
    skipped: list[str] = field(default_factory=list)      # already up to date
    warnings: list[str] = field(default_factory=list)
    seconds: float = 0.0
    handover: Path | None = None


def find_config(root: Path | None = None, config: Path | None = None) -> Path:
    """The manifest to build from: the one named, else the one in the given folder root,
    else the one beside this script, else the one in the folder above it."""
    if config:
        return Path(config)
    if root:
        root = Path(root)
        for candidate in (root / "aims-site" / "manifest.yaml", root / "site-config.yaml", root / "manifest.yaml"):
            if candidate.is_file():
                return candidate
        return root / "aims-site" / "manifest.yaml"
    for candidate in (HERE / "manifest.yaml", HERE.parent / "site-config.yaml"):
        if candidate.is_file():
            return candidate
    return HERE / "manifest.yaml"


FONT_TYPES = {".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}
_FONT_URL = re.compile(r"""url\((["']?)(fonts/[^)"']+)\1\)""")


def theme_css(theme_dir: Path) -> tuple[bytes, set[str]]:
    """The theme's stylesheet with its font files written into it, and which files those
    were. A font fetched as a separate file arrives after the page has been drawn in a
    fallback face, and the page then jumps as every line is set again."""
    css = (theme_dir / "site.css").read_text(encoding="utf-8")
    inlined: set[str] = set()

    def repl(match: re.Match) -> str:
        path = theme_dir / match.group(2)
        kind = FONT_TYPES.get(path.suffix.lower())
        if not kind or not path.is_file() or path.stat().st_size > 2_000_000:
            return match.group(0)
        inlined.add(match.group(2))
        return f'url("data:{kind};base64,{base64.b64encode(path.read_bytes()).decode("ascii")}")'

    return _FONT_URL.sub(repl, css).encode("utf-8"), inlined


def _theme_dir(m: Manifest) -> Path:
    for base in (m.config_path.parent / "themes", HERE / "themes"):
        if (base / m.theme / "site.css").is_file():
            return base / m.theme
    return HERE / "themes" / "plain"


def _load_docs(entries: list[Entry], m: Manifest, cache_dir: Path, salt: str, force: bool, require_header: bool,
               report: Report, state: dict, new_state: dict, today: date) -> dict[str, Document]:
    docs: dict[str, Document] = {}
    for e in entries:
        path = m.root / e.source
        if not path.is_file():
            continue                   # validate() has already warned
        raw = path.read_bytes()
        key = cache_key(raw, salt, require_header)
        doc = None if force else cache_get(cache_dir, e, key)
        if doc is None:
            try:
                doc = load_document(e, m, require_header=require_header)
            except UnicodeDecodeError as exc:
                report.warnings.append(f"{e.source}: not UTF-8 text ({exc.reason}); skipped")
                continue
            cache_put(cache_dir, doc, key)
        report.warnings.extend(doc.warnings)
        # The comparison is of the text under the header: adding a header row or correcting
        # its date is not an edit to the document. The text is hashed with the organisation's
        # names filled in, so when those differ from the last build's nothing is compared.
        old_hash = state["bodies"].get(e.source) if state["org"] == new_state["org"] else None
        old_date = state["dates"].get(e.source)
        new_date = date_words(doc.header.last_edited) if doc.header.last_edited else ""
        if (require_header and old_hash and old_hash != doc.body_hash and old_date and old_date == new_date
                and doc.header.last_edited != today):
            report.warnings.append(f"{e.source}: content changed but Last edited still {old_date}")
        new_state["bodies"][e.source] = doc.body_hash
        new_state["dates"][e.source] = new_date
        docs[e.id] = doc
    return docs


def _copy_if_changed(src: Path, dest: Path) -> bool:
    return write_if_changed(dest, src.read_bytes())


def _prune(out: Path, expected: set[str]) -> None:
    """Remove pages and assets no entry produces any more, so a deleted or renamed entry,
    group, register or attachment leaves nothing behind. Only the folders the build
    itself fills are touched."""
    if not out.is_dir():
        return
    candidates = [p for p in out.glob("*.html")]
    for name in MANAGED_DIRS:
        d = out / name
        if d.is_dir():
            candidates += [p for p in d.rglob("*") if p.is_file()]
    for p in candidates:
        if p.relative_to(out).as_posix() not in expected:
            p.unlink()
    for name in MANAGED_DIRS:
        d = out / name
        if d.is_dir():
            for sub in sorted((x for x in d.rglob("*") if x.is_dir()), key=lambda x: len(x.parts), reverse=True) + [d]:
                if not any(sub.iterdir()):
                    sub.rmdir()


def run_build(root: Path | None = None, all: bool = False, today: date | None = None, base_url: str = "",
              config: Path | None = None, out: Path | None = None, source_links: str | None = None,
              handover: bool = False) -> Report:
    t0 = time.perf_counter()
    today = today or date.today()
    report = Report()
    m = load_manifest(find_config(root, config))
    site = Path(out).resolve() if out else m.out_dir
    cache_dir = m.state_dir / ".build-cache"
    state_path = m.state_dir / STATE_FILE
    theme_dir = _theme_dir(m)
    report.warnings += validate(m)
    if m.theme != theme_dir.name:
        report.warnings.append(f"manifest: theme '{m.theme}' was not found; using '{theme_dir.name}'")

    folders = scan_reference(m)
    ref_entries = reference_entries(folders)
    link_targets(m, ref_entries)
    salt = hashlib.sha256((engine_salt(HERE, m.config_path) + "\n" + "\n".join(e.source for e in ref_entries)).encode()).hexdigest()
    state = load_state(state_path)
    new_state = {"bodies": {}, "dates": {}, "org": org_hash(m.organisation)}

    listed = [e for e in m.entries if e.is_markdown and not e.scan]
    docs = _load_docs(listed, m, cache_dir, salt, all, True, report, state, new_state, today)
    ref_docs = _load_docs(ref_entries, m, cache_dir, salt, all, False, report, state, new_state, today)
    render_readmes(folders, m)

    index_path = m.root / m.index_source
    readme_md = m.fill(index_path.read_text(encoding="utf-8"), m.index_source) if index_path.is_file() else ""
    rows = parse_clause_table(readme_md, m)
    if not rows:
        report.warnings.append(f"{m.index_source}: no clause table found under '## The AIMS by clause'")
    open_path = m.root / m.open_items_source
    if open_path.is_file():
        open_items = parse_open_items(open_path.read_text(encoding="utf-8"), m)
    else:
        open_items = OpenItems([], [], [], "", None, [f"{m.open_items_source}: file not found"])
    report.warnings += open_items.warnings

    catalogue = load_catalogue()
    inventory, registers = load_registers(m)
    standard = build_standard(catalogue, rows, registers, m)
    crosswalks = load_crosswalks(m, Catalogue(catalogue).place_rows)
    for reg in ([inventory] if inventory else []) + registers:
        report.warnings += reg.warnings
    report.warnings += standard.warnings
    for cw in crosswalks:
        report.warnings += cw.warnings
    attach_crosswalks(standard, [cw for cw in crosswalks if cw.rows])
    guide = build_guide(catalogue, rows)
    doc_list = list(docs.values())
    report.warnings += review_warnings(doc_list, today)

    ov = compute_overview(doc_list, open_items, today, m)
    all_docs = {**docs, **ref_docs}
    resolver = LinkResolver(m, site, source_links)
    css, inlined = theme_css(theme_dir) if (theme_dir / "site.css").is_file() else (b"", set())
    theme_files = [p for p in sorted(theme_dir.rglob("*")) if p.is_file() and p.suffix.lower() != ".md"
                   and p.name != "site.css" and p.relative_to(theme_dir).as_posix() not in inlined]
    script = (HERE / "assets" / "site.js").read_bytes()
    edit_script = (HERE / "assets" / "edit.js").read_bytes() if m.action("edit") and not handover else b""
    asset_v = hashlib.sha256(script + edit_script + css + b"".join(p.read_bytes() for p in theme_files)).hexdigest()[:8]
    ctx = R.SiteContext(m, all_docs, cited_by(list(all_docs.values())), satisfies(rows), base_url, today,
                        resolver=resolver, inventory=inventory, registers=registers, crosswalks=crosswalks,
                        guide=guide, standard=standard, theme_dir=theme_dir, templates_dir=HERE / "templates",
                        handover=handover,
                        asset_v=asset_v)

    pages: dict[str, str] = {}

    def add(page: tuple[str, str]) -> None:
        pages[page[0]] = page[1]

    add(R.render_index(ctx, ov))
    add(R.render_standard(ctx))
    if m.feature("guide") and guide.steps:
        add(R.render_guide(ctx))
    add(R.render_documents(ctx))
    # Addresses that used to be pages send the reader on to where the content now is.
    old_rows = {f"clause-{r.id}": r.anchor for r in rows if r.anchor}
    add(R.render_forward(ctx, "by-clause.html", "clauses-and-controls.html", "Clauses and controls", old_rows))
    add(R.render_open_items(ctx, open_items))
    add(R.render_inventory(ctx))
    add(R.render_registers(ctx))
    for reg in ctx.registers:
        add(R.render_register(ctx, reg))
    if ctx.crosswalks:
        add(R.render_crosswalk(ctx))
        add(R.render_frameworks(ctx))
        for cw in ctx.crosswalks:
            add(R.render_forward(ctx, f"crosswalks/{cw.id}.html", "crosswalk.html", "Crosswalk"))
    if m.feature("owners"):
        add(R.render_owners(ctx, owners(doc_list, today, m.review_due_days)))
    add(R.render_reference(ctx, folders))
    for g in m.groups:
        if g != m.reference_group:     # reference.html is that group's page
            add(R.render_group(ctx, g))
    files: list[Entry] = []
    for e in m.entries:
        if e.scan or not e.source:
            continue
        if e.id in docs:
            add(R.render_document(ctx, docs[e.id]))
        elif (m.root / e.source).exists() and not e.is_markdown:
            add(R.render_document(ctx, e))
            files.append(e)
    for e in ref_entries:
        if e.id in ref_docs:
            add(R.render_document(ctx, ref_docs[e.id]))
    if handover:
        add(R.render_handover(ctx))
    index_js = index_script(build_index(doc_list, list(ref_docs.values()), files))
    ctx.index_v = hashlib.sha256(index_js.encode("utf-8")).hexdigest()[:8]
    add(R.render_search(ctx))
    if R.show_edit(ctx):
        add(R.render_editing(ctx))
        add(R.render_edit(ctx))

    data_files = ([p for p in m.data_dir.rglob("*") if p.is_file()] if m.data_dir.is_dir() else []) + library_files()
    derived = {p: m.index_source for p in ("index.html", "clauses-and-controls.html", "guide.html")}
    derived["open-items.html"] = m.open_items_source
    for reg in ([inventory] if inventory else []) + registers:
        entry = m.by_id(reg.spec.doc) if reg.spec.doc else None
        derived[reg.href] = entry.source if entry else reg.source_label
    if R.show_maintenance(ctx):
        plan = plan_reset(m) if m.action("reset") else None
        if plan:
            report.warnings += plan.problems
        add(R.render_maintenance(ctx, plan))
    report.warnings += run_checks(m, pages, all_docs, theme_dir / "site.css", data_files, derived)
    if m.feature("health") and not handover:
        add(R.render_health(ctx, report.warnings))

    expected: set[str] = set()

    def put(rel: str, data: str | bytes) -> None:
        expected.add(rel)
        (report.rendered if write_if_changed(site / rel, data) else report.skipped).append(rel)

    for rel, html in pages.items():
        put(rel, html)
    put("assets/search-index.js", index_js)
    put("assets/site.js", script)
    if edit_script:
        put("assets/edit.js", edit_script)
    put("assets/site.css", css)
    for p in theme_files:
        put("assets/" + p.relative_to(theme_dir).as_posix(), p.read_bytes())
    for rel in sorted(resolver.used):
        put("files/" + rel, (m.root / rel).read_bytes())
    _prune(site, expected)

    if not out:                        # a build into some other folder leaves the site's own state alone
        save_state(state_path, new_state)
        prune_cache(cache_dir, set(all_docs))
    report.seconds = time.perf_counter() - t0
    return report


def run_handover(root: Path | None = None, today: date | None = None, config: Path | None = None) -> Report:
    """A self-contained copy for someone outside the folder: no link leaves the copy,
    listed attachments travel inside it, and a cover page lists every document with its
    version, status, review, owner and dates."""
    today = today or date.today()
    m = load_manifest(find_config(root, config))
    with tempfile.TemporaryDirectory(prefix="handover-") as tmp:
        stage = Path(tmp) / "site"
        report = run_build(root, today=today, config=config, out=stage, source_links="copy", handover=True)
        dest_dir = m.handover_dir
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{slug(m.site_name)}-handover-{today.isoformat()}.zip"
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(stage.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(stage).as_posix())
    report.handover = dest
    return report


def _print_report(r: Report) -> None:
    print(f"Built {len(r.rendered)} pages, {len(r.skipped)} unchanged, in {r.seconds:.2f}s")
    for w in r.warnings:
        source, _, message = w.partition(": ")
        print(f"WARN {source}: {message}" if message else f"WARN {w}")


def _print_plan(plan: ResetPlan) -> None:
    print(f"A reset of {plan.site_name} would do this (nothing has been changed):")
    for source in plan.delete.values():
        print(f"  delete    {source}")
    for source, n in plan.documents.items():
        print(f"  change    {source} ({n} example passage{'s' if n != 1 else ''} removed or replaced)")
    for file, (how, n) in plan.registers.items():
        what = "removed" if how == "rows" else "cleared apart from the columns kept"
        print(f"  register  {file} ({n} row{'s' if n != 1 else ''} {what})")
    print(f"  settings  {plan.config}" + (f" ({len(plan.organisation)} organisation values become prompts)"
                                         if plan.organisation else ""))
    print(f"In all: {', '.join(removal_lines(plan)) or 'nothing'}. Copies would go to {plan.backup_to}/.")


def _reset(config: Path, today: date | None, dry_run: bool, confirm: str | None) -> int:
    if not dry_run:
        # Every refusal that does not need the name comes first, so nobody is asked for it
        # only to be refused; then the plan and the warning, before the name is asked for.
        try:
            plan = plan_or_refuse(load_manifest(config))
        except ResetRefused as exc:
            print(f"Reset refused: {exc}")
            return 1
        _print_plan(plan)
        print()
        print(RESET_WARNING)
        print(f"A copy of every file it changes is saved first in {plan.backup_to}/, in a folder named for the date and time.")
        print()
    if dry_run:
        m = load_manifest(config)
        plan = plan_reset(m)
        if plan.empty and not plan.problems:
            print("Nothing on this site is marked as example material, so there is nothing to reset.")
        else:
            _print_plan(plan)
        for p in plan.problems:
            print(f"PROBLEM {p}")
        if not m.action("reset"):
            print("The reset is switched off in the settings file (actions: reset).")
        return 1 if plan.problems or not m.action("reset") else 0
    if confirm is None:
        if not sys.stdin.isatty():
            print("Reset refused: Give the site name with --confirm")
            return 1
        try:
            confirm = input("Type the site name to confirm: ")
        except EOFError:
            print("Reset refused: Give the site name with --confirm")
            return 1
    reports: list[Report] = []

    def build(**kw) -> Report:
        reports.append(run_build(**kw))
        return reports[-1]

    try:
        res = run_reset(config, confirm, today=today, build=build)
    except ResetRefused as exc:
        print(f"Reset refused: {exc}")
        return 1
    print(f"Reset done. A copy of what was there is in {res.backup}.")
    if reports:
        _print_report(reports[-1])
    else:
        for w in res.warnings:
            print(f"WARN {w}")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="parse every document again, ignoring the cache")
    ap.add_argument("--config", default=None, help="the manifest file to build from")
    ap.add_argument("--root", default=None, help="the folder root, when the manifest is in its usual place inside it")
    ap.add_argument("--out", default=None, help="write the site to this folder instead of the configured one")
    ap.add_argument("--base-url", default="", help="prefix for hosts that need absolute links")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD, to build as if on another day")
    ap.add_argument("--handover", action="store_true", help="also write a self-contained zip of the site")
    ap.add_argument("--reset", action="store_true", help="reset the site to empty templates, then build")
    ap.add_argument("--dry-run", action="store_true", help="with --reset: say what it would do and change nothing")
    ap.add_argument("--confirm", default=None, metavar="NAME", help="with --reset: the site's name, to confirm")
    args = ap.parse_args(argv)
    if (args.dry_run or args.confirm is not None) and not args.reset:
        print("--dry-run and --confirm go with --reset")
        return 1
    if args.reset and (args.out or args.handover or args.base_url):
        print("--reset cannot be used with --out, --handover or --base-url")
        return 1
    try:
        today = date.fromisoformat(args.today) if args.today else None
    except ValueError:
        print(f"Build failed: --today must be a date written as YYYY-MM-DD (got '{args.today}')")
        return 1
    config = find_config(Path(args.root) if args.root else None, Path(args.config) if args.config else None)
    try:
        load_manifest(config)
    except Exception as exc:  # noqa: BLE001  any fault in the manifest is reported the same way
        print(f"Build failed: the manifest at {config} could not be loaded ({exc})")
        return 1
    if args.reset:
        return _reset(config, today, args.dry_run, args.confirm)
    r = run_build(config=config, all=args.all, today=today, base_url=args.base_url, out=Path(args.out) if args.out else None)
    _print_report(r)
    if args.handover:
        h = run_handover(config=config, today=today)
        print(f"Handover copy written to {h.handover}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
