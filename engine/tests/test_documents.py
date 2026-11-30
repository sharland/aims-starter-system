"""Documents, links and how links are resolved for each kind of site."""
from pathlib import Path

from aimsite.documents import SITE, SRC, LinkResolver, load_document, rewrite_links
from aimsite.manifest import Entry

from conftest import read


def test_document_title_header_body_and_sections(manifest):
    d = load_document(manifest.by_id("a"), manifest)
    assert d.title == "Document A" and d.header.status == "In use" and d.header.version == "1.2"
    assert "Example Company Ltd" not in d.html and "<hr" not in d.html.split("<h2")[0]      # company line and rule dropped
    assert "An opening paragraph." in d.html and "Author-reviewed" not in d.html             # header table dropped, intro kept
    assert [h[1] for h in d.headings] == ["First section", "Controls", "Revision history"]
    assert d.sections[0].heading == "First section" and "opening paragraph" in d.sections[0].text
    assert d.latest_change == "Added the controls table" and d.links_out == ["b"]
    assert '<div class="table-wrap"' in d.html and d.warnings == []


def test_tickets_leave_the_page_and_the_title(manifest):
    d = load_document(manifest.by_id("b"), manifest)
    assert "TASK-12" not in d.html and "AI-01 (Chatbot: support answers)" in d.html


def test_links_are_stored_without_any_machine_path(manifest, mini_root):
    e = manifest.by_id("a")
    html = ('<a href="../records/b.md#evidence">B</a> <a href="notes/My%20Notes.txt">N</a> <img src="pic.png"> '
            '<a href="https://example.org/x">X</a> <a href="#here">H</a> <a href="mailto:a@example.org">M</a>')
    out, ids = rewrite_links(html, e, manifest)
    assert f'href="{SITE}docs/b.html#evidence"' in out and ids == ["b"]
    assert f'href="{SRC}company/aims/notes/My%20Notes.txt"' in out               # %20 decoded, then quoted again
    assert f'src="{SRC}company/aims/pic.png"' in out                              # images are rewritten too
    assert 'href="https://example.org/x"' in out and 'href="#here"' in out and 'href="mailto:a@example.org"' in out
    assert "file://" not in out and str(mini_root) not in out


def test_a_link_outside_the_folder_is_left_and_reported(manifest):
    warnings: list[str] = []
    out, _ = rewrite_links('<a href="../../../elsewhere/x.md">x</a>', manifest.by_id("a"), manifest, warnings)
    assert 'href="../../../elsewhere/x.md"' in out and "points outside the folder" in warnings[0]


def test_resolver_relative_mode_points_back_to_the_folder(manifest):
    r = LinkResolver(manifest, manifest.out_dir, "relative")
    html = f'<a href="{SITE}docs/b.html">B</a> <a href="{SRC}company/aims/a.md">src</a>'
    assert r.resolve(html, "../") == '<a href="../docs/b.html">B</a> <a href="../../../company/aims/a.md">src</a>'
    assert r.resolve(html, "") == '<a href="docs/b.html">B</a> <a href="../../company/aims/a.md">src</a>'
    assert r.shows_source(manifest.by_id("a")) and r.used == set()


def test_resolver_copy_mode_copies_attachments_and_drops_other_links(manifest, mini_root):
    (mini_root / "company" / "records" / "deck.pptx").write_bytes(b"x")
    (mini_root / "company" / "reference" / "iso-42001").mkdir(parents=True)
    (mini_root / "company" / "reference" / "iso-42001" / "standard.pdf").write_bytes(b"x")
    r = LinkResolver(manifest, manifest.out_dir, "copy")
    html = (f'<a href="{SRC}company/records/deck.pptx">deck</a> <a href="{SRC}company/aims/a.md">markdown</a> '
            f'<a href="{SRC}company/reference/iso-42001/standard.pdf">licensed</a> <a href="{SRC}aims-site/build.py">code</a>')
    out = r.resolve(html, "../")
    assert '<a href="../files/company/records/deck.pptx">deck</a>' in out and r.used == {"company/records/deck.pptx"}
    # Markdown sources, excluded folders and anything outside the content folder are never published.
    assert "markdown" in out and "licensed" in out and "code" in out and out.count("<a ") == 1 and "@@" not in out
    deck = Entry(id="d", title="Deck", group="", source="company/records/deck.pptx")
    assert r.shows_source(deck) and not r.shows_source(manifest.by_id("a"))


def test_resolver_none_mode_keeps_images_only(manifest, mini_root):
    (mini_root / "company" / "aims" / "pic.png").write_bytes(b"x")
    r = LinkResolver(manifest, manifest.out_dir, "none")
    out = r.resolve(f'<a href="{SRC}company/records/b.md">text</a> <img src="{SRC}company/aims/pic.png">', "")
    assert out == 'text <img src="files/company/aims/pic.png">' and r.used == {"company/aims/pic.png"}
    assert not r.shows_source(manifest.by_id("a"))


def test_placeholders_are_filled_when_the_site_opts_in(mini_root):
    from aimsite.documents import link_targets
    from aimsite.manifest import load_manifest

    mf = mini_root / "aims-site" / "manifest.yaml"
    mf.write_text(read(mf).replace("site:\n", "organisation: {name: Example Co}\nsite:\n  placeholders: true\n", 1), encoding="utf-8")
    doc = mini_root / "company" / "records" / "b.md"
    doc.write_text(read(doc) + "\n{{org.name}} keeps this record. {{org.missing}} does not.\n", encoding="utf-8")
    m = load_manifest(mf)
    link_targets(m)
    d = load_document(m.by_id("b"), m)
    assert "Example Co keeps this record." in d.html and any("org.missing" in w for w in d.warnings)


def test_no_absolute_paths_survive_in_parsed_documents(manifest, mini_root):
    for e in manifest.entries:
        d = load_document(e, manifest)
        assert "file:" not in d.html and str(Path(mini_root)) not in d.html
