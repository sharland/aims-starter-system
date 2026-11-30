"""The checks the build runs over its own output."""
import re
from pathlib import Path

from aimsite.checks import (bare_codes, check_bare_codes, check_contrast, check_dashes, check_no_iso_text, check_no_tickets,
                            contrast_ratio, text_units)
from aimsite.documents import load_document
from aimsite.text import TicketFilter

ENGINE = Path(__file__).resolve().parent.parent
CODE = re.compile(r"\bAI-\d{2}\b")
EM = "\u2014"


def test_standards_text_is_found_and_unreadable_folders_are_reported(tmp_path):
    iso = tmp_path / "ref" / "iso-1"
    iso.mkdir(parents=True)
    words = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu"
    (iso / "text.md").write_text(f"Intro.\n\n{words}\n", encoding="utf-8")
    pdf_only = tmp_path / "ref" / "iso-2"
    pdf_only.mkdir()
    (pdf_only / "standard.pdf").write_bytes(b"%PDF")
    pages = {"a.html": f"<p>Quoting: {words}.</p>", "b.html": "<p>alpha beta gamma. 5.4 delta epsilon</p>"}
    found = check_no_iso_text(pages, [iso, pdf_only, tmp_path / "absent"], tmp_path)
    assert any(f.startswith("a.html: contains text from text.md") for f in found) and not any(f.startswith("b.html") for f in found)
    assert any(f.startswith("ref/iso-2: the copy check cannot read anything") for f in found)     # used to pass silently


def test_ticket_check_follows_the_configured_prefixes():
    pages = {"p.html": "<p>See TASK-4 and TASK-4.</p>", "q.html": "<p>OTHER-1</p>"}
    assert check_no_tickets(pages, TicketFilter(["TASK"])) == ["p.html: ticket number shown (TASK-4)"]
    assert check_no_tickets(pages, TicketFilter([])) == []


def test_text_units_are_rows_or_innermost_blocks():
    html = ("<table><tr><td>AI-01</td><td><p>Chatbot for support</p></td></tr></table>"
            "<ul><li>Outer <ul><li>AI-02 inner</li></ul></li></ul><script>AI-09</script><h2>AI-03 heading</h2>")
    units = text_units(html)
    assert "AI-01 Chatbot for support" in units and "AI-02 inner" in units and "AI-03 heading" in units
    assert not any("AI-09" in u for u in units)


def test_bare_codes_need_a_tool_name_once_per_page():
    tools = ["Chatbot", "Transcriber"]
    assert bare_codes("<p>AI-01 is in use.</p>", CODE, tools) == ["AI-01"]
    assert bare_codes("<p>AI-01 (Chatbot: support) is in use.</p><p>AI-01 again.</p>", CODE, tools) == []
    assert bare_codes("<table><tr><td>AI-02</td><td>Transcriber</td></tr><tr><td>AI-03</td><td>none</td></tr></table>", CODE, tools) == ["AI-03"]
    # A tool name elsewhere on the page does not cover a code it is not beside.
    assert bare_codes("<div><p>We use Chatbot.</p><p>AI-04 is new.</p></div>", CODE, tools) == ["AI-04"]
    pages = {"x.html": "<p>AI-05</p>", "y.html": "<p>nothing</p>"}
    assert check_bare_codes(pages, r"\bAI-\d{2}\b", tools) == ["x.html: inventory code without a tool name nearby (AI-05)"]
    assert check_bare_codes(pages, None, tools) == [] and "not a valid expression" in check_bare_codes(pages, "(", tools)[0]


def test_dashes_are_allowed_only_where_a_source_has_them(manifest, mini_root):
    b = mini_root / "company" / "records" / "b.md"
    b.write_text(b.read_text(encoding="utf-8") + f"\nA quoted line {EM} kept as written.\n", encoding="utf-8")
    docs = {e.id: load_document(e, manifest) for e in manifest.entries}
    pages = {"docs/b.html": f"<p>A quoted line {EM} kept as written.</p>",
             "docs/a.html": f"<p>Template text {EM} added by mistake.</p>",
             "index.html": "<p>No dashes here.</p>"}
    assert check_dashes(pages, docs, manifest) == ["docs/a.html: 1 dash(es) not in the source document"]


def test_both_shipped_themes_meet_contrast_in_both_modes():
    for theme in sorted((ENGINE / "themes").iterdir()):
        assert check_contrast(theme / "site.css") == [], theme.name
    assert round(contrast_ratio("#000000", "#ffffff")) == 21


def test_contrast_check_reports_weak_and_missing_tokens(tmp_path):
    css = tmp_path / "site.css"
    css.write_text(':root { --paper: #ffffff; --wash: #f6f7f9; --text: #b4b5ba; --text-soft: #333333; }\n:root[data-theme="dark"] { --paper: #101010; --wash: #181818; --text: #ffffff; }\n', encoding="utf-8")
    problems = check_contrast(css)
    assert any(p.startswith("light: --text on --paper is") for p in problems)
    assert any(p.startswith("dark: --text-soft on --paper is") for p in problems)      # inherited from light, unreadable on dark
    assert "was not found" in check_contrast(tmp_path / "missing.css")[0]
