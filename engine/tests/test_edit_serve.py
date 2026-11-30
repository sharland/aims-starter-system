import http.client
import json
import time

import pytest

from conftest import read
from test_serve import call, good, running, served  # noqa: F401  (served is a fixture)


def test_source_preview_and_save_for_a_trusted_request(served):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    status, got = call(port, "POST", "/_actions/edit/source", h, '{"doc": "policy"}', host=host)
    assert status == 200 and got["ok"] and got["mode"] == "form" and got["rel"] == "content/aims/policy.md"
    assert got["mixed_endings"] is False
    assert got["statuses"] == ["Draft", "In use", "Superseded", "Not approved"] and ["Status", "In use"] in got["rows"]
    change = {"mode": "form", "title": got["head_title"], "rows": got["rows"], "body": got["body"] + "\nServed save.\n", "approved": None}
    body = json.dumps({"doc": "policy", "base": got["base"], "change": change})
    status, pre = call(port, "POST", "/_actions/edit/preview", h, body, host=host)
    assert status == 200 and pre["ok"] and "Served save." in pre["html"] and pre["changed"] and not pre["stale"]
    assert "Served save." in pre["text"]
    same = json.dumps({"doc": "policy", "base": got["base"], "change": {**change, "body": got["body"]}})
    _, quiet = call(port, "POST", "/_actions/edit/preview", h, same, host=host)
    assert quiet["text"] == got["text"]
    status, saved = call(port, "POST", "/_actions/edit/save", h, body, host=host)
    assert status == 200 and saved["ok"] and saved["changed"] and saved["built"] and saved["href"] == "docs/policy.html"
    assert saved["backup"].startswith("edit-backups/") and "Served save." in read(root / "site/docs/policy.html")
    status, again = call(port, "POST", "/_actions/edit/save", h, body, host=host)          # the old base
    assert status == 200 and not again["ok"] and again["clash"] is True
    status, late = call(port, "POST", "/_actions/edit/preview", h, body, host=host)        # the old base again
    assert status == 200 and late["ok"] and late["stale"] is True


def test_source_and_preview_change_no_file(served):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    _, got = call(port, "POST", "/_actions/edit/source", h, '{"doc": "policy"}', host=host)
    change = {"mode": "form", "title": got["head_title"], "rows": got["rows"], "body": got["body"] + "\nNot saved.\n", "approved": None}
    _, pre = call(port, "POST", "/_actions/edit/preview", h, json.dumps({"doc": "policy", "base": got["base"], "change": change}), host=host)
    assert got["ok"] and pre["ok"] and pre["changed"]
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_a_file_with_mixed_line_endings_is_flagged(served):
    server, port, root = served
    (root / "content/aims/bare.md").write_bytes(b"# Bare\r\n\r\nOne line.\nAnother.\r\n")
    _, got = call(port, "POST", "/_actions/edit/source", good(port, server.token), '{"doc": "bare"}', host=f"localhost:{port}")
    assert got["ok"] and got["mixed_endings"] is True


def test_a_document_with_no_header_is_offered_whole(served):
    server, port, root = served
    _, got = call(port, "POST", "/_actions/edit/source", good(port, server.token), '{"doc": "bare"}', host=f"localhost:{port}")
    assert got["mode"] == "whole" and got["text"].startswith("# ")


@pytest.mark.parametrize("doc", ["remote", "nope", "../policy", 7])
def test_a_document_that_cannot_be_edited_is_refused(served, doc):
    server, port, root = served
    status, got = call(port, "POST", "/_actions/edit/source", good(port, server.token), json.dumps({"doc": doc}), host=f"localhost:{port}")
    assert status == 200 and got == {"ok": False, "message": "That document cannot be edited here."}


@pytest.mark.parametrize("sub", ["source", "preview", "save"])
@pytest.mark.parametrize("change", ["host", "origin", "token", "no_token", "content_type", "cross_site", "lan_client"])
def test_an_untrusted_edit_request_finds_nothing(served, monkeypatch, sub, change):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    # A trusted call first, so the body carries the real base and a bypass would really change a file.
    _, got = call(port, "POST", "/_actions/edit/source", h, '{"doc": "bare"}', host=host)
    body = json.dumps({"doc": "bare", "base": got["base"],
                       "change": {"mode": "whole", "text": got["text"] + "\nBypassed.\n", "approved": None}})
    if change == "no_token":
        del h["X-Site-Token"]
    if change == "cross_site":
        h["Sec-Fetch-Site"] = "cross-site"
    if change == "host":
        host = f"evil.example:{port}"
    if change == "origin":
        h["Origin"] = "http://evil.example.com"
    if change == "token":
        h["X-Site-Token"] = "x" * 43
    if change == "content_type":
        h["Content-Type"] = "text/plain"
    if change == "lan_client":
        monkeypatch.setattr("serve.client_is_local", lambda address: False)
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert call(port, "POST", f"/_actions/edit/{sub}", h, body, host=host)[0] == 404
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_edit_addresses_do_not_exist_when_edit_is_off(served):
    server, port, root = served
    cfg = root / "site-config.yaml"
    cfg.write_text(read(cfg).replace("edit: true", "edit: false"), encoding="utf-8")
    for sub in ("source", "preview", "save"):
        assert call(port, "POST", f"/_actions/edit/{sub}", good(port, server.token), '{"doc": "policy"}', host=f"localhost:{port}")[0] == 404


def test_unknown_edit_addresses_and_get_find_nothing(served):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    assert call(port, "POST", "/_actions/edit", h, "{}", host=host)[0] == 404
    assert call(port, "POST", "/_actions/edit/delete", h, "{}", host=host)[0] == 404
    assert call(port, "GET", "/_actions/edit/source", host=host)[0] == 404


def _declared(port, headers, host, path, length):
    """The status of a POST that declares `length` bytes and sends none, and arrives promptly."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    started = time.monotonic()
    try:
        conn.putrequest("POST", path, skip_host=True)
        conn.putheader("Host", host)
        for k, v in headers.items():
            conn.putheader(k, v)
        conn.putheader("Content-Length", str(length))
        conn.endheaders()
        status = conn.getresponse().status
    finally:
        conn.close()
    assert time.monotonic() - started < 2
    return status


def test_a_large_document_fits_and_an_oversized_body_does_not(served):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    _, got = call(port, "POST", "/_actions/edit/source", h, '{"doc": "bare"}', host=host)
    big = {"doc": "bare", "base": got["base"], "change": {"mode": "whole", "text": "# Bare\n\n" + "word " * 100_000, "approved": None}}
    assert call(port, "POST", "/_actions/edit/save", h, json.dumps(big), host=host)[1]["ok"]
    # A declared length over the limit is refused from the header alone, with no body sent.
    assert _declared(port, h, host, "/_actions/edit/save", 5_000_001) == 400
    assert _declared(port, h, host, "/_actions/rebuild", 10_001) == 400


def test_a_body_that_is_not_utf8_is_refused(served):
    server, port, root = served
    assert call(port, "POST", "/_actions/edit/save", good(port, server.token), b'{"doc": "\xff"}', host=f"localhost:{port}")[0] == 400
