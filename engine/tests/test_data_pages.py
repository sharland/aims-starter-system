"""Registers, crosswalks, the guide, overview figures, owners and the search index."""
from datetime import date

from aimsite.clauses import parse_clause_table
from aimsite.crosswalks import load_crosswalks
from aimsite.documents import load_document
from aimsite.guide import build_guide, known_refs, load_catalogue
from aimsite.manifest import RegisterSpec, load_manifest
from aimsite.openitems import parse_open_items
from aimsite.registers import autolink, find_table, load_register, load_registers, read_data_file, status_colour, _basenames, _name_pattern
from aimsite.search import build_index
from aimsite.standard import Catalogue, attach_crosswalks, build_standard
from aimsite.stats import cited_by, compute_overview, owners, review_state, review_warnings, satisfies

from conftest import TODAY, read


def _docs(m):
    return [load_document(e, m) for e in m.entries if e.is_markdown]


def test_data_file_csv_meta_lines_and_ragged_rows(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("# title: Risks\n# version: 2\nID,Risk,Status\nR1,Wrong answer sent,Open\nR2,Data shared,Closed,extra,cells\nR3\n", encoding="utf-8")
    meta, cols, rows, problems = read_data_file(p)
    assert meta == {"title": "Risks", "version": "2"} and cols == ["ID", "Risk", "Status"]
    assert rows[1] == {"ID": "R2", "Risk": "Data shared", "Status": "Closed"} and rows[2]["Status"] == ""
    assert len(problems) == 1 and "row 3" in problems[0]            # an over-long row used to crash the import


def test_data_file_yaml_and_json(tmp_path):
    y = tmp_path / "r.yaml"
    y.write_text("title: T\nrows:\n  - {ref: '4.1', target: X}\n  - not a row\n", encoding="utf-8")
    meta, cols, rows, problems = read_data_file(y)
    assert meta == {"title": "T"} and cols == ["ref", "target"] and len(rows) == 1 and "entry 2" in problems[0]
    j = tmp_path / "r.json"
    j.write_text('[{"Name": "Chatbot", "Owner": null}]', encoding="utf-8")
    assert read_data_file(j)[2] == [{"Name": "Chatbot", "Owner": ""}]


def test_register_from_a_table_inside_a_document(manifest):
    reg = load_register(RegisterSpec(id="soa", title="SoA", kind="soa", doc="a"), manifest, "registers/soa.html")
    assert reg.columns == ["Control", "Title", "Applicable", "Implementation status"] and len(reg.rows) == 3
    assert [(r.status, r.colour) for r in reg.rows] == [("Implemented", "green"), ("Partly implemented", "amber"), ("Not applicable", "grey")]
    assert reg.rows[0].id == "a-2-2" and reg.rows[0].refs == ["A.2.2"] and reg.source_label == "Document A"
    assert [c[0] for c in reg.counts] == ["Implemented", "Partly implemented", "Not applicable"] and reg.warnings == []


def test_register_reports_a_missing_table_or_document(manifest):
    none = load_register(RegisterSpec(id="x", title="X", doc="a", match=["Nope"]), manifest, "registers/x.html")
    assert none.rows == [] and "found no table" in none.warnings[0]
    gone = load_register(RegisterSpec(id="y", title="Y", doc="zzz"), manifest, "registers/y.html")
    assert "not a listed markdown file" in gone.warnings[0]
    assert find_table("| A | B |\n|---|---|\n| 1 | 2 |\n", ["a"])[0] == ["A", "B"]


def test_register_from_a_file_with_required_cells_and_links(manifest, mini_root):
    data = mini_root / "aims-site" / "data"
    data.mkdir()
    (data / "risks.csv").write_text("ID,Risk,Owner,Status,Evidence\nR1,Wrong answer sent,Alex,Open,see a.md and TASK-9\nR2,Data shared,,Closed,\n", encoding="utf-8")
    reg = load_register(RegisterSpec(id="risks", title="Risks", kind="risks", file="risks.csv", required=["Owner", "Treatment"]), manifest, "registers/risks.html")
    assert [r.colour for r in reg.rows] == ["red", "green"] and reg.rows[1].missing == ["Owner"] and reg.missing_total == 1
    assert '<a href="@@SITE@@/docs/a.html">a.md</a>' in reg.rows[0].cells[4] and "TASK-9" not in reg.rows[0].cells[4]
    w = " | ".join(reg.warnings)
    assert "1 row with no Owner" in w and "requires a column 'Treatment'" in w
    assert load_register(RegisterSpec(id="n", title="N", file="absent.csv"), manifest, "registers/n.html").rows == []


def test_autolink_skips_existing_links_and_ambiguous_names(manifest):
    names = _basenames(manifest)
    assert "a.md" in names and "readme.md" in names
    html = autolink('see a.md, <a href="x">a.md</a>, <code>a.md</code> and data.md', names, _name_pattern(names))
    assert html.count("@@SITE@@/docs/a.html") == 1 and "data.md</a>" not in html
    assert status_colour("<b>Partly implemented</b>", {}) == "amber" and status_colour("odd", {}) == "none"
    assert status_colour("Live", {"green": ["live"]}) == "green"


def test_inventory_is_picked_up_from_the_data_folder(manifest, mini_root):
    assert load_registers(manifest) == (None, [])
    data = mini_root / "aims-site" / "data"
    data.mkdir()
    (data / "inventory.csv").write_text("Code,Tool,Owner\nAI-01,Chatbot,Alex\n", encoding="utf-8")
    inv, others = load_registers(manifest)
    assert inv.href == "inventory.html" and len(inv.rows) == 1 and others == []
    assert any("no column named like 'name'" in w for w in inv.warnings)


def test_crosswalk_files_are_discovered_with_no_configuration(manifest, mini_root):
    folder = mini_root / "aims-site" / "data" / "crosswalks"
    folder.mkdir(parents=True)
    (folder / "other-framework.csv").write_text(
        "# title: Other Framework\n# version: 2024\n# attribution: Mapping by us\nref,target,relation,note\n"
        "4.1,OF-1; OF-2 (partly),equivalent,\nA.2.2,OF-9,related,policy\n6.1.2,none,,\nZ.9,OF-3,,\n", encoding="utf-8")
    (folder / "_example.csv").write_text("ref,target\n4.1,X\n", encoding="utf-8")
    (folder / "broken.csv").write_text("clause,maps\n4.1,X\n", encoding="utf-8")
    cws = load_crosswalks(manifest, Catalogue(load_catalogue()).place_rows)
    by_id = {c.id: c for c in cws}
    assert set(by_id) == {"other-framework", "broken"}                          # the underscore sample is skipped
    cw = by_id["other-framework"]
    assert cw.title == "Other Framework" and cw.version == "2024" and cw.attribution == "Mapping by us" and cw.origin == "site"
    assert sorted(cw.cells) == ["4.1", "6.1.2", "A.2.2"] and cw.mapped == 2     # "none" is recorded but is not a mapping
    assert [r.target for r in cw.cells["4.1"]] == ["OF-1", "OF-2"] and cw.cells["6.1.2"][0].target == ""
    assert next(r for r in cw.rows if r.target == "OF-2").note == "partly"
    assert any("Z.9" in w and "does not know" in w for w in cw.warnings)
    assert cw.default and not by_id["broken"].default                           # nothing chosen: the ones with rows show
    assert any("needs columns named ref and target" in w for w in by_id["broken"].warnings) and by_id["broken"].rows == []


def test_crosswalk_read_from_a_document_table_and_attached_to_rows(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "crosswalks:\n  - id: other\n    title: Other Standard\n    doc: b\n    tables:\n      - {key: Clause, target: Other counterpart, relation: Tag}\n", encoding="utf-8")
    doc = mini_root / "company" / "records" / "b.md"
    doc.write_text(read(doc) + "\n| Clause | Requirement | Other counterpart | Tag |\n|---|---|---|---|\n| 4.1 (a) | Context | cl.4.1 (provisional), cl.4.2 | Shared |\n| 6.1.2 | Risk | none | New |\n", encoding="utf-8")
    m = load_manifest(mf)
    cat = load_catalogue()
    cw = load_crosswalks(m, Catalogue(cat).place_rows)[0]
    assert cw.source_file == "company/records/b.md" and cw.warnings == [] and cw.origin == "document"
    assert [(r.ref, r.ref_id, r.target, r.relation, r.note) for r in cw.rows] == [
        ("4.1 (a)", "4.1", "cl.4.1", "Shared", "provisional"), ("4.1 (a)", "4.1", "cl.4.2", "Shared", ""), ("6.1.2", "6.1.2", "", "New", "")]
    rows = parse_clause_table(read(mini_root / "company" / "aims" / "README.md"), m)
    std = build_standard(cat, rows, [], m)
    attach_crosswalks(std, [cw])
    assert [(x["id"], x["title"], [t.target for t in x["targets"]]) for x in std.rows["4.1"].maps] == [("other", "Other Standard", ["cl.4.1", "cl.4.2"])]
    assert [t.target for t in std.rows["6.1.2"].maps[0]["targets"]] == [""]     # recorded as having no counterpart
    assert std.rows["7.1"].maps == []


def test_crosswalk_library_site_file_and_document_take_precedence_in_that_order(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "crosswalks:\n  library: [eu-ai-act, nist-ai-rmf, iso-27001, no-such-entry]\n  default: [nist-ai-rmf, eu-ai-act, iso-27001, absent]\n"
                  "  max_columns: 2\n  sources:\n    - id: iso-27001\n      title: Our own 27001 mapping\n      doc: b\n      tables:\n        - {key: Clause, target: Other counterpart}\n", encoding="utf-8")
    doc = mini_root / "company" / "records" / "b.md"
    doc.write_text(read(doc) + "\n| Clause | Other counterpart |\n|---|---|\n| 4.1 | cl.4.1 |\n", encoding="utf-8")
    folder = mini_root / "aims-site" / "data" / "crosswalks"
    folder.mkdir(parents=True)
    (folder / "ours.csv").write_text("# id: eu-ai-act\n# title: EU AI Act, our reading\nref,target\n4.1,Article 2\n", encoding="utf-8")
    m = load_manifest(mf)
    assert m.crosswalk_library[:2] == ["eu-ai-act", "nist-ai-rmf"] and m.crosswalk_max == 2
    cws = load_crosswalks(m, Catalogue(load_catalogue()).place_rows)
    assert [(c.id, c.origin, c.default) for c in cws] == [
        ("nist-ai-rmf", "library", True), ("eu-ai-act", "site", True), ("iso-27001", "document", False)]   # default order, and no more than the maximum
    by_id = {c.id: c for c in cws}
    assert by_id["eu-ai-act"].title == "EU AI Act, our reading" and len(by_id["eu-ai-act"].rows) == 1
    assert by_id["iso-27001"].title == "Our own 27001 mapping" and sorted(by_id["iso-27001"].cells) == ["4.1"]
    w = " | ".join(cws[0].warnings)
    assert "crosswalk library has no entry 'no-such-entry'" in w and "the default crosswalk 'absent' is not one the site has" in w


def test_crosswalk_links_follow_the_patterns_in_the_file_header(manifest, mini_root):
    folder = mini_root / "aims-site" / "data" / "crosswalks"
    folder.mkdir(parents=True)
    (folder / "law.csv").write_text(
        "# title: A Law\n# kind: law\n# url: https://law.example.org/\n# link Article: https://law.example.org/text#art_{number}\n"
        "# link Annex: https://law.example.org/text#anx_{word}\nref,target,relation,note,url\n"
        "5.3,Article 26(2); Article 9 (providers only),partial,,\nA.4.2,Annex IV; Recital 12,related,,\n"
        "7.5,Article 11,,,https://law.example.org/special\n6.1,Article 9,,,\n", encoding="utf-8")
    cw = load_crosswalks(manifest, Catalogue(load_catalogue()).place_rows)[0]
    assert cw.kind == "law" and cw.warnings == []
    got = {(r.ref_id, r.target): (r.url, r.note) for r in cw.rows}
    assert got[("5.3", "Article 26(2)")] == ("https://law.example.org/text#art_26", "")          # brackets with no space are part of the reference
    assert got[("5.3", "Article 9")] == ("https://law.example.org/text#art_9", "providers only")   # after a space they are a note
    assert got[("A.4.2", "Annex IV")][0] == "https://law.example.org/text#anx_IV"
    assert got[("A.4.2", "Recital 12")][0] == "https://law.example.org/"                           # no pattern: the framework's home
    assert got[("7.5", "Article 11")][0] == "https://law.example.org/special"                      # a row's own link wins
    assert sorted(k for k in cw.cells if k.startswith("6.1")) == ["6.1.1", "6.1.2", "6.1.3", "6.1.4"]   # a heading clause shows on each of its parts


def test_library_crosswalks_load_cleanly_against_the_catalogue(manifest):
    from aimsite.crosswalks import KINDS, _from_file, _place_rows, library_files
    cat = Catalogue(load_catalogue())
    files = library_files()
    assert {p.stem for p in files} >= {"eu-ai-act", "nist-ai-rmf", "iso-27001", "en-18286"}
    for p in files:
        cw = _from_file(p, manifest, None, "library")
        _place_rows(cw, cat.place_rows)
        assert cw.warnings == [], p.name
        assert cw.title and cw.version and cw.attribution and cw.kind in KINDS and cw.url.startswith("https://"), p.name
        assert cw.mapped >= 20 and all(r.url.startswith("https://") for r in cw.rows if r.target), p.name
        assert "official" in cw.attribution.lower() or "regulator" in cw.attribution.lower(), p.name     # each says it is not an official mapping
        if cw.access == "paid":                                                 # a text that is sold says where to get it
            assert cw.obtain and all(u.startswith("https://") and label for label, u in cw.obtain), p.name
    by_stem = {p.stem: _from_file(p, manifest, None, "library") for p in files}
    assert [f[0] for f in by_stem["en-18286"].flags] == ["Paid standard", "Outline only"]
    assert [f[0] for f in by_stem["iso-27001"].flags] == ["Paid standard"] and by_stem["eu-ai-act"].flags == []


def test_a_paid_or_outline_crosswalk_is_flagged_and_says_where_to_get_the_text(mini_root):
    folder = mini_root / "aims-site" / "data" / "crosswalks"
    folder.mkdir(parents=True)
    (folder / "sold.csv").write_text(
        "# title: A Sold Standard\n# access: Paid\n# depth: outline\n"
        "# obtain: The publisher https://standards.example.org/buy?id=7; A national body https://www.example.org/members\n"
        "ref,target\n4.1,Clause 4\n", encoding="utf-8")
    (folder / "odd.csv").write_text("# title: Odd\n# access: secret\n# depth: deep\nref,target\n4.1,X\n", encoding="utf-8")
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "crosswalks:\n  sources:\n    - id: ours\n      title: Our own reading\n      access: paid\n      obtain:\n"
                  "        - [The shop, \"https://shop.example.org/\"]\n      doc: b\n      tables:\n        - {key: Clause, target: Other counterpart}\n", encoding="utf-8")
    doc = mini_root / "company" / "records" / "b.md"
    doc.write_text(read(doc) + "\n| Clause | Other counterpart |\n|---|---|\n| 4.1 | cl.4.1 |\n", encoding="utf-8")
    m = load_manifest(mf)
    cat = load_catalogue()
    by_id = {c.id: c for c in load_crosswalks(m, Catalogue(cat).place_rows)}
    sold = by_id["sold"]
    assert (sold.access, sold.depth, sold.outline) == ("paid", "outline", True) and sold.warnings == []
    assert sold.obtain == [("The publisher", "https://standards.example.org/buy?id=7"), ("A national body", "https://www.example.org/members")]
    assert [f[0] for f in sold.flags] == ["Paid standard", "Outline only"] and "licensed copy" in sold.flags[1][1]
    odd = by_id["odd"]
    assert (odd.access, odd.depth, odd.flags) == ("", "", [])
    assert any("access 'secret' is not one of open, paid" in w for w in odd.warnings) and any("depth 'deep'" in w for w in odd.warnings)
    ours = by_id["ours"]                                                        # the same settings on a pointer in the manifest
    assert [f[0] for f in ours.flags] == ["Paid standard"] and ours.obtain == [("The shop", "https://shop.example.org/")]
    std = build_standard(cat, [], [], m)
    attach_crosswalks(std, list(by_id.values()))
    assert {x["id"]: x["outline"] for x in std.rows["4.1"].maps} == {"sold": True, "odd": False, "ours": False}


def test_standard_page_joins_every_source_onto_the_catalogue(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "registers:\n  - {id: soa, title: Statement of Applicability, kind: soa, doc: a}\n"
                  "standard:\n  sources:\n    - doc: b\n      title: Gap analysis\n      tables:\n        - {key: Clause}\n        - {key: Nowhere}\n"
                  "      status_column: Rating\n      columns: [Rating, Action]\n", encoding="utf-8")
    index = mini_root / "company" / "aims" / "README.md"
    index.write_text(read(index).replace("| 6.1.2, 8.2 | AI risk assessment | Not yet performed | Open |",
                                         "| 6.1.2, 8.2 | AI risk assessment | Not yet performed | Open |\n"
                                         "| 7.3, 7.5.2 | Awareness | Briefing | Partly |\n| 7.3 | Awareness again | Induction | In use |\n"
                                         "| A.4 | Resources | The inventory | Draft |\n| 6.1 | Planning | The plan | In use |\n"
                                         "| Crosswalk | Mapping | A table | In use |\n| 12.4 | Unknown | Nothing | Open |"), encoding="utf-8")
    doc = mini_root / "company" / "records" / "b.md"
    doc.write_text(read(doc) + "\n| Clause | Evidence | Rating | Action |\n|---|---|---|---|\n| 4.1 (a) | Kept | Met | None |\n"
                   "| 10.1 | None yet | Not met | Write the process (TASK-3) |\n", encoding="utf-8")
    m = load_manifest(mf)
    from aimsite.documents import link_targets
    link_targets(m)
    rows = parse_clause_table(read(index), m)
    _, regs = load_registers(m)
    std = build_standard(load_catalogue(), rows, regs, m)
    assert len(std.rows) == 65 and len(std.clause_groups) == 7 and len(std.control_groups) == 9
    assert "6.1" not in std.rows and "A.4" not in std.rows                      # a heading clause and an area are not rows

    r = std.rows
    assert (r["4.1"].status, r["4.1"].colour, r["4.1"].status_from) == ("In use", "green", "")
    assert [d.source for d in r["4.1"].details] == ["Index", "Gap analysis"] and r["4.1"].details[1].ref_text == "4.1 (a)"
    assert [f[0] for f in r["4.1"].details[1].fields] == ["Rating", "Action"]   # only the columns the manifest asks for
    assert "docs/a.html" in r["4.1"].satisfied_html
    assert (r["6.1.2"].status, r["6.1.2"].colour, r["6.1.2"].status_from) == ("Open", "red", "index, row 6.1.2, 8.2")
    assert (r["7.3"].status, r["7.3"].status_from) == ("Partly", "index, row 7.3, 7.5.2")          # the least complete of two rows
    assert r["7.5"].status == "Partly" and r["7.5"].details[0].ref_text == "7.3, 7.5.2"           # 7.5.2 belongs to 7.5
    assert (r["10.1"].status, r["10.1"].colour, r["10.1"].status_from) == ("Not met", "red", "Gap analysis, row 10.1")   # not in the index
    assert "TASK-3" not in r["10.1"].details[0].fields[1][1]
    assert r["9.2"].status == "Not in the index yet" and r["9.2"].details == []
    assert r["6.1.1"].status == "In use" and r["6.1.1"].details[0].inherited    # the row for 6.1 shows on each of its parts
    assert r["6.1.2"].status == "Open"                                          # a row's own entry is used before an inherited one

    assert (r["A.2.2"].status, r["A.2.2"].colour, r["A.2.2"].status_from) == ("Implemented", "green", "")
    assert r["A.6.2.4"].colour == "grey" and r["A.5.2"].details[0].href.endswith("registers/soa.html#a-5-2")
    assert (r["A.4.3"].status, r["A.4.3"].status_from) == ("Draft", "index, row A.4") and r["A.4.3"].details[0].inherited
    area = next(g for g in std.control_groups if g.id == "A.4")
    assert [d.ref_text for d in area.details] == ["A.4"] and area.counts == [("Draft", "amber", 5)]
    assert ("Not applicable", "grey", 1) in std.totals("control")

    assert [d.ref_text for d in std.unplaced] == ["Crosswalk", "12.4"]
    w = " | ".join(std.warnings)
    assert "names references the clause catalogue does not know (12.4)" in w and "no table whose first column is 'nowhere'" in w
    assert [(cr.clause, cr.anchor) for cr in rows][:3] == [("4.1", "ref-4-1"), ("6.1.2, 8.2", "ref-6-1-2"), ("7.3, 7.5.2", "ref-7-3")]
    assert next(cr.anchor for cr in rows if cr.clause == "A.4") == "group-a-4" and next(cr.anchor for cr in rows if cr.clause == "6.1") == "ref-6-1-1"


def test_guide_catalogue_is_consistent_and_follows_the_index(manifest, mini_root):
    cat = load_catalogue()
    refs = known_refs(cat)
    ids = [s["id"] for s in cat["steps"]]
    assert len(ids) == len(set(ids)) >= 12 and len([r for r in refs if r.startswith("A.") and r.count(".") >= 2]) == 38
    for s in cat["steps"]:
        assert all(n in ids for n in s.get("needs") or []), s["id"]
        assert all(any(r == k or k.startswith(r + ".") for k in refs) for r in s["refs"]), s["id"]
    rows = parse_clause_table(read(mini_root / "company" / "aims" / "README.md"), manifest)
    g = build_guide(cat, rows)
    by_id = {s.id: s for s in g.steps}
    assert by_id["scope"].state == "done" and by_id["risk"].state == "open" and by_id["policy"].state == "missing"
    assert g.done == 1 and g.next_steps[0].id == "inventory" and by_id["soa"].waiting_on[0].id == "risk"
    assert g.labels["6.1.2"]


def test_overview_due_list_reviews_and_owners(manifest, mini_root):
    a = mini_root / "company" / "aims" / "a.md"
    a.write_text(read(a).replace("| **Version** | 1.2 |", "| **Version** | 1.2 |\n| **Next review** | 1 October 2026 |"), encoding="utf-8")
    b = mini_root / "company" / "records" / "b.md"
    b.write_text(read(b).replace("| **Last edited** | 1 September 2026 |", "| **Last edited** | 1 September 2026 |\n| **Next review** | 30 October 2026 |"), encoding="utf-8")
    docs = _docs(manifest)
    o = parse_open_items(read(mini_root / "company" / "records" / "aims-open-items.md"), manifest)
    ov = compute_overview(docs, o, TODAY, manifest)
    assert (ov.documents, ov.independently_reviewed, ov.open_items, ov.waiting) == (3, 1, 2, 1)
    assert ov.waiting_label == "waiting for Sam Reviewer" and [c.doc.entry.id for c in ov.changed] == ["a", "aims-index"]
    assert [(d.due, d.note, d.overdue) for d in ov.due] == [
        (date(2026, 10, 1), "review overdue", True), (date(2026, 10, 20), "waiting for Sam Reviewer", False),
        (date(2026, 10, 30), "review due", False), (date(2026, 11, 30), "", False)]
    assert (ov.reviews_overdue, ov.reviews_soon, ov.reviews_dated) == (1, 1, 2)
    by_id = {d.entry.id: d for d in docs}
    assert review_state(by_id["a"], TODAY, 30) == "overdue" and review_state(by_id["aims-index"], TODAY, 30) == ""
    assert review_warnings(docs, TODAY) == ["company/aims/a.md: review was due on 1 October 2026"]
    groups = owners(docs, TODAY)
    assert [(g.name, len(g.docs), g.overdue) for g in groups] == [("Alex Owner", 2, 1), ("Sam Reviewer", 1, 0)]


def test_cited_by_satisfies_and_search_index(manifest, mini_root):
    docs = _docs(manifest)
    assert cited_by(docs)["b"] == ["a"]
    rows = parse_clause_table(read(mini_root / "company" / "aims" / "README.md"), manifest)
    assert [r.clause for r in satisfies(rows)["a"]] == ["4.1"]
    from aimsite.manifest import Entry
    deck = Entry(id="deck", title="Board deck", group="Records and evidence", source="company/records/board.pptx")
    index = build_index(docs, [], [deck])
    rec = next(r for r in index["docs"] if r["id"] == "deck")
    assert rec["title"] == "Board deck" and rec["alt"] == "board.pptx" and rec["href"] == "docs/deck.html" and rec["kind"] == "aims"
