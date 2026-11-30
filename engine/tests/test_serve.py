import contextlib
import http.client
import json
import socket
import threading

import pytest

from build import run_build
import serve
from serve import make_server

from conftest import TODAY, read


@contextlib.contextmanager
def running(config):
    server = make_server(config, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(10)


@pytest.fixture
def served(resettable):
    config = resettable / "site-config.yaml"
    run_build(config=config, all=True, today=TODAY)
    with running(config) as (server, port):
        yield server, port, resettable


def fetch(port, method, path, headers=None, body=None, host=None):
    """(status, response headers, raw body)."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        sent = dict(headers or {})
        if host:
            sent["Host"] = host
        conn.request(method, path, body=body, headers=sent)
        resp = conn.getresponse()
        return resp.status, resp.headers, resp.read()
    finally:
        conn.close()


def call(port, method, path, headers=None, body=None, host=None):
    status, _, raw = fetch(port, method, path, headers, body, host)
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, None


def good(port, token):
    return {"Origin": f"http://localhost:{port}", "X-Site-Token": token, "Content-Type": "application/json"}


def test_static_files_and_status(served):
    server, port, root = served
    assert call(port, "GET", "/index.html")[0] == 200
    status, body = call(port, "GET", "/_actions/status", host=f"localhost:{port}")
    assert status == 200 and body == {"site_name": "Example Co AIMS", "actions": {"rebuild": True, "reset": True, "edit": True}, "token": server.token}


def test_rebuild_and_reset_run_for_a_trusted_request(served):
    server, port, root = served
    h = good(port, server.token)
    status, body = call(port, "POST", "/_actions/rebuild", h, "{}", host=f"localhost:{port}")
    assert status == 200 and body["ok"] and body["message"].startswith("Built ")
    status, body = call(port, "POST", "/_actions/reset", h, '{"confirm": "nope"}', host=f"localhost:{port}")
    assert status == 200 and not body["ok"] and "does not match" in body["message"] and "Sam Carter" in read(root / "site-config.yaml")
    status, body = call(port, "POST", "/_actions/reset", h, '{"confirm": "Example Co AIMS"}', host=f"localhost:{port}")
    assert body["ok"] and body["backup"].startswith("reset-backups/") and "Sam Carter" not in read(root / "site-config.yaml")


def test_the_reset_answer_words_what_was_removed(served):
    server, port, root = served
    status, body = call(port, "POST", "/_actions/reset", good(port, server.token), '{"confirm": "Example Co AIMS"}',
                        host=f"localhost:{port}")
    assert status == 200 and body["ok"]
    assert body["removed"] == ["1 register emptied (2 rows)", "1 register cleared of its answers (3 rows)",
                               "1 document removed", "9 passages in 4 documents", "3 names in the settings"]
    assert body["summary"]["registers"] == 1 and body["summary"]["registers_cleared"] == 1


def test_an_unknown_action_from_a_trusted_request_finds_nothing(served):
    server, port, root = served
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    for name in ("wipe", "Reset", "rebuild.html"):
        status, _ = call(port, "POST", f"/_actions/{name}", good(port, server.token), '{"confirm": "Example Co AIMS"}',
                         host=f"localhost:{port}")
        assert status == 404, name
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("change", ["host", "origin", "no_origin", "token", "no_token", "content_type"])
def test_an_untrusted_post_finds_nothing_and_changes_nothing(served, change):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    if change == "host":
        host = f"evil.example:{port}"
    if change == "origin":
        h["Origin"] = "http://evil.example.com"
    if change == "no_origin":
        del h["Origin"]
    if change == "token":
        h["X-Site-Token"] = "x" * 43
    if change == "no_token":
        del h["X-Site-Token"]
    if change == "content_type":
        h["Content-Type"] = "text/plain"
    assert call(port, "POST", "/_actions/reset", h, '{"confirm": "Example Co AIMS"}', host=host)[0] == 404
    assert "Sam Carter" in read(root / "site-config.yaml") and not (root / "reset-backups").exists()


def test_status_is_hidden_from_another_host_name_and_options_is_not_answered(served):
    server, port, root = served
    assert call(port, "GET", "/_actions/status", host=f"evil.example:{port}")[0] == 404
    assert call(port, "OPTIONS", "/_actions/reset", host=f"localhost:{port}")[0] == 404


def test_a_client_that_is_not_this_computer_gets_only_the_site(served, monkeypatch):
    server, port, root = served
    monkeypatch.setattr("serve.client_is_local", lambda address: False)
    assert call(port, "GET", "/index.html")[0] == 200
    assert call(port, "GET", "/_actions/status", host=f"localhost:{port}")[0] == 404
    assert call(port, "POST", "/_actions/reset", good(port, server.token), '{"confirm": "Example Co AIMS"}', host=f"localhost:{port}")[0] == 404


def test_actions_off_means_a_plain_file_server(mini_root):
    run_build(mini_root, all=True, today=TODAY)
    with running(mini_root / "aims-site" / "manifest.yaml") as (server, port):
        host = f"localhost:{port}"
        assert call(port, "GET", "/index.html")[0] == 200
        assert call(port, "GET", "/_actions/status", host=host)[0] == 404
        assert call(port, "POST", "/_actions/rebuild", good(port, server.token), "{}", host=host)[0] == 404


def test_one_action_at_a_time_and_bad_bodies(served):
    server, port, root = served
    h, host = good(port, server.token), f"localhost:{port}"
    with server.busy:
        status, body = call(port, "POST", "/_actions/rebuild", h, "{}", host=host)
        assert status == 409 and body == {"ok": False, "message": "Another action is running."}
    assert call(port, "POST", "/_actions/reset", h, "not json", host=host)[0] == 400
    assert call(port, "POST", "/_actions/reset", h, '{"confirm": "' + "x" * 20000 + '"}', host=host)[0] == 400
    assert "Sam Carter" in read(root / "site-config.yaml")


def test_lan_binds_all_addresses_and_default_binds_this_computer(resettable):
    for lan, address in ((False, "127.0.0.1"), (True, "0.0.0.0")):
        server = make_server(resettable / "site-config.yaml", port=0, lan=lan)
        assert server.server_address[0] == address
        server.server_close()


@pytest.mark.parametrize("path", ["/../site-config.yaml", "/%2e%2e/site-config.yaml", "/%2E%2E%2Fsite-config.yaml",
                                  "/..%5Csite-config.yaml", "/site/../../site-config.yaml"])
def test_nothing_outside_the_site_folder_is_served(served, path):
    server, port, root = served
    status, _, raw = fetch(port, "GET", path)
    assert status == 404 and b"Sam Carter" not in raw


def test_static_files_are_not_cached_and_no_cross_origin_header_is_sent(served):
    server, port, root = served
    for method, path, headers, body in (("GET", "/index.html", None, None),
                                        ("GET", "/_actions/status", None, None),
                                        ("POST", "/_actions/rebuild", good(port, server.token), "{}")):
        status, response_headers, _ = fetch(port, method, path, headers, body, host=f"localhost:{port}")
        assert status == 200
        assert not [k for k in response_headers if k.lower().startswith("access-control-")]
    assert fetch(port, "GET", "/index.html")[1]["Cache-Control"] == "no-cache"


def test_a_failed_action_is_reported_and_the_server_carries_on(served, monkeypatch):
    server, port, root = served

    def broken(**kw):
        raise RuntimeError("the disk is full\nsecond line")

    monkeypatch.setattr("serve.run_build", broken)
    h, host = good(port, server.token), f"localhost:{port}"
    status, body = call(port, "POST", "/_actions/rebuild", h, "{}", host=host)
    assert status == 200 and body == {"ok": False, "message": "The action failed: the disk is full"}
    assert server.busy.acquire(blocking=False)
    server.busy.release()
    assert call(port, "GET", "/index.html")[0] == 200


@pytest.mark.parametrize("path", ["/./_actions/status", "/%2F_actions/status", "//_actions/status", "/_ACTIONS/status",
                                  "/assets/../_actions/status"])
def test_a_file_under_actions_is_never_served(served, path):
    server, port, root = served
    planted = root / "site" / "_actions" / "status"
    planted.parent.mkdir()
    planted.write_text("planted file", encoding="utf-8")
    for host in (f"localhost:{port}", f"evil.example:{port}"):
        status, _, raw = fetch(port, "GET", path, host=host)
        assert b"planted file" not in raw and status in (200, 404)


def test_a_request_the_browser_marks_as_from_another_site_finds_nothing(served):
    server, port, root = served
    host = f"localhost:{port}"
    assert call(port, "GET", "/_actions/status", {"Sec-Fetch-Site": "cross-site"}, host=host)[0] == 404
    assert call(port, "GET", "/_actions/status", {"Sec-Fetch-Site": "none"}, host=host)[0] == 404
    assert call(port, "GET", "/_actions/status", {"Sec-Fetch-Site": "same-origin"}, host=host)[0] == 200
    h = {**good(port, server.token), "Sec-Fetch-Site": "same-site"}
    assert call(port, "POST", "/_actions/reset", h, '{"confirm": "Example Co AIMS"}', host=host)[0] == 404
    assert "Sam Carter" in read(root / "site-config.yaml")


def test_action_answers_are_never_stored(served):
    server, port, root = served
    host = f"localhost:{port}"
    assert fetch(port, "GET", "/_actions/status", host=host)[1]["Cache-Control"] == "no-store"
    assert fetch(port, "POST", "/_actions/rebuild", good(port, server.token), "{}", host=host)[1]["Cache-Control"] == "no-store"
    assert fetch(port, "GET", "/_actions/status", host=f"evil.example:{port}")[1]["Cache-Control"] == "no-store"
    assert fetch(port, "GET", "/index.html")[1]["Cache-Control"] == "no-cache"


def test_settings_that_cannot_be_loaded_switch_the_buttons_off_and_say_why(served, capsys):
    server, port, root = served
    (root / "site-config.yaml").write_text("organisation: [\n", encoding="utf-8")
    assert call(port, "GET", "/_actions/status", host=f"localhost:{port}")[0] == 404
    assert "could not be loaded, so the buttons are off" in capsys.readouterr().err


def test_a_connection_that_never_finishes_its_request_is_let_go(served, monkeypatch):
    server, port, root = served
    import serve
    assert serve.Handler.timeout == 30
    monkeypatch.setattr(serve.Handler, "timeout", 0.5)
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        sock.sendall(b"GET /index.html HTTP/1.1\r\nHost: localhost\r\n")
        assert sock.recv(1024) == b""          # closed by the server, not by our own timeout


def test_folders_are_not_listed(served):
    server, port, root = served
    assert not (root / "site" / "assets" / "index.html").exists()
    assert call(port, "GET", "/assets/")[0] == 404
    status, _, raw = fetch(port, "GET", "/")
    assert status == 200 and raw == (root / "site" / "index.html").read_bytes()


def test_already_serving_knows_its_own_site(served):
    server, port, root = served
    assert serve.already_serving(port, "Example Co AIMS") and not serve.already_serving(port, "Another site")


@pytest.fixture
def served_actions_off(resettable):
    config = resettable / "site-config.yaml"
    text = config.read_text(encoding="utf-8")
    for name in ("rebuild", "reset", "edit"):
        text = text.replace(f"  {name}: true\n", f"  {name}: false\n", 1)
    config.write_text(text, encoding="utf-8")
    run_build(config=config, all=True, today=TODAY)
    with running(config) as (server, port):
        yield server, port, resettable


def test_a_site_with_every_action_off_is_still_recognised(served_actions_off, monkeypatch):
    server, port, root = served_actions_off
    assert call(port, "GET", "/_actions/status", host=f"localhost:{port}")[0] == 404
    assert serve.already_serving(port, "Example Co AIMS") and not serve.already_serving(port, "Another site")
    opened = []
    monkeypatch.setattr(serve.webbrowser, "open", lambda url: opened.append(url))
    assert serve.main([str(port), "--open", "--config", str(root / "site-config.yaml")]) == 0
    assert opened == [f"http://localhost:{port}/"]


@contextlib.contextmanager
def tiny_server(routes):
    """A local server that answers each path from routes ({path: (status, body bytes)}), else 404."""
    import http.server

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, body = routes.get(self.path, (404, b""))
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield srv.server_address[1]
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(10)


def test_already_serving_is_false_for_another_program_answering_on_the_port():
    page = b"<html><head><title>Something else</title></head></html>"
    with tiny_server({"/index.html": (200, page), "/_actions/status": (200, b"not json")}) as port:
        assert not serve.already_serving(port, "Example Co AIMS")
    with tiny_server({"/_actions/status": (200, b"not json")}) as port:
        assert not serve.already_serving(port, "Example Co AIMS")
    with tiny_server({"/index.html": (200, b"<title>Example &amp; Co: overview</title>")}) as port:
        assert serve.already_serving(port, "Example & Co")
    with tiny_server({"/index.html": (200, b"<title>Example Co AIMS: overview and more</title>")}) as port:
        assert not serve.already_serving(port, "Example Co AIMS")


def test_already_serving_is_false_on_a_free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    assert not serve.already_serving(port, "Example Co AIMS")


def test_open_on_a_port_this_site_already_holds_opens_the_browser_and_stops(served, monkeypatch):
    server, port, root = served
    opened = []
    monkeypatch.setattr(serve.webbrowser, "open", lambda url: opened.append(url))
    assert serve.main([str(port), "--open", "--config", str(root / "site-config.yaml")]) == 0
    assert opened == [f"http://localhost:{port}/"]


def test_open_on_a_port_something_else_holds_says_so(resettable, monkeypatch, capsys):
    run_build(config=resettable / "site-config.yaml", all=True, today=TODAY)
    monkeypatch.setattr("builtins.input", lambda *a: "")
    opened = []
    monkeypatch.setattr(serve.webbrowser, "open", lambda url: opened.append(url))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); s.listen(); port = s.getsockname()[1]
        assert serve.main([str(port), "--open", "--config", str(resettable / "site-config.yaml")]) == 1
    assert "another program" in capsys.readouterr().out
    assert opened == []
