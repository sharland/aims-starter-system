import re
import time
from dataclasses import replace
from datetime import date, datetime

import pytest

from build import run_build

from aimsite.edit import (CHANGE_SLOT, CLASH, DATE_SLOT, MAX_TEXT, EditRefused, ai_prompt, compose, editable, prepare_links, preview, read_source, review_parts, save,
                          split_source, without_header)
from aimsite.header import parse_header
from aimsite.manifest import Entry, load_manifest, validate

from conftest import read


def test_the_edit_settings_are_read(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    assert m.action("edit") is True
    assert m.editor == "Sam Carter"                       # written as "{{org.aims_owner}}"
    assert m.edit_build_command == "python engine/build.py"
    assert m.edit_ai_rules == ["Keep sentences short."]
    assert m.edit_backups_dir == (resettable / "edit-backups").resolve()


def test_edit_is_off_and_empty_when_unstated(mini_root):
    m = load_manifest(mini_root / "aims-site" / "manifest.yaml")
    assert m.action("edit") is False and m.editor == "" and m.edit_ai_rules == []
    assert m.edit_backups_dir == (mini_root / "aims-site" / "edit-backups").resolve()


def test_edit_on_with_no_editor_is_warned(resettable):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace('editor: "{{org.aims_owner}}"', 'editor: ""'), encoding="utf-8")
    assert "manifest: actions.edit is on but edit.editor names nobody" in validate(load_manifest(cfg))


def test_which_documents_are_editable(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    assert editable(m, m.by_id("policy")) and editable(m, m.by_id("bare"))
    assert not editable(m, m.by_id("remote"))                          # lives elsewhere
    assert not editable(m, Entry("x", "X", "G", "content/aims/missing.md"))
    assert not editable(m, Entry("x", "X", "G", "../outside.md"))
    assert not editable(m, Entry("x", "X", "G", "data/inventory.csv"))
    assert not editable(m, Entry("x", "X", "G", "content/aims", scan=True))
    m.exclude = ["content/aims"]
    assert not editable(m, m.by_id("policy"))


def test_split_agrees_with_the_build(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    for e in m.entries:
        if not editable(m, e):
            continue
        src = read_source(m, e.id)
        no_table = any("no standard header table" in w for w in parse_header(src.text, e.source).warnings)
        assert (src.parts is None) == no_table, e.id
        if src.parts:
            p = src.parts
            assert p.head + "".join(p.table) + p.rest == src.text
            assert "Status" in dict(p.rows) and p.title


def test_the_crlf_document_is_read_as_it_is(resettable):
    src = read_source(load_manifest(resettable / "site-config.yaml"), "crlf")
    assert src.bom == "\ufeff" and src.newline == "\r\n" and not src.text.startswith("\ufeff")
    assert dict(src.parts.rows)["Owner"] == r"Pat Doe \| Ops" and src.parts.title == "Line endings"


def test_a_document_with_no_header_has_no_parts(resettable):
    assert read_source(load_manifest(resettable / "site-config.yaml"), "bare").parts is None


@pytest.mark.parametrize("doc_id", ["remote", "nope", "", "../policy"])
def test_read_refuses_what_is_not_editable(resettable, doc_id):
    with pytest.raises(EditRefused):
        read_source(load_manifest(resettable / "site-config.yaml"), doc_id)


@pytest.mark.parametrize("value, kind, date, note", [
    ("Author-reviewed", "Author-reviewed", "", ""),
    ("Author-reviewed; independent review not yet done", "Author-reviewed", "", "independent review not yet done"),
    ("Approved by Morgan Lee, 3 November 2026", "Approved by Morgan Lee", "3 November 2026", ""),
])
def test_review_parts_round_trip(value, kind, date, note):
    got = review_parts(value, "Morgan Lee")
    assert (got["kind"], got["date"], got["note"], got["exact"]) == (kind, date, note, True)


def test_a_review_line_that_fits_no_pattern_is_kept_as_written():
    assert review_parts("Reviewed by the board (see minutes)", "Morgan Lee")["exact"] is False


def test_read_refuses_a_file_over_the_size_limit(resettable):
    (resettable / "content/aims/bare.md").write_bytes(b"# Big\n\n" + b"a" * (MAX_TEXT + 1))
    with pytest.raises(EditRefused):
        read_source(load_manifest(resettable / "site-config.yaml"), "bare")


def test_read_refuses_a_file_that_is_not_utf8(resettable):
    (resettable / "content/aims/bare.md").write_bytes(b"# Bad\n\nbroken \xff\xfe bytes\n")
    with pytest.raises(EditRefused):
        read_source(load_manifest(resettable / "site-config.yaml"), "bare")


T = date(2026, 11, 30)


def src(root, doc_id):
    return read_source(load_manifest(root / "site-config.yaml"), doc_id)


def form(s, **over):
    rows = [[label, value] for label, value in s.parts.rows]
    for label, value in over.pop("rows", {}).items():
        for row in rows:
            if row[0] == label:
                row[1] = value
                break
        else:
            rows.append([label, value])
    change = {"mode": "form", "title": s.parts.title, "rows": rows,
              "body": s.parts.rest.replace("\r\n", "\n"), "approved": None}
    change.update(over)
    return change


def approved(s):
    text = s.text.replace("| **Review** | Author-reviewed |", "| **Review** | Approved by Sam Carter, 1 November 2026 |")
    assert text != s.text
    return replace(s, text=text, parts=split_source(text))


def test_nothing_changed_gives_the_same_text(resettable):
    for doc_id in ("policy", "crlf"):
        s = src(resettable, doc_id)
        assert compose(s, form(s), T) == s.text
    s = src(resettable, "bare")
    assert compose(s, {"mode": "whole", "text": s.text.replace("\r\n", "\n"), "approved": None}, T) == s.text


def test_a_changed_body_sets_last_edited_and_keeps_every_other_row(resettable):
    s = src(resettable, "crlf")
    new = compose(s, form(s, body=s.parts.rest.replace("\r\n", "\n") + "\nOne more line.\n"), T)
    p = split_source(new)
    assert dict(p.rows)["Last edited"] == "30 November 2026"
    assert [l for l in p.table if "Last edited" not in l] == [l for l in s.parts.table if "Last edited" not in l]
    assert "\n" not in new.replace("\r\n", "") and new.endswith("One more line.\r\n") and not new.endswith("\r\n\r\n")


def test_a_changed_header_row_alone_leaves_last_edited(resettable):
    s = src(resettable, "policy")
    new = compose(s, form(s, rows={"Status": "Draft"}), T)
    old_rows, new_rows = dict(s.parts.rows), dict(split_source(new).rows)
    assert new_rows["Status"] == "Draft" and new_rows["Last edited"] == old_rows["Last edited"]
    assert without_header(new) == without_header(s.text)


def test_a_changed_value_has_its_pipes_escaped(resettable):
    s = src(resettable, "policy")
    new = compose(s, form(s, rows={"Owner": "A | B"}), T)
    assert dict(split_source(new).rows)["Owner"] == r"A \| B" and parse_header(new, "x").owner == "A | B"


def test_next_review_is_added_and_removed(resettable):
    s = src(resettable, "policy")
    added = compose(s, form(s, rows={"Next review": "31 May 2027"}), T)
    assert parse_header(added, "x").next_review == date(2027, 5, 31)
    s2 = replace(s, text=added, parts=split_source(added))
    assert "Next review" not in compose(s2, form(s2, rows={"Next review": ""}), T)


def test_a_changed_title_rewrites_only_the_title_line(resettable):
    s = src(resettable, "policy")
    new = compose(s, form(s, title="AI policy, revised"), T)
    assert split_source(new).title == "AI policy, revised" and dict(split_source(new).rows)["Last edited"] == "30 November 2026"


def test_whole_mode_applies_the_same_rules_when_the_header_reads(resettable):
    s = src(resettable, "policy")
    new = compose(s, {"mode": "whole", "text": s.text + "\nAdded.\n", "approved": None}, T)
    assert dict(split_source(new).rows)["Last edited"] == "30 November 2026"


def test_a_document_with_no_header_is_saved_as_typed(resettable):
    s = src(resettable, "bare")
    assert compose(s, {"mode": "whole", "text": "# Bare\n\nNew text.", "approved": None}, T) == "# Bare\n\nNew text.\n"


def test_markers_and_placeholders_come_back_untouched(resettable):
    s = src(resettable, "policy")                # holds <!-- example --> markers and {{org.*}} placeholders
    new = compose(s, form(s, rows={"Status": "Draft"}), T)
    assert new.count("<!-- example") == s.text.count("<!-- example") and new.count("{{org.") == s.text.count("{{org.")


def test_an_approved_document_needs_the_choice(resettable):
    s = approved(src(resettable, "policy"))      # helper: Review row set to "Approved by Sam Carter, 1 November 2026"
    changed = dict(body=s.parts.rest + "\nMore.\n")
    with pytest.raises(EditRefused, match="recorded as approved"):
        compose(s, form(s, **changed), T)
    assert "Approved by Sam Carter, 1 November 2026" in compose(s, form(s, approved="keep", **changed), T)
    assert dict(split_source(compose(s, form(s, approved="author", **changed), T)).rows)["Review"] == "Author-reviewed"
    compose(s, form(s, rows={"Status": "Draft"}), T)                               # header only: no choice needed
    compose(s, form(s, rows={"Review": "Author-reviewed"}, **changed), T)          # the editor changed it themself


@pytest.mark.parametrize("change", [{}, {"mode": "form"}, {"mode": "whole", "text": 3}, {"mode": "whole", "text": "a\0b"},
                                    {"mode": "form", "title": "T", "rows": [["Made up", "x"]], "body": ""}])
def test_a_bad_request_is_refused(resettable, change):
    with pytest.raises(EditRefused, match="not understood"):
        compose(src(resettable, "policy"), change, T)


def test_form_mode_is_refused_for_a_document_with_no_header(resettable):
    with pytest.raises(EditRefused, match="not understood"):
        compose(src(resettable, "bare"), {"mode": "form", "title": "Bare", "rows": [], "body": "x"}, T)


def test_text_over_the_limit_is_refused(resettable):
    with pytest.raises(EditRefused, match="too large"):
        compose(src(resettable, "bare"), {"mode": "whole", "text": "x" * (MAX_TEXT + 1), "approved": None}, T)


def with_text(s, text):
    return replace(s, text=text, parts=split_source(text))


def test_a_trailing_newline_difference_changes_nothing(resettable):
    s = approved(src(resettable, "crlf"))
    body = s.parts.rest.replace("\r\n", "\n")
    for sent in (body + "\n", body.rstrip("\n"), body.rstrip("\n") + "\n\n\n"):
        assert compose(s, form(s, body=sent), T) == s.text
    whole = s.text.replace("\r\n", "\n")
    assert compose(s, {"mode": "whole", "text": whole + "\n\n", "approved": None}, T) == s.text


@pytest.mark.parametrize("ending", ["", "\n\n\n"])
def test_a_header_only_change_leaves_the_end_of_the_file_alone(resettable, ending):
    s0 = src(resettable, "policy")
    s = with_text(s0, s0.text.rstrip("\n") + ending)
    new = compose(s, form(s, rows={"Owner": "Someone Else"}), T)
    assert new.endswith(ending) and new.rstrip("\n").endswith(s.text.rstrip("\n")[-20:])
    assert new[len(new) - len(s.parts.rest):] == s.parts.rest
    assert dict(split_source(new).rows)["Last edited"] == "1 October 2026"


def test_duplicate_labels_are_matched_in_order(resettable):
    s0 = src(resettable, "policy")
    text = s0.text.replace("| **Owner** | {{org.aims_owner}} |\n", "| **Owner** | a |\n| **Owner** | b |\n")
    s = with_text(s0, text)
    assert compose(s, form(s), T) == s.text
    sent = form(s)
    sent["rows"][[r[0] for r in sent["rows"]].index("Owner") + 1][1] = "c"
    new = compose(s, sent, T)
    assert [v for k, v in split_source(new).rows if k == "Owner"] == ["a", "c"]
    sent["rows"].append(["Owner", "d"])
    with pytest.raises(EditRefused, match="not understood"):
        compose(s, sent, T)


def test_a_long_run_of_blank_lines_composes_quickly(resettable):
    s = src(resettable, "bare")
    start = time.perf_counter()
    new = compose(s, {"mode": "whole", "text": "# Big\n\nA\n" + "\n" * 50_000 + "B\n", "approved": None}, T)
    assert time.perf_counter() - start < 2 and new.endswith("B\n")


def test_the_byte_order_mark_counts_towards_the_limit(resettable):
    s = src(resettable, "bare")
    change = {"mode": "whole", "text": "x" * (MAX_TEXT - 1), "approved": None}     # becomes MAX_TEXT bytes with its line break
    assert len(compose(s, change, T).encode("utf-8")) == MAX_TEXT
    with pytest.raises(EditRefused, match="too large"):
        compose(replace(s, bom="﻿"), change, T)


# Saving ---------------------------------------------------------------------------------

cfg_name = "site-config.yaml"
NOW = datetime(2026, 11, 30, 14, 32, 5)


def test_a_save_writes_the_file_a_copy_and_a_page(resettable):
    cfg = resettable / cfg_name
    run_build(config=cfg, all=True, today=T)
    s = src(resettable, "policy")
    res = save(cfg, "policy", s.fingerprint, form(s, body=s.parts.rest + "\nA saved line.\n"), today=T, now=NOW, build=run_build)
    assert res.changed and res.built and res.rel == "content/aims/policy.md"
    assert res.backup == "edit-backups/2026-11-30/143205/content/aims/policy.md"
    assert (resettable / res.backup).read_bytes() == s.raw
    assert "A saved line." in read(resettable / "content/aims/policy.md")
    assert "A saved line." in read(resettable / "site/docs/policy.html")
    assert res.fingerprint == src(resettable, "policy").fingerprint
    assert "copy" in read(resettable / "edit-backups/README.txt").lower()


def test_a_file_changed_underneath_refuses_the_save(resettable):
    s = src(resettable, "policy")
    path = resettable / "content/aims/policy.md"
    path.write_bytes(s.raw + b"\nChanged elsewhere.\n")
    before = path.read_bytes()
    with pytest.raises(EditRefused, match="changed since you opened it") as info:
        save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine"), today=T, now=NOW)
    assert str(info.value) == CLASH
    assert path.read_bytes() == before and not (resettable / "edit-backups").exists()


def test_an_unchanged_save_writes_nothing(resettable):
    s = src(resettable, "policy")
    res = save(resettable / cfg_name, "policy", s.fingerprint, form(s), today=T, now=NOW)
    assert not res.changed and res.backup == "" and not (resettable / "edit-backups").exists()
    assert res.fingerprint == s.fingerprint and res.built is True


def test_two_saves_in_one_second_keep_both_copies(resettable):
    cfg = resettable / cfg_name
    s = src(resettable, "policy")
    a = save(cfg, "policy", s.fingerprint, form(s, body="one\n"), today=T, now=NOW)
    s2 = src(resettable, "policy")
    b = save(cfg, "policy", s2.fingerprint, form(s2, body="two\n"), today=T, now=NOW)
    assert a.backup != b.backup and (resettable / a.backup).is_file() and (resettable / b.backup).is_file()


def test_the_crlf_document_keeps_its_bytes_shape(resettable):
    s = src(resettable, "crlf")
    save(resettable / cfg_name, "crlf", s.fingerprint, form(s, body="New body.\n"), today=T, now=NOW)
    raw = (resettable / "content/aims/crlf.md").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and b"\n" not in raw.replace(b"\r\n", b"")


def test_a_file_held_by_another_program_is_refused_and_left_whole(resettable, monkeypatch):
    s = src(resettable, "policy")
    calls = []

    def held(a, b):
        calls.append(1)
        raise PermissionError("in use")
    monkeypatch.setattr("aimsite.edit.os.replace", held)
    monkeypatch.setattr("aimsite.edit.time.sleep", lambda s: None)
    with pytest.raises(EditRefused, match="could not be written"):
        save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW)
    folder = resettable / "content/aims"
    assert len(calls) > 1 and (folder / "policy.md").read_bytes() == s.raw
    assert not [p.name for p in folder.iterdir() if p.name.startswith(".")]            # no temporary file left


def test_a_failed_rebuild_leaves_the_save_standing(resettable):
    s = src(resettable, "policy")

    def broken(**kw):
        raise RuntimeError("no disk")
    res = save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW, build=broken)
    assert res.changed and not res.built and "no disk" in res.warnings[0] and "mine" in read(resettable / "content/aims/policy.md")


def test_save_is_refused_when_edit_is_off(resettable):
    cfg = resettable / cfg_name
    cfg.write_text(read(cfg).replace("edit: true", "edit: false"), encoding="utf-8")
    with pytest.raises(EditRefused, match="switched off"):
        save(cfg, "policy", "x", {"mode": "whole", "text": "x", "approved": None})


def test_a_refused_change_leaves_no_copy_and_no_file_changed(resettable):
    s = src(resettable, "policy")
    path = resettable / "content/aims/policy.md"
    with pytest.raises(EditRefused, match="not understood"):
        save(resettable / cfg_name, "policy", s.fingerprint, {"mode": "nope"}, today=T, now=NOW)
    assert path.read_bytes() == s.raw and not (resettable / "edit-backups").exists()


def test_a_copy_that_cannot_be_made_stops_the_save(resettable, monkeypatch):
    s = src(resettable, "policy")

    def broken(a, b, *x, **kw):
        raise OSError("disk full")
    monkeypatch.setattr("aimsite.edit.shutil.copyfile", broken, raising=False)
    monkeypatch.setattr("aimsite.edit.shutil.copy2", broken, raising=False)
    with pytest.raises(EditRefused, match="Nothing was changed"):
        save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW)
    assert (resettable / "content/aims/policy.md").read_bytes() == s.raw
    assert not (resettable / "edit-backups").exists()
    assert not [p.name for p in (resettable / "content/aims").iterdir() if p.name.startswith(".")]


@pytest.mark.parametrize("where", ["edit-backups", "edit-backups/2026-11-30"])
def test_a_file_where_a_backup_folder_should_be_refuses_quickly(resettable, where):
    target = resettable / where
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("in the way", encoding="utf-8")
    s = src(resettable, "policy")
    start = time.perf_counter()
    with pytest.raises(EditRefused, match="could not be made"):
        save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW)
    assert time.perf_counter() - start < 5
    assert (resettable / "content/aims/policy.md").read_bytes() == s.raw and target.read_text(encoding="utf-8") == "in the way"
    assert not [p.name for p in (resettable / "content/aims").iterdir() if p.name.startswith(".")]


def test_an_interrupt_after_the_swap_keeps_the_copy(resettable, monkeypatch):
    import os
    real = os.replace
    s = src(resettable, "policy")

    def replace_then_interrupt(a, b):
        real(a, b)
        raise KeyboardInterrupt
    monkeypatch.setattr("aimsite.edit.os.replace", replace_then_interrupt)
    with pytest.raises(KeyboardInterrupt):
        save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW)
    copies = [p for p in (resettable / "edit-backups").rglob("policy.md")]
    assert len(copies) == 1 and copies[0].read_bytes() == s.raw
    assert "mine" in read(resettable / "content/aims/policy.md")


@pytest.mark.parametrize("base", ["\ud800", None, 5, ["x"], b"abc"])
def test_a_base_that_is_not_a_fingerprint_is_a_clash(resettable, base):
    s = src(resettable, "policy")
    with pytest.raises(EditRefused, match="changed since you opened it"):
        save(resettable / cfg_name, "policy", base, form(s, body="mine\n"), today=T, now=NOW)
    assert (resettable / "content/aims/policy.md").read_bytes() == s.raw and not (resettable / "edit-backups").exists()


def test_only_the_documents_own_warnings_are_returned(resettable):
    s = src(resettable, "policy")

    class Report:
        warnings = ["content/aims/policy.md: a thing", "content/aims/other.md: not mine", "site: general"]
    res = save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW,
               build=lambda **kw: Report())
    assert res.built and res.warnings == ["a thing"]


def test_the_preview_is_what_the_build_would_show(resettable):
    cfg = resettable / "site-config.yaml"
    run_build(config=cfg, all=True, today=T)
    m = load_manifest(cfg); prepare_links(m)
    s = read_source(m, "policy")
    got = preview(m, s, form(s), T)
    assert got["changed"] is False and got["approved_choice"] is False and got["title"] == "AI policy"
    assert got["text"] == s.text.replace("\r\n", "\n").replace("\r", "\n")
    moved = preview(m, s, form(s, rows={"Status": "Draft"}), T)
    assert "| **Status** | Draft |" in moved["text"] and "\r" not in moved["text"] and moved["text"] != got["text"]
    page = read(resettable / "site/docs/policy.html")
    first_para = re.search(r"<p>.*?</p>", got["html"], re.S).group(0)
    assert first_para in page and "Example Co" in got["html"] and "{{org." not in got["html"] and "@@S" not in got["html"]


def test_the_preview_lists_this_documents_warnings_only(resettable):
    cfg = resettable / "site-config.yaml"
    m = load_manifest(cfg); prepare_links(m)
    s = read_source(m, "policy")
    got = preview(m, s, form(s, rows={"Next review": "31/05/27"}), T)
    assert got["warnings"] == ["Next review '31/05/27' is not a date written as day month year"]


def test_the_preview_says_when_the_approval_choice_is_needed(resettable):
    cfg = resettable / "site-config.yaml"
    m = load_manifest(cfg); prepare_links(m)
    s = approved(read_source(m, "policy"))
    assert preview(m, s, form(s, body=s.parts.rest + "\nMore.\n"), T)["approved_choice"] is True


@pytest.mark.parametrize("choice", [None, "keep", "author"])
def test_the_approval_choice_stays_offered_once_it_is_made(resettable, choice):
    m = load_manifest(resettable / "site-config.yaml"); prepare_links(m)
    s = approved(read_source(m, "policy"))
    got = preview(m, s, form(s, body=s.parts.rest + "\nMore.\n", approved=choice), T)
    assert got["approved_choice"] is True
    review = dict(split_source(got["text"]).rows)["Review"]
    assert review == ("Author-reviewed" if choice == "author" else "Approved by Sam Carter, 1 November 2026")


def test_labels_are_matched_whatever_their_case(resettable):
    s0 = src(resettable, "policy")
    s = with_text(s0, s0.text.replace("| **Last edited** |", "| **Last Edited** |"))
    new = compose(s, form(s, body=s.parts.rest + "\nMore.\n"), T)
    rows = split_source(new).rows
    assert [k for k, v in rows if k.lower() == "last edited"] == ["Last Edited"]
    assert dict(rows)["Last Edited"] == "30 November 2026"
    sent = form(s0)
    sent["rows"] = [["status", "Draft"] if k == "Status" else [k, v] for k, v in sent["rows"]]
    new = compose(s0, sent, T)
    assert "| **Status** | Draft |" in new and "**status**" not in new and len(split_source(new).rows) == len(s0.parts.rows)


def test_an_approval_written_in_another_case_still_needs_the_choice(resettable):
    s = approved(src(resettable, "policy"))
    s = with_text(s, s.text.replace("| **Review** |", "| **review** |"))
    with pytest.raises(EditRefused, match="recorded as approved"):
        compose(s, form(s, body=s.parts.rest + "\nMore.\n"), T)


def test_an_empty_next_review_row_survives_an_untouched_save(resettable):
    s0 = src(resettable, "policy")
    s = with_text(s0, s0.text.replace("| **Last edited** | 1 October 2026 |\n",
                                      "| **Last edited** | 1 October 2026 |\n| **Next review** |  |\n"))
    assert dict(s.parts.rows)["Next review"] == ""
    assert compose(s, form(s), T) == s.text
    assert "Next review" in compose(s, form(s, rows={"Status": "Draft"}), T)


def test_body_text_is_not_glued_to_a_table_with_no_final_line_break(resettable):
    s0 = src(resettable, "policy")
    head = s0.text[:s0.text.index("| **Last edited** | 1 October 2026 |") + len("| **Last edited** | 1 October 2026 |")]
    s = with_text(s0, head)
    assert s.parts.rest == "" and compose(s, form(s), T) == s.text
    new = compose(s, form(s, body="New text."), T)
    p = split_source(new)
    assert p is not None and dict(p.rows)["Last edited"] == "30 November 2026"
    assert new.endswith("|\nNew text.\n") or new.endswith("|\n\nNew text.\n")
    assert "New text." not in "".join(p.table)


def test_mixed_line_endings_are_flagged(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    assert read_source(m, "policy").mixed is False and read_source(m, "crlf").mixed is False
    (resettable / "content/aims/bare.md").write_bytes(b"# Bare\r\n\r\nOne line.\nAnother.\r\n")
    assert read_source(m, "bare").mixed is True


def test_whole_mode_on_an_approved_document_needs_the_choice(resettable):
    s = approved(src(resettable, "policy"))
    whole = {"mode": "whole", "text": s.text + "\nAdded.\n", "approved": None}
    with pytest.raises(EditRefused, match="recorded as approved"):
        compose(s, whole, T)
    new = compose(s, {**whole, "approved": "author"}, T)
    rows = dict(split_source(new).rows)
    assert rows["Review"] == "Author-reviewed" and rows["Last edited"] == "30 November 2026"


def test_a_body_change_adds_last_edited_when_there_is_none(resettable):
    s0 = src(resettable, "policy")
    s = with_text(s0, s0.text.replace("| **Last edited** | 1 October 2026 |\n", ""))
    assert "Last edited" not in dict(s.parts.rows)
    new = compose(s, form(s, body=s.parts.rest + "\nMore.\n"), T)
    p = split_source(new)
    assert p.rows[-1] == ("Last edited", "30 November 2026") and p.rows[:-1] == s.parts.rows
    assert p.table[-1] == "| **Last edited** | 30 November 2026 |\n"


def test_a_file_that_changes_while_it_is_copied_is_a_clash(resettable, monkeypatch):
    import shutil as real_shutil
    s = src(resettable, "policy")
    path = resettable / "content/aims/policy.md"
    real_copy = real_shutil.copy2

    def copy_then_differ(a, b, *x, **kw):
        out = real_copy(a, b, *x, **kw)
        with open(b, "ab") as f:
            f.write(b"\nWritten by someone else.\n")
        return out
    monkeypatch.setattr("aimsite.edit.shutil.copy2", copy_then_differ)
    with pytest.raises(EditRefused) as info:
        save(resettable / cfg_name, "policy", s.fingerprint, form(s, body="mine\n"), today=T, now=NOW)
    assert str(info.value) == CLASH
    assert path.read_bytes() == s.raw and not (resettable / "edit-backups").exists()


def test_the_ai_instruction(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    text = ai_prompt(m, m.by_id("policy"))
    assert text.splitlines()[0] == "Please edit one document in this folder."
    assert "File: content/aims/policy.md  (AI policy)" in text and f"Change wanted: {CHANGE_SLOT}" in text
    assert "- Keep sentences short." in text and "rebuild the site: python engine/build.py" in text
    assert f"written like {DATE_SLOT}" in text
    filled = ai_prompt(m, m.by_id("policy"), "Fix the typo.", today=T)
    assert "written like 30 November 2026" in filled and "Change wanted: Fix the typo." in filled


def test_ai_rules_given_as_one_string_are_ignored_with_a_problem(resettable):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace('ai_rules: ["Keep sentences short."]', 'ai_rules: "Keep it short."'), encoding="utf-8")
    m = load_manifest(cfg)
    assert m.edit_ai_rules == [] and "manifest: edit.ai_rules must be a list; ignored" in m.problems


def test_the_preview_resolves_links_from_the_site_root(resettable):
    cfg = resettable / "site-config.yaml"
    m = load_manifest(cfg); prepare_links(m)
    s = read_source(m, "policy")
    got = preview(m, s, form(s, body=s.parts.rest + "\nSee the [plain document](plain.md).\n"), T)
    assert 'href="docs/plain.html"' in got["html"]
    assert "../" not in got["html"].split("plain document")[0].rsplit("<a", 1)[-1]
    assert "@@SITE@@" not in got["html"] and "@@SRC@@" not in got["html"]


def test_the_preview_removes_ticket_numbers(resettable):
    cfg = resettable / "site-config.yaml"
    cfg.write_text(read(cfg).replace("  theme: plain\n", "  theme: plain\n  tickets: [TASK]\n", 1), encoding="utf-8")
    m = load_manifest(cfg); prepare_links(m)
    assert m.ticket_prefixes == ["TASK"]
    s = read_source(m, "policy")
    got = preview(m, s, form(s, body=s.parts.rest + "\nA marker line about the review. TASK-123\n"), T)
    assert "TASK-123" not in got["html"] and "marker line about the review" in got["html"]


_PROMPT = """Please edit one document in this folder.

File: content/aims/policy.md  (AI policy)
Change wanted: Fix the typo.

Rules:
- Change only this file unless I ask for more.
- Keep the table directly under the title. If you change the text below it, set its
  "Last edited" row to today's date, written like 30 November 2026.
- Keep sentences short.
- When you have finished, rebuild the site: python engine/build.py
- Tell me what you changed.
"""


def test_the_ai_instruction_in_full(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    assert ai_prompt(m, m.by_id("policy"), "Fix the typo.", today=T) == _PROMPT


def test_the_ai_instruction_without_a_build_command(resettable):
    m = load_manifest(resettable / "site-config.yaml")
    m.edit_build_command = ""
    lines = ai_prompt(m, m.by_id("policy")).splitlines()
    assert not any("rebuild the site" in line for line in lines)
    assert lines[-1] == "- Tell me what you changed."


def test_the_preview_resolves_a_source_link_to_a_file_that_is_not_a_page(resettable):
    cfg = resettable / "site-config.yaml"
    m = load_manifest(cfg); prepare_links(m)
    s = read_source(m, "policy")
    got = preview(m, s, form(s, body=s.parts.rest + "\nThe [inventory](../../data/inventory.csv) is kept as a file.\n"), T)
    assert 'href="../data/inventory.csv"' in got["html"]       # the site sits one folder below the root
    assert "@@SRC@@" not in got["html"]
