"""Headers, tables, dates, tickets, placeholders, the manifest, clauses and open items."""
from datetime import date

from aimsite.clauses import clause_refs, classify_status, parse_clause_table, ref_matches, split_status
from aimsite.header import date_words, latest_change, parse_date, parse_header, split_cells, tables
from aimsite.manifest import load_manifest, structure_files, validate
from aimsite.openitems import parse_open_items
from aimsite.text import TicketFilter, dangling_after_strip, fill_placeholders

from conftest import read

HEADER = """# Title

| | |
|---|---|
| **Status** | in use |
| **Review** | Author-reviewed; independent review not yet done |
| **Owner** | Alex Owner |
| **Last edited** | 16 October 2026 |
| **Next review** | 2027-04-01 |
| **Version** | 0.3 |

Body.
"""


def test_header_reads_the_four_rows_and_the_optional_ones():
    h = parse_header(HEADER, "x.md")
    assert h.status == "In use"                      # matched whatever its capitals
    assert h.review_kind == "Author-reviewed" and "independent" in h.review
    assert h.owner == "Alex Owner"
    assert h.last_edited == date(2026, 10, 16)
    assert h.next_review == date(2027, 4, 1)
    assert h.version == "0.3" and h.warnings == []


def test_header_warns_for_missing_rows_bad_status_and_bad_dates():
    md = "# T\n\n| | |\n|---|---|\n| **Status** | Live |\n| **Last edited** | 16/10/2026 |\n| **Next review** | soon |\n"
    w = " | ".join(parse_header(md, "x.md").warnings)
    assert "no Review row" in w and "no Owner row" in w and "Status 'Live'" in w
    assert "Last edited '16/10/2026'" in w and "Next review 'soon'" in w
    assert "no standard header table" in parse_header("# T\n\ntext\n", "x.md").warnings[0]


def test_dates_do_not_depend_on_the_machine_locale():
    # Month names come from a fixed table, never from strftime or strptime.
    assert parse_date("1 March 2027") == date(2027, 3, 1)
    assert parse_date("1 march 2027") == date(2027, 3, 1)
    assert parse_date("31 February 2027") is None and parse_date("1 Mars 2027") is None and parse_date(None) is None
    assert date_words(date(2026, 8, 5)) == "5 August 2026" and date_words(None) == "not recorded"


def test_a_pipe_inside_a_cell_does_not_split_it():
    assert split_cells(r"| a \| b | c |") == ["a | b", "c"]
    assert split_cells("| `x | y` | z |") == ["`x | y`", "z"]
    assert split_cells("| | |") == ["", ""]
    assert split_cells("| one ` tick | two |") == ["one ` tick", "two"]


def test_tables_skip_fenced_code_and_separator_rows():
    md = "| A | B |\n|---|---|\n| 1 | 2 |\n\n```\n| not | a table |\n```\n"
    assert tables(md) == [[["A", "B"], ["1", "2"]]]
    assert latest_change("| Version | Date | Change |\n|---|---|---|\n| 1 | d | first |\n| 2 | d | second |\n") == "second"


def test_tickets_are_removed_only_for_configured_prefixes():
    t = TicketFilter(["TASK", "JOB"])
    assert t.strip("Checked the boundary (TASK-12).") == "Checked the boundary."
    assert t.strip("Done, JOB-7, and closed") == "Done, and closed"
    assert t.strip("<code>TASK-1</code> stays") == "<code>TASK-1</code> stays"
    assert t.has("see TASK-9") and not t.has("see OTHER-9") and t.find("TASK-1 JOB-2") == ["TASK-1", "JOB-2"]
    assert dangling_after_strip(t.strip("carried by TASK-3.")) == ["carried by"]
    off = TicketFilter([])
    assert off.strip("keeps TASK-12") == "keeps TASK-12" and not off.has("TASK-12") and off.pattern is None


def test_placeholders_fill_known_keys_and_report_unknown_ones():
    warnings: list[str] = []
    out = fill_placeholders("{{org.name}} uses AI. Ask {{ org.owner }} or {{org.nobody}}.", {"name": "Example Co", "owner": "Alex"}, "p.md", warnings)
    assert out == "Example Co uses AI. Ask Alex or {{org.nobody}}."
    assert len(warnings) == 1 and "org.nobody" in warnings[0] and warnings[0].startswith("p.md: ")


def test_manifest_loads_settings_and_default_layout(mini_root):
    m = load_manifest(mini_root / "aims-site" / "manifest.yaml")
    assert m.site_name == "Example AIMS" and m.root == mini_root.resolve() and m.content == "company"
    assert m.out_dir == mini_root.resolve() / "aims-site" / "site" and m.data_dir.name == "data"
    assert m.index_source == "company/aims/README.md" and m.open_items_source == "company/records/aims-open-items.md"
    assert m.approver == "Sam Reviewer" and m.queue_heading == "waiting for sam" and m.lives == {"wiki": "the wiki"}
    assert m.tickets.has("TASK-1") and m.tool_words == ["Chatbot", "Transcriber"] and m.theme == "plain"
    assert m.by_id("a").source == "company/aims/a.md" and m.by_source("company\\aims\\a.md").id == "a"
    assert validate(m) == []


def test_manifest_layout_can_be_set_for_a_config_at_the_folder_root(tmp_path):
    (tmp_path / "content" / "aims").mkdir(parents=True)
    cfg = tmp_path / "site-config.yaml"
    cfg.write_text("site: {name: T}\npaths: {root: ., content: content, data: data, out: site, state: .build}\n", encoding="utf-8")
    m = load_manifest(cfg)
    assert m.root == tmp_path.resolve() and m.out_dir == tmp_path.resolve() / "site" and m.state_dir.name == ".build"
    assert m.index_source == "content/aims/README.md"


def test_validate_reports_problems_without_failing(mini_root):
    (mini_root / "company" / "analysis").mkdir()
    (mini_root / "company" / "analysis" / "stray.md").write_text("# Stray\n", encoding="utf-8")
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf).replace("  - [AI inventory, \"https://inventory.example.org/\"]", "  - [AI inventory, \"https://inventory.example.org/\"]\n  - just a label")
                  + "  - {id: a, title: Again, group: Nowhere, source: company/missing.md, lives: cloud}\n", encoding="utf-8")
    w = " | ".join(validate(load_manifest(mf)))
    assert "duplicate id 'a'" in w and "source missing" in w and "unknown group 'Nowhere'" in w and "unknown lives 'cloud'" in w
    assert "stray.md is not listed" in w and "not a [label, url] pair" in w


def test_structure_files_cover_readmes_above_scanned_folders(mini_root):
    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf) + "  - {id: law, title: Law, group: Reference texts, source: company/reference/law/act, scan: true}\n", encoding="utf-8")
    known = structure_files(load_manifest(mf))
    assert "company/reference/law/act/README.md" in known and "company/reference/README.md" in known
    assert "company/README.md" not in known


def test_status_cell_is_split_on_its_status_word_not_its_punctuation():
    # The chip used to be cut at the first colon or full stop, wherever it fell.
    assert split_status("In use for AI-03 (Chatbot: support answers), narrowed on 19 October 2026. More") == \
        ("In use", "for AI-03 (Chatbot: support answers), narrowed on 19 October 2026. More")
    assert split_status("Approved 26 June 2026") == ("Approved", "26 June 2026")
    assert split_status("Partly: resourcing is volunteered") == ("Partly", "resourcing is volunteered")
    assert split_status("Draft. One assessed; seven remaining") == ("Draft", "One assessed; seven remaining")
    assert split_status("**Open**") == ("Open", "")
    assert split_status("Not met") == ("Not met", "") and split_status("Opening soon") == ("Opening soon", "")
    assert classify_status("Not met") == "red" and classify_status("Partly: x") == "amber" and classify_status("?") == "none"


def test_clause_refs_ranges_and_matching():
    assert clause_refs("5.3, 7.5.2, A.3.2") == ["5.3", "7.5.2", "A.3.2"]
    assert clause_refs("7.4, A.8.3 to A.8.5") == ["7.4", "A.8.3", "A.8.4", "A.8.5"]
    assert clause_refs("4.1 (a)") == ["4.1"] and clause_refs("Crosswalk") == [] and clause_refs("5.2, A.2") == ["5.2", "A.2"]
    assert ref_matches("A.8", "A.8.3") and ref_matches("6.1.2", "6.1") and not ref_matches("A.8", "A.80.1") and not ref_matches("4.1", "4.2")


def test_clause_table_rows(manifest, mini_root):
    rows = parse_clause_table(read(mini_root / "company" / "aims" / "README.md"), manifest)
    assert [r.clause for r in rows] == ["4.1", "6.1.2, 8.2"]
    assert rows[0].label == "In use" and rows[0].note == "Reviewed yearly" and rows[0].colour == "green"
    assert rows[0].satisfied_ids == ["a"] and "@@SITE@@/docs/a.html" in rows[0].satisfied_html
    assert rows[1].refs == ["6.1.2", "8.2"] and rows[1].colour == "red"
    twice = parse_clause_table("## The AIMS by clause\n\n| Clause | Requirement | Satisfied by | Status |\n|---|---|---|---|\n| 4.1 | a | x | Open |\n| 4.1 | b | y | Open |\n", manifest)
    assert [r.id for r in twice] == ["4-1", "4-1-2"]


def test_open_items_sections_queue_and_tickets(manifest, mini_root):
    o = parse_open_items(read(mini_root / "company" / "records" / "aims-open-items.md"), manifest)
    assert o.updated == date(2026, 10, 14) and len(o.sources) == 1 and "Ticket" not in o.sources[0]
    assert [i.due for i in o.items] == [date(2026, 11, 30), None] and "TASK" not in o.items[0].html
    assert o.has_queue and o.queue_heading == "Waiting for Sam's sign-off" and "Fridays" in o.queue_intro_html
    assert [q.resolved for q in o.queue] == [False, True] and o.queue[0].needed_by == date(2026, 10, 20)
    assert "Other notes are kept" in o.rest_html and o.warnings == []


def test_open_items_keeps_every_section_wherever_it_sits(manifest):
    md = "# T\n\n## Background\n\nEarly note.\n\n## Open items\n\n| Item | Due |\n|---|---|\n| One | |\n\n## Later\n\nLate note.\n"
    o = parse_open_items(md, manifest)
    assert not o.has_queue and len(o.items) == 1
    assert "Early note." in o.rest_html and "Late note." in o.rest_html     # both used to vanish
