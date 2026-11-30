"""The build end to end, on the miniature corpus."""
import re
import shutil
import zipfile
from datetime import date
from pathlib import Path

from build import main, run_build, run_handover

from conftest import TODAY, read

PAGES = ["index.html", "clauses-and-controls.html", "guide.html", "documents.html", "by-clause.html", "open-items.html", "inventory.html", "registers.html",
         "owners.html", "reference.html", "search.html", "health.html", "docs/a.html", "docs/b.html", "docs/aims-index.html",
         "groups/management-system.html", "groups/records-and-evidence.html",
         "assets/site.css", "assets/site.js", "assets/search-index.js"]


def _all_text(site: Path) -> str:
    return "\n".join(read(p) for p in site.rglob("*") if p.suffix in (".html", ".js"))


def test_full_build_renders_everything_cleanly(built):
    root, site, r = built
    for p in PAGES:
        assert (site / p).exists(), p
    assert r.warnings == [] and "docs/a.html" in r.rendered and r.skipped == []
    assert "The last build found nothing to fix" in read(site / "health.html")


def test_nothing_machine_specific_or_unresolved_is_written(built):
    root, site, _ = built
    text = _all_text(site)
    assert "file://" not in text and "@@" not in text and str(root) not in text and root.name not in text
    doc = read(site / "docs" / "a.html")
    assert 'href="../../../company/aims/a.md"' in doc                      # the source, relative to the page
    assert 'href="../docs/b.html"' in doc and 'href="../../../company/records/aims-open-items.md"' in doc
    assert 'href="docs/a.html"' in read(site / "clauses-and-controls.html")   # what satisfies a clause, on a root page


def test_a_row_names_what_covers_it_and_its_panel_says_it_is_a_summary(built):
    _, site, _ = built
    std = read(site / "clauses-and-controls.html")
    assert "The link at the end of a row is the document that covers it" in std and "Select a row" not in std
    row = std.split('id="ref-4-1"', 1)[1].split("</details>", 1)[0]
    summary, panel = row.split("</summary>", 1)
    assert '<span class="std-sat-label">Covered by</span>' in summary and 'href="docs/a.html"' in summary
    # The document comes first, then the line that says the rest is a summary, then the sources.
    assert panel.index("Read the document") < panel.index("is a summary") < panel.index(">index</a> says")
    assert "What the <a " in panel
    assert 'href="docs/a.html"' in panel.split("is a summary")[0]
    assert "It is not the document itself." in panel and "About this clause, in plain words" in panel
    assert "What it is for" not in std and ">Index</a>" not in std
    # A row whose index entry is words, not a document, is not said to be covered.
    words = std.split('id="ref-6-1-2"', 1)[1].split("</details>", 1)[0]
    assert "Covered by" not in words and "Read the document" not in words and "Not yet performed" in words.split("</summary>")[0]
    assert "The index links to no document for 6.1.2. It says: Not yet performed<br>" in words
    # A row nothing covers says so, and does not offer a document to read.
    bare = next(r for r in std.split('<details class="std-row"')[1:] if "Not in the index yet" in r).split("</details>", 1)[0]
    assert "No document named" in bare.split("</summary>")[0] and "Covered by" not in bare.split("</summary>")[0]
    assert "Read the document" not in bare and "No document is named for" in bare


def test_page_content_comes_from_the_sources(built):
    _, site, _ = built
    index = read(site / "index.html")
    assert "Waiting for Sam Reviewer" in index and "30 November 2026" in index and "What to do next" in index
    assert '<a href="clauses-and-controls.html#group-4">4 Context</a>' in index and '<span class="chip chip-green">In use</span> 1' in index
    std = read(site / "clauses-and-controls.html")
    assert '<details class="std-row" id="ref-4-1">' in std and "In use. Reviewed yearly" in std
    assert std.count('class="std-row"') == 65 and "Not in the index yet" in std and 'id="not-placed"' not in std
    assert 'guide.html#step-scope' in std and "crosswalk.html" not in std     # no crosswalk data, so no link to one
    nav = index.split("<nav", 1)[1].split("</nav>", 1)[0]
    assert nav.index("Overview") < nav.index("Clauses and controls") < nav.index("Documents") and "Crosswalk" not in nav
    items = read(site / "open-items.html")
    assert "Waiting for Sam&#39;s sign-off" in items and "TASK-" not in items and "Other notes are kept" in items
    docs = read(site / "documents.html")
    assert ">Version</button></th>" in docs and "1.2" in docs and ">Next review</button>" not in docs
    assert "Alex Owner" in read(site / "owners.html") and "Sam Reviewer" in read(site / "owners.html")
    assert "No list of AI systems is present yet" in read(site / "inventory.html")
    assert "A crosswalk to another framework is one file in" in read(site / "registers.html")
    assert 'lang="en-GB"' in index and "Built 16 October 2026" in index
    assert "Built 16 October 2026" not in read(site / "docs" / "a.html")  # a date there would rewrite every page daily


def test_second_build_writes_nothing_and_an_edit_rewrites_only_what_shows_it(mini_root):
    run_build(mini_root, all=True, today=TODAY)
    again = run_build(mini_root, today=TODAY)
    assert again.rendered == [] and "docs/a.html" in again.skipped and again.warnings == []
    b = mini_root / "company" / "records" / "b.md"
    b.write_text(read(b).replace("was checked", "was checked again"), encoding="utf-8")
    r = run_build(mini_root, today=TODAY)
    assert "docs/b.html" in r.rendered and "docs/a.html" in r.skipped and "assets/search-index.js" in r.rendered
    assert any("b.md" in w and "Last edited still 1 September 2026" in w for w in r.warnings)
    assert "was checked again" in read(mini_root / "aims-site" / "site" / "docs" / "b.html")
    assert "content changed but Last edited" in read(mini_root / "aims-site" / "site" / "health.html")


def test_a_header_only_change_is_not_an_edit(mini_root):
    run_build(mini_root, all=True, today=TODAY)
    b = mini_root / "company" / "records" / "b.md"
    b.write_text(read(b).replace("| **Last edited** | 1 September 2026 |", "| **Last edited** | 1 September 2026 |" + chr(10) + "| **Next review** | 1 June 2027 |"), encoding="utf-8")
    r = run_build(mini_root, today=TODAY)
    assert "docs/b.html" in r.rendered and r.warnings == []
    assert "1 June 2027" in read(mini_root / "aims-site" / "site" / "docs" / "b.html")


def test_a_deleted_page_is_written_again(mini_root):
    run_build(mini_root, all=True, today=TODAY)
    (mini_root / "aims-site" / "site" / "docs" / "b.html").unlink()
    assert "docs/b.html" in run_build(mini_root, today=TODAY).rendered


def test_a_manifest_change_reparses_and_prunes_what_no_longer_exists(mini_root):
    run_build(mini_root, all=True, today=TODAY)
    site = mini_root / "aims-site" / "site"
    (site / "notes.txt").write_text("someone's own file", encoding="utf-8")
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf).replace("  - id: b\n", "  - id: b2\n").replace("Records and evidence", "Evidence"), encoding="utf-8")
    run_build(mini_root, today=TODAY)
    assert (site / "docs" / "b2.html").exists() and not (site / "docs" / "b.html").exists()
    assert (site / "groups" / "evidence.html").exists() and not (site / "groups" / "records-and-evidence.html").exists()
    assert 'href="../docs/b2.html"' in read(site / "docs" / "a.html")      # the cached parse was not reused
    assert (site / "notes.txt").exists()                                    # only the build's own folders are pruned


def test_missing_and_unlisted_files_warn_and_the_build_completes(mini_root):
    (mini_root / "company" / "records" / "b.md").unlink()
    (mini_root / "company" / "records" / "stray.md").write_text("# Stray\n", encoding="utf-8")
    r = run_build(mini_root, all=True, today=TODAY)
    w = " | ".join(r.warnings)
    assert "source missing for 'b'" in w and "stray.md is not listed" in w
    health = read(mini_root / "aims-site" / "site" / "health.html")
    assert "stray.md is not listed" in health and "2 things to look at" in health


def test_attachments_reference_folders_and_a_file_that_is_not_utf8(mini_root):
    ref = mini_root / "company" / "reference" / "law"
    ref.mkdir(parents=True)
    (ref / "README.md").write_text("About this folder. See [the index](../../aims/README.md).\n", encoding="utf-8")
    (ref / "01-part-one.md").write_text("# Part one\n\nThe text.\n", encoding="utf-8")
    (ref / "02-broken.md").write_bytes(b"# Broken\n\n\xff\xfe not text\n")
    (mini_root / "company" / "records" / "plan.pptx").write_bytes(b"deck")
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "  - {id: plan, title: Planning deck, group: Records and evidence, source: company/records/plan.pptx}\n"
                  "  - {id: law, title: The Law, group: Reference texts, source: company/reference/law, scan: true, attribution: Official text}\n"
                  "  - {id: std, title: The Standard, group: Reference texts, source: '', lives: wiki}\n", encoding="utf-8")
    r = run_build(mini_root, all=True, today=TODAY)
    site = mini_root / "aims-site" / "site"
    assert any("02-broken.md: not UTF-8 text" in w for w in r.warnings)    # this used to stop the build
    assert (site / "docs" / "law-01-part-one.html").exists() and not (site / "docs" / "law-02-broken.html").exists()
    page = read(site / "reference.html")
    assert "Official text" in page and 'href="docs/law-01-part-one.html"' in page and 'href="docs/aims-index.html"' in page
    assert "Licensed copy; not reproduced here. Held on the wiki." in page
    assert "Official text" in read(site / "docs" / "law-01-part-one.html") and "<dt>Status</dt>" not in read(site / "docs" / "law-01-part-one.html")
    deck = read(site / "docs" / "plan.html")
    assert 'href="../../../company/records/plan.pptx"' in deck and "opens in its own application" in deck
    assert '"title":"Planning deck"' in read(site / "assets" / "search-index.js")     # files are searchable by title


def test_registers_and_crosswalks_appear_when_their_data_does(mini_root):
    data = mini_root / "aims-site" / "data"
    (data / "crosswalks").mkdir(parents=True)
    (data / "inventory.csv").write_text("Code,Name,Owner,Impact assessment\nAI-01,Chatbot for support,Alex,\n", encoding="utf-8")
    (data / "crosswalks" / "other.csv").write_text("# title: Other Framework\nref,target\n4.1,OF-1\nA.2.2,OF-9\n", encoding="utf-8")
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "registers:\n  - {id: soa, title: Statement of Applicability, kind: soa, doc: a}\n"
                  "  - {id: systems, title: AI systems, kind: systems, file: inventory.csv, required: [Impact assessment]}\n", encoding="utf-8")
    r = run_build(mini_root, all=True, today=TODAY)
    site = mini_root / "aims-site" / "site"
    assert r.warnings == ["aims-site/data/inventory.csv: register 'systems' has 1 row with no Impact assessment"]
    soa = read(site / "registers" / "soa.html")
    assert '<span class="chip chip-amber">Partly implemented</span>' in soa and "Maps to" not in soa
    inv = read(site / "inventory.html")
    assert "Chatbot for support" in inv and '<span class="chip chip-red">Missing</span>' in inv
    cw = read(site / "crosswalk.html")
    assert '<th data-cw="other">Other Framework</th>' in cw and 'id="cw-pick-other" value="other" data-cw-pick checked' in cw
    assert '<tr id="cw-a-2-2">' in cw and '<a href="clauses-and-controls.html#ref-a-2-2">A.2.2</a>' in cw and "OF-9" in cw
    assert 'data-store-key="aims-crosswalks-example-aims"' in cw and 'data-max="3"' in cw
    assert '<details class="cw-pick">' in cw and "<fieldset" not in cw and "1 of 1</span>" in cw      # the picker is one folded line
    fw = read(site / "frameworks.html")                                      # choosing in full, and the explaining, are on their own page
    assert 'id="cw-pick-other" value="other" data-cw-pick checked' in fw and 'id="fw-other"' in fw
    assert 'data-store-key="aims-crosswalks-example-aims"' in fw and 'id="frameworks-table" data-sortable' in fw
    assert "About these mappings" in fw and "About these mappings" not in cw
    assert '<li class="side-sub"><a href="frameworks.html" aria-current="page">Frameworks</a></li>' in fw
    assert 'href="frameworks.html"' in cw
    old = read(site / "crosswalks" / "other.html")                          # the address the page used to have sends the reader on
    assert 'window.location.replace("../crosswalk.html"' in old and "OF-9" not in old
    std = read(site / "clauses-and-controls.html")
    assert '<a href="crosswalk.html#cw-a-2-2">Other Framework</a>: OF-9' in std and "<h4>Maps to other frameworks</h4>" in std
    assert '<a href="registers/soa.html#a-5-2">Statement of Applicability</a>' in std and '<span class="chip chip-grey">Not applicable</span> 1' in std
    index = read(site / "index.html")
    assert 'href="crosswalk.html"' in index and "Statement of Applicability" in index
    shutil.rmtree(data)                                                       # take the data away: the pages go too
    mf.write_text(read(mf).split("registers:")[0], encoding="utf-8")
    run_build(mini_root, today=TODAY)
    assert not (site / "registers" / "soa.html").exists() and not (site / "crosswalks").exists() and not (site / "crosswalk.html").exists()
    assert not (site / "frameworks.html").exists()
    assert "crosswalk.html" not in read(site / "index.html") and "frameworks.html" not in read(site / "index.html")


def test_old_addresses_forward_to_the_new_pages(built):
    _, site, _ = built
    old = read(site / "by-clause.html")
    assert 'window.location.replace("clauses-and-controls.html"' in old and '"clause-6-1-2-8-2": "ref-6-1-2"' in old
    assert 'content="0; url=clauses-and-controls.html"' in old and "This page has moved" in old
    assert 'href="../clauses-and-controls.html#ref-4-1"' in read(site / "docs" / "a.html")      # a document's "Satisfies" list


def test_library_crosswalks_are_switched_on_in_the_manifest(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "crosswalks:\n  library: [eu-ai-act, nist-ai-rmf, iso-27001, en-18286]\n  default: [nist-ai-rmf]\n  max_columns: 2\n", encoding="utf-8")
    r = run_build(mini_root, all=True, today=TODAY)
    assert r.warnings == []
    cw = read(mini_root / "aims-site" / "site" / "crosswalk.html")
    assert 'id="cw-pick-nist-ai-rmf" value="nist-ai-rmf" data-cw-pick checked' in cw and 'id="cw-pick-eu-ai-act" value="eu-ai-act" data-cw-pick>' in cw
    assert cw.index('data-cw="nist-ai-rmf">') < cw.index('data-cw="eu-ai-act">') and 'data-max="2"' in cw
    assert 'href="https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202401689#art_9"' in cw
    fw = read(mini_root / "aims-site" / "site" / "frameworks.html")
    assert "the library that ships with the site" in fw and "file://" not in cw and "file://" not in fw
    assert 'id="cw-pick-nist-ai-rmf" value="nist-ai-rmf" data-cw-pick checked' in fw and 'data-max="2"' in fw
    assert '<span data-sort="' in fw and "framework</td>" in fw and "United States</td>" in fw
    head =cw.split('<th data-cw="en-18286">', 1)[1].split("</th>", 1)[0]     # a sold standard mapped in outline is flagged in its column head
    assert ">Paid standard</span>" in head and ">Outline only</span>" in head and 'class="cw-flag"' not in cw.split('<th data-cw="eu-ai-act">', 1)[1].split("</th>", 1)[0]
    assert 'Get the text from: <a href="https://standards.cencenelec.eu/ords/f?p=CEN:5" rel="noopener">A national member of CEN' in fw
    assert "(outline only)" in read(mini_root / "aims-site" / "site" / "clauses-and-controls.html")


def test_crosswalk_columns_can_be_unlimited(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "crosswalks:\n  library: [eu-ai-act, nist-ai-rmf, iso-27001, en-18286]\n  default: [nist-ai-rmf, eu-ai-act, iso-27001, en-18286]\n  max_columns: 0\n", encoding="utf-8")
    r = run_build(mini_root, all=True, today=TODAY)
    assert r.warnings == []
    cw = read(mini_root / "aims-site" / "site" / "crosswalk.html")
    assert 'data-max="0"' in cw and "Up to 0" not in cw and "Choose which others to set beside it." in cw and ".slice(0, 0)" not in cw
    for fw in ("nist-ai-rmf", "eu-ai-act", "iso-27001", "en-18286"):        # every default is ticked, not just the first three
        assert f'id="cw-pick-{fw}" value="{fw}" data-cw-pick checked' in cw
    page = read(mini_root / "aims-site" / "site" / "frameworks.html")        # the frameworks page follows the same setting
    assert 'data-max="0"' in page and "up to 0" not in page and ".slice(0, 0)" not in page and page.count("data-cw-pick checked") == 4


def test_review_dates_show_and_warn(mini_root):
    a = mini_root / "company" / "aims" / "a.md"
    a.write_text(read(a).replace("| **Version** | 1.2 |", "| **Version** | 1.2 |\n| **Next review** | 1 October 2026 |"), encoding="utf-8")
    r = run_build(mini_root, all=True, today=TODAY)
    site = mini_root / "aims-site" / "site"
    assert "company/aims/a.md: review was due on 1 October 2026" in r.warnings
    assert '<span class="chip chip-red">Review overdue</span>' in read(site / "docs" / "a.html")
    assert "Reviews overdue" in read(site / "index.html") and ">Next review</button></th>" in read(site / "documents.html")
    assert "1 overdue for review" in read(site / "owners.html")


def test_theme_fonts_are_written_into_the_stylesheet(mini_root, tmp_path):
    # A font fetched as its own file arrives after first paint and makes every page jump.
    from build import theme_css
    theme = tmp_path / "t"
    (theme / "fonts").mkdir(parents=True)
    (theme / "fonts" / "Face.ttf").write_bytes(b"not really a font")
    (theme / "site.css").write_text('@font-face { font-family: "Face"; src: url("fonts/Face.ttf") format("truetype"); } :root { --paper: #fff; }', encoding="utf-8")
    css, inlined = theme_css(theme)
    assert inlined == {"fonts/Face.ttf"} and b'url("data:font/ttf;base64,bm90IHJlYWxseSBhIGZvbnQ=")' in css and b"fonts/Face.ttf" not in css
    run_build(mini_root, all=True, today=TODAY)
    index = read(mini_root / "aims-site" / "site" / "index.html")
    assert '<span class="when-light">Dark theme</span><span class="when-dark">Light theme</span>' in index


def test_features_can_be_switched_off(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "features: {guide: false, owners: false, health: false}\n", encoding="utf-8")
    run_build(mini_root, all=True, today=TODAY)
    site = mini_root / "aims-site" / "site"
    index = read(site / "index.html")
    assert not (site / "guide.html").exists() and not (site / "owners.html").exists() and not (site / "health.html").exists()
    assert "Where to start" not in index and "owners.html" not in index and "health.html" not in index


def test_handover_copy_is_self_contained(mini_root):
    (mini_root / "company" / "records" / "plan.pptx").write_bytes(b"deck")
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "  - {id: plan, title: Planning deck, group: Records and evidence, source: company/records/plan.pptx}\n", encoding="utf-8")
    run_build(mini_root, all=True, today=TODAY)
    r = run_handover(mini_root, today=TODAY)
    assert r.handover.name == "example-aims-handover-2026-10-16.zip" and r.handover.parent.name == "handover"
    with zipfile.ZipFile(r.handover) as z:
        names = set(z.namelist())
        text = "\n".join(z.read(n).decode("utf-8") for n in names if n.endswith(".html"))
        assert z.read("files/company/records/plan.pptx") == b"deck"
    assert {"index.html", "handover.html", "docs/a.html", "assets/site.css"} <= names and "health.html" not in names
    assert "company/aims/a.md" not in text and "../../" not in text and "@@" not in text and "file://" not in text
    assert "Document register" in text and 'href="../files/company/records/plan.pptx"' in text
    live = read(mini_root / "aims-site" / "site" / "docs" / "a.html")        # the working site is left as it was
    assert "../../../company/aims/a.md" in live and not (mini_root / "aims-site" / "site" / "handover.html").exists()


def test_a_config_at_the_folder_root_builds_the_same_engine(tmp_path):
    fixture = Path(__file__).resolve().parent / "fixtures" / "mini"
    shutil.copytree(fixture / "company", tmp_path / "content")
    cfg = read(fixture / "aims-site" / "manifest.yaml").replace("company/", "content/")
    (tmp_path / "site-config.yaml").write_text(cfg + "paths: {root: ., content: content, data: data, out: site, state: .build}\n", encoding="utf-8")
    r = run_build(tmp_path, all=True, today=TODAY)
    assert r.warnings == [] and (tmp_path / "site" / "docs" / "a.html").exists() and (tmp_path / ".build" / ".build-state.json").exists()
    assert 'href="../../content/aims/a.md"' in read(tmp_path / "site" / "docs" / "a.html")
    assert not (tmp_path / "aims-site").exists()


def test_command_line(capsys, mini_root):
    assert main(["--root", str(mini_root), "--all", "--today", "2026-10-16"]) == 0
    assert capsys.readouterr().out.startswith("Built ")
    assert main(["--root", str(mini_root), "--today", "16/10/2026"]) == 1
    assert "--today must be a date" in capsys.readouterr().out
    (mini_root / "aims-site" / "manifest.yaml").write_text("entries: [not an entry]\n", encoding="utf-8")
    assert main(["--root", str(mini_root)]) == 1
    assert "could not be loaded" in capsys.readouterr().out
    assert main(["--config", str(mini_root / "nowhere.yaml")]) == 1


def test_command_line_handover_and_out(capsys, mini_root, tmp_path):
    out = tmp_path / "elsewhere"
    assert main(["--root", str(mini_root), "--out", str(out), "--today", "2026-10-16", "--handover"]) == 0
    printed = capsys.readouterr().out
    assert "Handover copy written to" in printed and (out / "index.html").exists()
    assert not (mini_root / "aims-site" / ".build-state.json").exists()      # building elsewhere leaves the site's state alone


def test_a_half_written_cache_or_state_file_is_read_as_absent(tmp_path):
    from aimsite.manifest import Entry
    from aimsite.state import cache_get, load_state

    entry = Entry("x", "X", "G", "a.md")
    (tmp_path / "x.json").write_text("", encoding="utf-8")
    assert cache_get(tmp_path, entry, "k") is None
    (tmp_path / "x.json").write_text('{"key": "k", "title": "X", "header": {"status": "Appr', encoding="utf-8")
    assert cache_get(tmp_path, entry, "k") is None
    empty = {"bodies": {}, "dates": {}, "org": None}
    state = tmp_path / "state.json"
    state.write_text("", encoding="utf-8")
    assert load_state(state) == empty
    state.write_text('{"bodies": {"x": "ab', encoding="utf-8")
    assert load_state(state) == empty


def set_last_edited(text, words):
    return re.sub(r"(\| \*\*Last edited\*\* \| )[^|]*( \|)", lambda m: m.group(1) + words + m.group(2), text, count=1)


def test_no_last_edited_warning_when_the_date_is_the_day_of_the_build(mini_root):
    run_build(mini_root, all=True, today=TODAY)
    stale = lambda report: [w for w in report.warnings if "Last edited still" in w]
    path = mini_root / "company/aims/a.md"
    path.write_text(set_last_edited(read(path), "16 October 2026") + "\nA line.\n", encoding="utf-8")
    run_build(mini_root, today=TODAY)                                  # TODAY is 16 October 2026
    path.write_text(read(path) + "\nAnother line.\n", encoding="utf-8")
    assert not stale(run_build(mini_root, today=TODAY))                # edited again on the day it is dated
    path.write_text(read(path) + "\nA third line.\n", encoding="utf-8")
    assert stale(run_build(mini_root, today=date(2026, 10, 17)))       # edited the day after, date not moved
