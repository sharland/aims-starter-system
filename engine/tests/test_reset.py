from datetime import date, datetime
from pathlib import Path

import pytest
import yaml

from aimsite.manifest import load_manifest
from aimsite.reset import ResetRefused, plan_reset, reset_text, run_reset
from aimsite.text import strip_markers

from conftest import TODAY, read


def test_actions_are_off_unless_stated(mini_root, resettable):
    off = load_manifest(mini_root / "aims-site" / "manifest.yaml")
    assert off.actions == {} and not off.action("reset") and not off.action("rebuild")
    assert off.reset_organisation is False
    on = load_manifest(resettable / "site-config.yaml")
    assert on.action("reset") and on.action("rebuild") and on.reset_organisation
    assert on.reset_prompts["name"] == "[Your company's legal name]"
    assert on.backups_dir == resettable / "reset-backups"


def test_example_flags_are_read(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    assert [e.id for e in m.entries if e.example] == ["decision-example-v1"]
    by = {r.id: r for r in m.registers}
    assert by["systems"].example == "rows" and by["soa"].example == "keep"
    assert by["soa"].example_keep == ["Control", "What it asks for"]


def test_unknown_action_and_bad_example_setting_are_reported(resettable):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace("rebuild: true", "rebuild: true\n  wipe: true").replace("example: rows", "example: some"), encoding="utf-8")
    problems = load_manifest(cfg).problems
    assert any("unknown action 'wipe'" in p for p in problems) and any("register 'systems'" in p for p in problems)


def test_strip_markers_keeps_the_content():
    src = "a\n<!-- example -->\nb\n<!-- /example -->\nc <!-- example: X -->d<!--/example--> e\n"
    assert strip_markers(src) == "a\nb\nc d e\n"
    assert strip_markers("no markers\r\n") == "no markers\r\n"


def test_a_marked_site_builds_exactly_as_an_unmarked_one(resettable, tmp_path):
    from build import run_build
    marked = tmp_path / "marked"; plain = tmp_path / "plain"
    run_build(config=resettable / "site-config.yaml", all=True, today=TODAY, out=marked)
    for p in (resettable / "content").rglob("*.md"):
        p.write_text(strip_markers(read(p)), encoding="utf-8")
    run_build(config=resettable / "site-config.yaml", all=True, today=TODAY, out=plain)
    pages = sorted(p.relative_to(marked).as_posix() for p in marked.rglob("*.html"))
    assert pages and pages == sorted(p.relative_to(plain).as_posix() for p in plain.rglob("*.html"))
    assert 'data-action="reset"' in read(marked / "maintenance.html")
    # Stripped of markers, the passages are gone from the plan (the registers, the decision
    # record and the settings are still example material, so the reset is not yet empty).
    assert "passages in" in read(marked / "maintenance.html")
    assert "passages in" not in read(plain / "maintenance.html")
    for rel in pages:
        assert "example --" not in read(marked / rel)
        if rel != "maintenance.html":          # that page reports the markers it finds
            assert read(marked / rel) == read(plain / rel), rel


def test_marker_variants_are_recognised():
    from aimsite.text import MARKER_OPEN, MARKER_CLOSE
    wrapped = MARKER_OPEN.search("x <!-- example: first line\n  second line -->y")
    assert wrapped and wrapped.group("text").split() == ["first", "line", "second", "line"]
    assert strip_markers("x <!-- example: first line\n  second line -->y") == "x y"
    assert MARKER_CLOSE.search("<!-- / example -->")
    assert strip_markers("a<!-- / example -->b") == "ab"
    assert strip_markers("<!-- Example -->\nkeep\n<!-- /EXAMPLE -->\n") == "keep\n"
    assert strip_markers("a\r\n<!-- example -->\r\nb\r\n<!-- /example -->\r\nc\r\n") == "a\r\nb\r\nc\r\n"
    assert MARKER_OPEN.search("<!-- example -->").group("text") is None
    assert MARKER_OPEN.search("<!-- Example:  Your Name  -->").group("text") == "Your Name"


def test_reset_text_removes_replaces_and_tidies():
    src = ("Intro.\n\n- keep;\n- <!-- example -->drop with AI-01;<!-- /example -->\n\n"
           "<!-- example: List your systems here. -->Today these are AI-01.<!-- /example -->\n\n"
           "<!-- example -->\n## Worked example\n\nText.\n<!-- /example -->\n\n## Next\n\n"
           "| A | B |\n|---|---|\n| <!-- example -->x | y<!-- /example --> |\n| keep | <!-- example -->1 May<!-- /example --> |\n")
    out, n = reset_text(src)
    assert n == 5
    assert out == ("Intro.\n\n- keep;\n\nList your systems here.\n\n## Next\n\n"
                   "| A | B |\n|---|---|\n| keep |  |\n")
    assert reset_text("a\r\n<!-- example -->b<!-- /example -->\r\nc\r\n") == ("a\r\nc\r\n", 1)


@pytest.mark.parametrize("bad", ["x <!-- /example -->", "<!-- example --> x",
                                 "<!-- example -->a<!-- example -->b<!-- /example --><!-- /example -->"])
def test_reset_text_rejects_unpaired_and_nested_markers(bad):
    with pytest.raises(ValueError, match="line 1"):
        reset_text(bad)


def test_reset_text_reports_the_line_of_the_marker():
    with pytest.raises(ValueError, match="line 3"):
        reset_text("a\nb\n<!-- example -->\nc\n")


def test_reset_text_wrapped_and_empty_replacements_and_case():
    out, n = reset_text("a <!-- Example: first line\n   second line -->x<!-- / EXAMPLE --> b\n")
    assert (out, n) == ("a first line second line b\n", 1)
    assert reset_text("a <!-- example: -->x<!-- /example --> b\n") == ("a  b\n", 1)


def test_reset_text_reports_a_comment_that_looks_like_a_marker():
    with pytest.raises(ValueError, match="line 2"):
        reset_text("a\n<!-- example: use -- carefully -->x<!-- /example -->\n")
    with pytest.raises(ValueError, match="line 1"):
        reset_text("<!-- /example extra -->")
    assert reset_text("<!-- examples of use -->\ntext\n") == ("<!-- examples of use -->\ntext\n", 0)


@pytest.mark.parametrize("bad", ["a\n<!-- example: use -- carefully -->x<!-- /example -->\n",
                                 "a\n<!-- /example extra -->\n", "a\n<!-- example extra -->x<!-- /example -->\n"])
def test_the_message_for_a_comment_that_looks_like_a_marker_is_accurate(bad):
    with pytest.raises(ValueError) as caught:
        reset_text(bad)
    assert str(caught.value).startswith("line 2: this is not a well-formed example marker")


def test_reset_text_trims_a_blank_run_it_leaves_at_the_start_or_end():
    assert reset_text("A\n\n<!--example-->x<!--/example-->\n") == ("A\n", 1)
    assert reset_text("<!--example-->\nA\n<!--/example-->\n\nB\n") == ("B\n", 1)
    assert reset_text("A\n\n<!--example-->x<!--/example-->") == ("A\n", 1)
    assert reset_text("\n\nA\n<!-- example -->x<!-- /example -->\nB\n\n") == ("\n\nA\nB\n\n", 1)


def test_reset_text_returns_untouched_lines_byte_for_byte():
    src = "Top\n- \n|\n\n\n\nMiddle\n\n<!-- example -->\ngone\n<!-- /example -->\n\nEnd\n"
    assert reset_text(src) == ("Top\n- \n|\n\n\n\nMiddle\n\nEnd\n", 1)


def test_reset_text_two_passages_on_one_line():
    assert reset_text("a <!-- example -->b<!-- /example --> c <!-- example: D -->e<!-- /example --> f\n") == ("a  c D f\n", 2)
    assert reset_text("<!-- example -->a<!-- /example --> <!-- example -->b<!-- /example -->\nkeep\n") == ("keep\n", 2)


def test_reset_text_a_passage_that_is_the_last_row_of_a_table():
    src = "| A | B |\n|---|---|\n| 1 | 2 |\n| <!-- example -->3 | 4<!-- /example --> |\n\nAfter.\n"
    assert reset_text(src) == ("| A | B |\n|---|---|\n| 1 | 2 |\n\nAfter.\n", 1)
    assert reset_text("| A |\n|---|\n| 1 |\n| <!-- example -->2<!-- /example --> |\n") == ("| A |\n|---|\n| 1 |\n", 1)


def test_reset_text_windows_line_endings_and_a_blank_run_collapse():
    src = "a\r\n\r\n<!-- example -->\r\nb\r\n<!-- /example -->\r\n\r\nc\r\n"
    assert reset_text(src) == ("a\r\n\r\nc\r\n", 1)


def test_plan_lists_exactly_what_is_marked(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    before = {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}
    plan = plan_reset(m)
    assert plan.site_name == "Example Co AIMS" and plan.config == "site-config.yaml"
    assert plan.delete == {"decision-example-v1": "content/aims/decision-records/example-v1.md"}
    assert set(plan.documents) == {"content/aims/README.md", "content/aims/policy.md",
                                   "content/records/event-log.md", "content/records/aims-open-items.md"}
    assert plan.registers == {"data/inventory.csv": ("rows", 2), "data/soa.csv": ("keep", 3)}
    assert plan.organisation == {"name": "[Your company's legal name]", "short_name": "[Your company's everyday name]",
                                 "aims_owner": "[aims owner]"}
    assert not plan.problems and not plan.empty and plan.backup_to == "reset-backups"
    assert plan.summary() == {"registers": 1, "rows": 2, "registers_cleared": 1, "rows_cleared": 3, "documents_removed": 1,
                              "passages": 9, "documents_changed": 4, "settings": 3}
    assert before == {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}


def test_plan_reports_a_bad_marker_and_an_unmarked_site_is_empty(resettable, mini_root):
    p = resettable / "content" / "aims" / "plain.md"
    p.write_text(read(p) + "\nstray <!-- /example -->\n", encoding="utf-8")
    plan = plan_reset(load_manifest(resettable / "site-config.yaml"))
    assert len(plan.problems) == 1 and plan.problems[0].startswith("content/aims/plain.md: line ")
    assert plan_reset(load_manifest(mini_root / "aims-site" / "manifest.yaml")).empty


NOW = datetime(2026, 11, 24, 14, 32)


def _reset(root, **kw):
    from build import run_build
    return run_reset(root / "site-config.yaml", kw.pop("confirm", "Example Co AIMS"), today=date(2026, 11, 24), now=NOW,
                     build=run_build, **kw)


def test_reset_leaves_templates_and_a_backup(resettable):
    plain_before = (resettable / "content/aims/plain.md").read_bytes()
    res = _reset(resettable)
    assert res.backup == resettable / "reset-backups" / "2026-11-24-1432" and (res.backup / "README.txt").is_file()
    assert "AI-01" in read(res.backup / "content/aims/policy.md") and (res.backup / "site-config.yaml").is_file()
    assert not (resettable / "content/aims/decision-records/example-v1.md").exists()
    everything = "".join(read(p) for d in ("content", "data") for p in (resettable / d).rglob("*") if p.is_file())
    everything += read(resettable / "site-config.yaml")
    for gone in ("AI-01", "AI-02", "Sam Carter", "Example Co", "<!-- example", "/example -->", "example: "):
        assert gone not in everything, gone
    assert (resettable / "content/aims/plain.md").read_bytes() == plain_before
    assert "| **Last edited** | 24 November 2026 |" in read(resettable / "content/aims/policy.md")
    assert read(resettable / "data/inventory.csv").strip().count("\n") == 0
    soa = read(resettable / "data/soa.csv").splitlines()
    assert soa[0] == "# version: 0.1" and len(soa) == 5 and all(line.endswith(",,,,") for line in soa[2:])
    cfg = yaml.safe_load(read(resettable / "site-config.yaml"))
    assert cfg["organisation"]["name"] == "[Your company's legal name]" and cfg["reset"]["organisation"] is False
    assert [e["id"] for e in cfg["entries"]] == ["aims-index", "policy", "plain", "crlf", "bare", "remote", "event-log"]
    assert "# Decision records" in read(resettable / "site-config.yaml") and "# the legal name" in read(resettable / "site-config.yaml")
    assert not [w for w in res.warnings if "missing" in w or "link" in w or "Last edited" in w]
    assert not [w for w in res.warnings if "title" in w and "bare.md" not in w]    # bare.md has no header table on purpose
    assert "everyday name] AIMS" in read(resettable / "site/index.html")


def test_second_reset_and_wrong_name_and_switch_off_are_refused(resettable):
    with pytest.raises(ResetRefused, match="does not match"):
        _reset(resettable, confirm="example co aims")
    _reset(resettable)
    with pytest.raises(ResetRefused, match="nothing to reset"):
        _reset(resettable, confirm="[Your company's everyday name] AIMS")
    assert sorted(p.name for p in (resettable / "reset-backups").iterdir()) == ["2026-11-24-1432"]


def test_reset_refuses_when_switched_off_or_a_marker_is_bad(resettable):
    cfg = resettable / "site-config.yaml"
    snapshot = lambda: {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}
    (resettable / "content/aims/plain.md").write_text("# T\n\nstray <!-- /example -->\n", encoding="utf-8")
    before = snapshot()
    with pytest.raises(ResetRefused, match="plain.md: line 3"):
        _reset(resettable)
    assert snapshot() == before
    cfg.write_text(read(cfg).replace("reset: true", "reset: false"), encoding="utf-8")
    before = snapshot()
    with pytest.raises(ResetRefused, match="switched off"):
        _reset(resettable)
    assert snapshot() == before and not (resettable / "reset-backups").exists()


def test_windows_line_endings_and_a_byte_order_mark_survive(resettable):
    for rel in ("content/aims/policy.md", "data/soa.csv", "site-config.yaml"):
        p = resettable / rel
        p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    res = _reset(resettable)
    assert not [w for w in res.warnings if "policy.md" in w]     # the build reads such a file too
    for rel in ("content/aims/policy.md", "data/soa.csv", "site-config.yaml"):
        raw = (resettable / rel).read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b""), rel


def test_a_failure_part_way_puts_everything_back(resettable, monkeypatch):
    import os as _os
    before = {p: p.read_bytes() for d in ("content", "data") for p in (resettable / d).rglob("*") if p.is_file()}
    real, calls = _os.replace, []
    def flaky(src, dst):
        calls.append(dst)
        if len(calls) == 3:
            raise PermissionError("in use by another program")
        return real(src, dst)
    monkeypatch.setattr("aimsite.reset.os.replace", flaky)
    with pytest.raises(ResetRefused, match="put back"):
        _reset(resettable)
    monkeypatch.undo()
    assert before == {p: p.read_bytes() for d in ("content", "data") for p in (resettable / d).rglob("*") if p.is_file()}
    assert "Sam Carter" in read(resettable / "site-config.yaml")


def test_an_existing_backup_folder_is_never_overwritten(resettable):
    (resettable / "reset-backups" / "2026-11-24-1432").mkdir(parents=True)
    assert _reset(resettable).backup.name == "2026-11-24-1432-2"


def test_command_line_reset(capsys, resettable):
    from build import main
    cfg = ["--config", str(resettable / "site-config.yaml")]
    assert main(cfg + ["--reset", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "content/aims/decision-records/example-v1.md" in out and "Sam Carter" in read(resettable / "site-config.yaml")
    assert main(cfg + ["--reset", "--confirm", "wrong"]) == 1 and "Reset refused" in capsys.readouterr().out
    assert main(cfg + ["--reset", "--confirm", "Example Co AIMS"]) == 0 and "Reset done" in capsys.readouterr().out


def test_a_settings_file_the_text_edit_cannot_handle_is_refused(resettable):
    cfg = resettable / "site-config.yaml"
    block = ("reset:\n  organisation: true\n  prompts:\n    name: \"[Your company's legal name]\"\n"
             "    short_name: \"[Your company's everyday name]\"\n")
    assert block in read(cfg)
    cfg.write_text(read(cfg).replace(block, "reset: {organisation: true, prompts: {name: \"[Your company's legal name]\"}}\n"),
                   encoding="utf-8")
    assert load_manifest(cfg).reset_organisation      # still valid settings, written in flow style
    before = {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}
    with pytest.raises(ResetRefused, match="could not be changed safely"):
        _reset(resettable)
    assert before == {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}
    assert not (resettable / "reset-backups").exists()


def test_a_failure_while_putting_back_is_reported(resettable, monkeypatch):
    import os as _os
    import shutil as _shutil
    real_replace, real_copy, stopped = _os.replace, _shutil.copy2, []
    def flaky(src, dst):
        if Path(dst).name == "policy.md":
            stopped.append(dst)
            raise PermissionError("in use by another program")
        return real_replace(src, dst)
    def copy(src, dst, **kw):
        if stopped and Path(dst).name == "README.md":
            raise PermissionError("still locked")
        return real_copy(src, dst, **kw)
    monkeypatch.setattr("aimsite.reset.os.replace", flaky)
    monkeypatch.setattr("aimsite.reset.shutil.copy2", copy)
    with pytest.raises(ResetRefused) as caught:
        _reset(resettable)
    monkeypatch.undo()
    message = str(caught.value)
    assert "could not be put back: content/aims/README.md" in message and "Everything has been put back" not in message
    backup = resettable / "reset-backups" / "2026-11-24-1432"
    assert str(backup) in message and "<!-- example" in read(backup / "content/aims/README.md")


def test_a_reset_after_a_build_gives_no_false_change_warnings(resettable):
    from build import run_build
    run_build(config=resettable / "site-config.yaml", all=True, today=TODAY)
    assert (resettable / ".build" / ".build-state.json").is_file()
    res = _reset(resettable)
    assert not [w for w in res.warnings if "content changed" in w]


def test_the_next_build_after_a_reset_without_one_gives_no_false_change_warnings(resettable):
    from build import run_build
    cfg = resettable / "site-config.yaml"
    run_build(config=cfg, all=True, today=TODAY)
    res = run_reset(cfg, "Example Co AIMS", today=date(2026, 11, 24), now=NOW, build=None)
    assert res.warnings == []
    report = run_build(config=cfg, today=date(2026, 11, 24))
    assert not [w for w in report.warnings if "content changed" in w]


@pytest.mark.parametrize("rel", ["data/soa.csv", "data/inventory.csv"])
def test_a_register_with_old_mac_line_endings_is_refused(resettable, rel):
    p = resettable / rel
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r"))
    before = {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}
    with pytest.raises(ResetRefused, match=rel):
        _reset(resettable)
    assert before == {p: p.read_bytes() for p in resettable.rglob("*") if p.is_file()}
    assert not (resettable / "reset-backups").exists()


def test_an_example_line_after_a_nested_list_in_a_register_is_found(resettable):
    cfg = resettable / "site-config.yaml"
    text = read(cfg)
    text = text.replace("    file: inventory.csv\n    example: rows\n",
                        "    file: inventory.csv\n    required:\n      - Name\n      - Owner\n    example: rows\n")
    text = text.replace("    status_column: Implementation status\n    example:",
                        "    status_column: Implementation status\n    required:\n    - Control\n    example:")
    assert text.count("required:") == 2
    cfg.write_text(text, encoding="utf-8")
    _reset(resettable)
    after = read(cfg)
    assert "example:" not in after and after.count("required:") == 2
    by = {r["id"]: r for r in yaml.safe_load(after)["registers"]}
    assert by["systems"]["required"] == ["Name", "Owner"] and by["soa"]["required"] == ["Control"]


def _snapshot(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("value", ['"yes"', "disabled", '"no"', '"true"', "1"])
def test_an_action_that_is_not_true_or_false_is_off_and_reported(resettable, value):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace("rebuild: true\n  reset: true\n", f"rebuild: {value}\n  reset: {value}\n"), encoding="utf-8")
    m = load_manifest(cfg)
    assert not m.action("reset") and not m.action("rebuild")
    assert "manifest: action 'reset' must be true or false; treated as off" in m.problems
    assert "manifest: action 'rebuild' must be true or false; treated as off" in m.problems


def test_a_reset_the_settings_switch_on_in_words_is_refused(resettable):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace("  reset: true\n", '  reset: "yes"\n', 1), encoding="utf-8")
    before = _snapshot(resettable)
    with pytest.raises(ResetRefused, match="switched off"):
        _reset(resettable)
    assert _snapshot(resettable) == before


def test_an_example_entry_or_organisation_switch_that_is_not_a_boolean_is_ignored(resettable):
    cfg = resettable / "site-config.yaml"
    text = read(cfg).replace("    example: true\n", '    example: "false"\n')
    text = text.replace("reset:\n  organisation: true\n", 'reset:\n  organisation: "true"\n')
    cfg.write_text(text, encoding="utf-8")
    m = load_manifest(cfg)
    assert not any(e.example for e in m.entries) and m.reset_organisation is False
    assert "manifest: entry 'decision-example-v1' has an example setting that is not true or false; ignored" in m.problems
    assert "manifest: reset.organisation must be true or false; treated as off" in m.problems
    plan = plan_reset(m)
    assert plan.delete == {} and plan.organisation == {}


def test_actions_or_reset_blocks_that_are_not_mappings_count_as_absent(resettable):
    cfg = resettable / "site-config.yaml"
    block = ("reset:\n  organisation: true\n  prompts:\n    name: \"[Your company's legal name]\"\n"
             "    short_name: \"[Your company's everyday name]\"\n")
    text = read(cfg).replace("actions:\n  rebuild: true\n  reset: true\n  edit: true\n", "actions: [rebuild, reset]\n")
    cfg.write_text(text.replace(block, "reset: [organisation]\n"), encoding="utf-8")
    m = load_manifest(cfg)
    assert m.actions == {} and not m.action("reset") and m.reset_organisation is False and m.reset_prompts == {}
    assert "manifest: 'actions' is not a set of named settings; every action is off" in m.problems
    assert "manifest: 'reset' is not a set of named settings; the reset's settings are ignored" in m.problems


def _changed(report):
    return [w for w in report.warnings if "content changed" in w]


def test_new_organisation_names_are_not_a_content_change_but_a_real_edit_is(resettable):
    from build import run_build
    cfg = resettable / "site-config.yaml"
    run_build(config=cfg, all=True, today=TODAY)
    cfg.write_text(read(cfg).replace("name: Example Company Ltd", "name: Sample Company Ltd"), encoding="utf-8")
    assert _changed(run_build(config=cfg, today=TODAY)) == []
    p = resettable / "content/aims/plain.md"
    p.write_text(read(p) + "\nA real edit.\n", encoding="utf-8")
    assert _changed(run_build(config=cfg, today=TODAY)) == ["content/aims/plain.md: content changed but Last edited still 1 October 2026"]


def test_putting_a_reset_back_from_its_copy_gives_no_false_change_warnings(resettable):
    import shutil
    from build import run_build
    cfg = resettable / "site-config.yaml"
    run_build(config=cfg, all=True, today=TODAY)
    res = _reset(resettable)
    for p in res.backup.rglob("*"):
        if p.is_file() and p.name != "README.txt":
            dest = resettable / p.relative_to(res.backup)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
    assert "Sam Carter" in read(cfg)
    assert _changed(run_build(config=cfg, today=TODAY)) == []


def test_a_state_file_from_before_the_organisation_was_recorded_loads(resettable):
    import json
    from aimsite.state import STATE_FILE, load_state
    from build import run_build
    cfg = resettable / "site-config.yaml"
    run_build(config=cfg, all=True, today=TODAY)
    path = resettable / ".build" / STATE_FILE
    old = json.loads(read(path))
    assert isinstance(old.pop("org"), str)
    path.write_text(json.dumps(old), encoding="utf-8")
    assert load_state(path)["org"] is None and load_state(path)["bodies"] == old["bodies"]
    assert _changed(run_build(config=cfg, today=TODAY)) == []
    assert isinstance(json.loads(read(path))["org"], str)


class _Terminal:
    def isatty(self):
        return True


def _never_asked(prompt=""):
    raise AssertionError("the name was asked for")


@pytest.mark.parametrize("change, message", [
    (lambda root: (root / "site-config.yaml").write_text(read(root / "site-config.yaml").replace("  reset: true\n", "  reset: false\n", 1),
                                                         encoding="utf-8"), "switched off"),
    (lambda root: (root / "content/aims/plain.md").write_text("# T\n\nstray <!-- /example -->\n", encoding="utf-8"),
     "cannot run until these are fixed"),
])
def test_the_command_refuses_before_asking_for_the_name(capsys, monkeypatch, resettable, change, message):
    from build import main
    change(resettable)
    monkeypatch.setattr("sys.stdin", _Terminal())
    monkeypatch.setattr("builtins.input", _never_asked)
    before = _snapshot(resettable)
    assert main(["--config", str(resettable / "site-config.yaml"), "--reset"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("Reset refused: ") and message in out and "Warning." not in out
    assert _snapshot(resettable) == before


def test_the_command_refuses_an_empty_plan_before_asking(capsys, monkeypatch, resettable):
    from build import main
    cfg = ["--config", str(resettable / "site-config.yaml")]
    assert main(cfg + ["--reset", "--confirm", "Example Co AIMS"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("sys.stdin", _Terminal())
    monkeypatch.setattr("builtins.input", _never_asked)
    assert main(cfg + ["--reset"]) == 1
    assert "Reset refused: Nothing on this site is marked" in capsys.readouterr().out


def test_the_command_shows_the_plan_and_the_warning_before_asking(capsys, monkeypatch, resettable):
    from aimsite.reset import RESET_WARNING
    from build import main
    shown = []

    def ask(prompt=""):
        shown.append(capsys.readouterr().out)
        return "not the name"

    monkeypatch.setattr("sys.stdin", _Terminal())
    monkeypatch.setattr("builtins.input", ask)
    before = _snapshot(resettable)
    assert main(["--config", str(resettable / "site-config.yaml"), "--reset"]) == 1
    assert len(shown) == 1
    out = shown[0]
    assert "content/aims/decision-records/example-v1.md" in out and "1 register emptied (2 rows)" in out
    assert RESET_WARNING in out and "reset-backups/" in out
    assert out.index("example-v1.md") < out.index(RESET_WARNING)
    assert "does not match" in capsys.readouterr().out and _snapshot(resettable) == before


@pytest.mark.parametrize("extra", [["--out", "elsewhere"], ["--handover"], ["--base-url", "/aims/"]])
def test_the_command_reset_does_not_combine_with_build_options(capsys, resettable, extra):
    from build import main
    before = _snapshot(resettable)
    assert main(["--config", str(resettable / "site-config.yaml"), "--reset", "--confirm", "Example Co AIMS"] + extra) == 1
    assert capsys.readouterr().out == "--reset cannot be used with --out, --handover or --base-url\n"
    assert _snapshot(resettable) == before


def test_an_example_entry_whose_file_is_already_gone_is_still_removed(resettable):
    (resettable / "content/aims/decision-records/example-v1.md").unlink()
    m = load_manifest(resettable / "site-config.yaml")
    plan = plan_reset(m)
    assert plan.delete == {"decision-example-v1": "content/aims/decision-records/example-v1.md"}
    assert plan.summary()["documents_removed"] == 1
    _reset(resettable)
    ids = [e["id"] for e in yaml.safe_load(read(resettable / "site-config.yaml"))["entries"]]
    assert "decision-example-v1" not in ids and ids == ["aims-index", "policy", "plain", "crlf", "bare", "remote", "event-log"]
