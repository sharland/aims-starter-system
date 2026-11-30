import zipfile

from aimsite.manifest import load_manifest
from aimsite.registers import load_registers
from aimsite.reset import run_reset
from build import run_build

from conftest import TODAY, read


def test_maintenance_page_shows_the_plan_and_warning(resettable):
    run_build(config=resettable / "site-config.yaml", all=True, today=TODAY)
    page = read(resettable / "site/maintenance.html")
    assert 'class="warning"' in page and "Do not run it on a site that holds your real records." in page
    assert "<details" in page and "<details open" not in page
    assert 'data-site-name="Example Co AIMS"' in page and "build --reset" in page and "reset-backups" in page
    assert page.count("disabled") >= 2 and 'data-action="reset"' in page and 'data-action="rebuild"' in page
    for line in ("1 register emptied (2 rows)", "1 register cleared of its answers (3 rows)", "1 document removed", "9 passages in 4 documents", "3 names in the settings"):
        assert line in page, line
    assert 'href="maintenance.html">Site maintenance</a>' in read(resettable / "site/index.html")


def test_an_emptied_register_still_has_its_page(resettable):
    cfg = resettable / "site-config.yaml"
    run_reset(cfg, "Example Co AIMS", today=TODAY, build=run_build)
    inventory, registers = load_registers(load_manifest(cfg))
    for reg in [inventory] + registers:
        page = read(resettable / "site" / reg.href)
        assert "What it asks for" in page if reg.spec.id == "soa" else "No rows yet." in page


def test_no_page_and_no_link_when_actions_are_off(built):
    root, site, report = built
    assert not (site / "maintenance.html").exists() and "maintenance.html" not in read(site / "index.html")


def test_page_after_a_reset_and_with_a_bad_marker(resettable):
    cfg = resettable / "site-config.yaml"
    p = resettable / "content/aims/plain.md"
    original = read(p)
    p.write_text(original + "\nstray <!-- /example -->\n", encoding="utf-8")
    r = run_build(config=cfg, all=True, today=TODAY)
    page = read(resettable / "site/maintenance.html")
    assert any("plain.md: line" in w for w in r.warnings) and "plain.md" in page and 'data-action="reset"' not in page
    p.write_text(original, encoding="utf-8")
    run_reset(cfg, "Example Co AIMS", today=TODAY, build=run_build)
    page = read(resettable / "site/maintenance.html")
    assert "There is nothing to reset." in page and 'data-action="reset"' not in page and 'data-action="rebuild"' in page


def test_handover_copy_has_no_maintenance_page(resettable):
    from build import run_handover
    z = zipfile.ZipFile(run_handover(config=resettable / "site-config.yaml", today=TODAY).handover)
    assert "maintenance.html" not in z.namelist()


def test_a_header_only_register_has_its_page_and_listings(resettable):
    cfg = resettable / "site-config.yaml"
    (resettable / "data/risks.csv").write_text("Risk,Owner,Status\n", encoding="utf-8")
    cfg.write_text(read(cfg).replace("groups: [", "  - id: risks\n    title: Risk register\n    kind: risks\n    file: risks.csv\ngroups: [", 1),
                   encoding="utf-8")
    run_build(config=cfg, all=True, today=TODAY)
    site = resettable / "site"
    page = read(site / "registers/risks.html")
    assert "No rows yet." in page and all(c in page for c in ("Risk", "Owner", "Status"))
    assert 'href="registers/risks.html"' in read(site / "registers.html")
    assert 'href="../registers/risks.html" aria-current="page">Risk register' in page    # the sidebar
    assert 'registers/risks.html">Risk register' in read(site / "index.html")


def test_removal_lines_use_singular_forms_and_drop_zero_counts():
    from aimsite.render import removal_lines
    from aimsite.reset import ResetPlan
    one = ResetPlan(site_name="X", config="c", delete={"a": "a.md"}, documents={"b.md": 1},
                    registers={"r.csv": ("rows", 1)}, organisation={"name": "[n]"})
    assert removal_lines(one) == ["1 register emptied (1 row)", "1 document removed", "1 passage in 1 document",
                                  "1 name in the settings"]
    some = ResetPlan(site_name="X", config="c", documents={"b.md": 2, "c.md": 1})
    assert removal_lines(some) == ["3 passages in 2 documents"]


def test_removal_lines_word_emptied_and_cleared_registers_apart():
    from aimsite.render import removal_lines
    from aimsite.reset import ResetPlan
    plan = ResetPlan(site_name="X", config="c", registers={"a.csv": ("rows", 4), "b.csv": ("rows", 0),
                                                            "c.csv": ("keep", 1), "d.csv": ("keep", 6)})
    assert removal_lines(plan) == ["2 registers emptied (4 rows)", "2 registers cleared of their answers (7 rows)"]
    assert removal_lines(ResetPlan(site_name="X", config="c", registers={"c.csv": ("keep", 1)})) == [
        "1 register cleared of its answers (1 row)"]


def test_the_page_and_the_command_share_the_warning(resettable):
    from aimsite.reset import RESET_WARNING
    run_build(config=resettable / "site-config.yaml", all=True, today=TODAY)
    page = read(resettable / "site/maintenance.html")
    assert RESET_WARNING.startswith("Warning. This removes all example material from this site:")
    assert "<strong>Warning</strong>. " + RESET_WARNING[len("Warning. "):] in page


def test_site_name_is_escaped_on_the_page(resettable):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace('name: "{{org.short_name}} AIMS"', "name: 'Ex \"Co\" <b> AIMS'"), encoding="utf-8")
    run_build(config=cfg, all=True, today=TODAY)
    page = read(resettable / "site/maintenance.html")
    assert 'data-site-name="Ex &#34;Co&#34; &lt;b&gt; AIMS"' in page
    assert "<b>" not in page and 'Ex "Co"' not in page
