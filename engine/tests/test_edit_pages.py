import zipfile
from datetime import date

from build import run_build, run_handover

from conftest import read

T = date(2026, 11, 30)


def _cfg(resettable):
    return resettable / "site-config.yaml"


def test_editable_pages_carry_hidden_buttons_and_others_do_not(resettable):
    run_build(config=_cfg(resettable), all=True, today=T)
    page = read(resettable / "site/docs/policy.html")
    assert 'data-edit href="../edit.html?doc=policy" hidden' in page and "data-ask-ai hidden" in page
    assert "data-ai-panel" in page and "Please edit one document in this folder." in page
    assert "File: content/aims/policy.md" in page and 'src="../assets/edit.js?v=' in page
    remote = read(resettable / "site/docs/remote.html")
    assert "data-edit" not in remote and "data-ask-ai" not in remote and "data-ai-panel" not in remote
    assert "data-edit" not in read(resettable / "site/index.html")


def test_the_editing_page_is_built_and_linked(resettable):
    run_build(config=_cfg(resettable), all=True, today=T)
    page = read(resettable / "site/editing.html")
    for needle in ("Editing this site", "Sam Carter", "Ask an AI", "edit-backups", "one person"):
        assert needle in page, needle
    index = read(resettable / "site/index.html")
    assert index.count('href="editing.html"') == 2                    # the sidebar and the footer
    assert (resettable / "site/assets/edit.js").is_file()


def test_the_edit_page_is_built_with_what_the_script_needs(resettable):
    run_build(config=_cfg(resettable), all=True, today=T)
    page = read(resettable / "site/edit.html")
    for needle in ("data-editor", "data-editor-form", "data-editor-text", "data-editor-preview", "data-editor-warnings",
                   "data-approved-choice", "data-whole-file", "data-save", "data-cancel", 'href="editing.html"',
                   "data-editor-title", "data-editor-path", "data-extra-rows", "data-last-edited-note", "data-editor-status",
                   'data-field="review-kind"', 'data-field="next-review"', 'value="keep"', 'value="author"',
                   "To edit, open this site from its start icon.", 'src="assets/edit.js?v=',
                   "data-editor-mixed hidden", "This file mixes Windows and Unix line endings.",
                   "The heading inside the document. The name in the site's lists is set in the settings file."):
        assert needle in page, needle
    assert "<textarea data-editor-text" in page and "</textarea>" in page
    assert "edit.html" not in read(resettable / "site/index.html")          # reached only from a document's Edit button


def test_nothing_of_it_is_built_when_edit_is_off(resettable):
    cfg = _cfg(resettable)
    cfg.write_text(read(cfg).replace("edit: true", "edit: false"), encoding="utf-8")
    run_build(config=cfg, all=True, today=T)
    site = resettable / "site"
    assert not (site / "editing.html").exists() and not (site / "edit.html").exists() and not (site / "assets/edit.js").exists()
    for p in site.rglob("*.html"):
        text = read(p)
        assert "data-edit" not in text and "edit.js" not in text and "editing.html" not in text, p.name


def test_a_handover_copy_has_none_of_it(resettable):
    report = run_handover(today=T, config=_cfg(resettable))
    with zipfile.ZipFile(report.handover) as z:
        names = z.namelist()
        assert not [n for n in names if n.endswith(("editing.html", "edit.html", "edit.js")) or "edit-backups" in n]
        assert "data-edit" not in z.read(next(n for n in names if n.endswith("docs/policy.html"))).decode("utf-8")
        for n in names:
            if n.endswith((".html", ".js")):
                text = z.read(n).decode("utf-8")
                assert "edit.js" not in text and "editing.html" not in text, n


def test_a_scanned_reference_text_has_no_buttons(resettable):
    # Added here rather than to the fixture, whose list of entries the reset tests check exactly.
    folder = resettable / "content/reference/law"
    folder.mkdir(parents=True)
    (folder / "act.md").write_text("# The Act\n\nSection 1. A short official text, kept as it was published.\n", encoding="utf-8")
    cfg = _cfg(resettable)
    cfg.write_text(read(cfg) + "  - {id: law, title: The Law, group: Reference texts, source: content/reference/law, scan: true}\n",
                   encoding="utf-8")
    run_build(config=cfg, all=True, today=T)
    page = read(resettable / "site/docs/law-act.html")
    assert "Section 1." in page
    assert "data-edit" not in page and "data-ask-ai" not in page and "data-ai-panel" not in page


def test_only_edit_on_builds_no_maintenance_page(resettable):
    cfg = _cfg(resettable)
    cfg.write_text(read(cfg).replace("rebuild: true", "rebuild: false").replace("reset: true", "reset: false"), encoding="utf-8")
    run_build(config=cfg, all=True, today=T)
    site = resettable / "site"
    assert (site / "edit.html").is_file() and not (site / "maintenance.html").exists()
    for p in site.rglob("*.html"):
        assert "maintenance.html" not in read(p), p.name


def test_switching_edit_off_removes_its_files(resettable):
    cfg = _cfg(resettable)
    run_build(config=cfg, all=True, today=T)
    site = resettable / "site"
    assert (site / "edit.html").is_file() and (site / "editing.html").is_file() and (site / "assets/edit.js").is_file()
    cfg.write_text(read(cfg).replace("edit: true", "edit: false"), encoding="utf-8")
    run_build(config=cfg, today=T)
    assert not (site / "edit.html").exists() and not (site / "editing.html").exists() and not (site / "assets/edit.js").exists()
