"""Serve the built site from this computer, with the Site maintenance buttons live.

    python serve.py              serve on port 8080, to this computer only
    python serve.py 8091         another port
    python serve.py lan          let other computers on the network read the site too
    python serve.py --config <settings file>
    python serve.py --open       open the site in the browser; if this site is already being
                                 served on that port, only open the browser. Works with the
                                 other options too, in any order (python serve.py 8091 --open)

The buttons run only for a request that comes from this computer, names this computer
as the host, comes from a page this server sent, and carries the token the server made
when it started. Any other request under /_actions/ gets the same answer as a missing
file. Other computers, when allowed in with "lan", get the pages and nothing else.
"""
from __future__ import annotations

import argparse
import functools
import hmac
import html
import http.client
import http.server
import ipaddress
import json
import posixpath
import re
import secrets
import socket
import sys
import threading
import traceback
import webbrowser
from pathlib import Path
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from datetime import date  # noqa: E402

from aimsite.edit import CLASH, EditRefused, prepare_links, preview, read_source, review_parts, save  # noqa: E402
from aimsite.header import STATUSES, date_words  # noqa: E402
from aimsite.manifest import ACTIONS, load_manifest  # noqa: E402
from aimsite.reset import ResetRefused, removal_lines, run_reset  # noqa: E402
from build import find_config, run_build  # noqa: E402

MAX_BODY = 10_000
EDIT_MAX_BODY = 5_000_000


def client_is_local(address: str) -> bool:
    """Whether a client address is this computer's own (a loopback address)."""
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    return (mapped or ip).is_loopback


class Handler(http.server.SimpleHTTPRequestHandler):
    server: "SiteServer"

    # The method that runs each action, by its exact name. A name in ACTIONS with no method
    # here, or any other name, is answered as a missing file.
    RUNS = {"rebuild": "_rebuild", "reset": "_reset"}
    # The edit addresses, by the part of the path after /_actions/edit/.
    EDIT_RUNS = {"source": "_edit_source", "preview": "_edit_preview", "save": "_edit_save"}

    timeout = 30                        # a connection that never finishes its request gives its thread back

    def end_headers(self) -> None:
        # Every answer: pages are checked again each time, so one rebuilt by an action is
        # seen at once; nothing under /_actions/ is kept at all.
        self.send_header("Cache-Control", "no-store" if self._is_action_path() else "no-cache")
        super().end_headers()

    def log_request(self, code="-", size="-") -> None:
        if not self._is_action_path() and str(getattr(code, "value", code)) in ("200", "304"):
            return                          # pages and assets served as asked for are not worth a line each
        super().log_request(code, size)

    # Which requests are trusted -------------------------------------------------------

    def _path(self) -> str:
        return unquote(urlsplit(getattr(self, "path", "") or "").path)    # unset when the request line was bad

    def _route(self) -> str:
        """The decoded path with repeated slashes and "." and ".." parts collapsed, as the
        file mapping would see it."""
        return posixpath.normpath(re.sub(r"/+", "/", "/" + self._path()))

    def _is_action_path(self) -> bool:
        return self._route().lower().startswith("/_actions")

    def _one(self, name: str) -> str | None:
        """The value of a header sent exactly once, else None."""
        values = self.headers.get_all(name) or []
        return values[0] if len(values) == 1 else None

    def _trusted_host(self) -> str | None:
        """The Host header, when the client is this computer and names it with this port."""
        if not client_is_local(self.client_address[0]):
            return None
        fetch_site = self.headers.get_all("Sec-Fetch-Site")
        if fetch_site and (len(fetch_site) != 1 or fetch_site[0].strip().lower() != "same-origin"):
            return None                 # the browser says another site or no page at all sent it
        port = self.server.server_address[1]
        host = self._one("Host")
        if host in (f"localhost:{port}", f"127.0.0.1:{port}", f"[::1]:{port}"):
            return host
        return None

    def _trusted_post(self, host: str) -> bool:
        if self._one("Origin") != "http://" + host:
            return False
        token = self._one("X-Site-Token")
        if token is None or not hmac.compare_digest(token.encode("utf-8", "surrogateescape"),
                                                    self.server.token.encode("utf-8")):
            return False
        kind = self._one("Content-Type") or ""
        return kind.split(";", 1)[0].strip().lower() == "application/json"

    def _manifest(self):
        """The settings as they are now, or None when they cannot be read."""
        try:
            return load_manifest(self.server.config)
        except Exception as exc:  # noqa: BLE001  unreadable settings switch every action off
            reason = next((x.strip() for x in str(exc).splitlines() if x.strip()), type(exc).__name__)
            print(f"The settings at {self.server.config} could not be loaded, so the buttons are off: {reason}",
                  file=sys.stderr, flush=True)
            return None

    # Answers --------------------------------------------------------------------------

    def _not_found(self) -> None:
        self.send_error(404, "File not found")

    def _json(self, status: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self, limit: int = MAX_BODY) -> dict | None:
        """The request body as a JSON object, or None (and the 400 already sent)."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > limit:
            self.close_connection = True
            self._json(400, {"ok": False, "message": "The request was not understood."})
            return None
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._json(400, {"ok": False, "message": "The request was not understood."})
            return None
        return data

    # Methods --------------------------------------------------------------------------

    def send_head(self):
        path = self._path()
        # A backslash, a drive or stream colon, a NUL or a ".." part is never part of a page's
        # address; refusing them outright leaves nothing for the path mapping to get wrong.
        if (self._is_action_path() or any(c in path for c in "\\:\0")
                or ".." in path.split("/")):
            self._not_found()
            return None
        target = Path(self.translate_path(self.path))
        try:
            inside = target.resolve().relative_to(self.server.site_dir)
        except (ValueError, OSError):
            self._not_found()
            return None
        if inside.parts and inside.parts[0].lower() == "_actions":
            self._not_found()
            return None
        return super().send_head()

    def list_directory(self, path):
        self._not_found()               # a folder without an index page is not shown
        return None

    def do_GET(self) -> None:
        if self._is_action_path():
            self._status()
        else:
            super().do_GET()

    def do_HEAD(self) -> None:
        if self._is_action_path():
            self._not_found()
        else:
            super().do_HEAD()

    def do_OPTIONS(self) -> None:
        self._not_found()

    def do_POST(self) -> None:
        host = self._trusted_host()
        route = self._route()
        name = route[len("/_actions/"):] if route.startswith("/_actions/") else ""
        if name.startswith("edit/") and name[len("edit/"):] in self.EDIT_RUNS:
            if host and self._trusted_post(host):
                self._edit(self.EDIT_RUNS[name[len("edit/"):]])
            else:
                self._not_found()
            return
        if not host or name not in ACTIONS or name not in self.RUNS or not self._trusted_post(host):
            self._not_found()
            return
        m = self._manifest()
        if m is None or not m.action(name):
            self._not_found()
            return
        data = self._read_body()
        if data is None:
            return
        confirm = data.get("confirm", "")
        if name == "reset" and not isinstance(confirm, str):
            self._json(400, {"ok": False, "message": "The request was not understood."})
            return
        if not self.server.busy.acquire(blocking=False):
            self._json(409, {"ok": False, "message": "Another action is running."})
            return
        try:
            answer = getattr(self, self.RUNS[name])(m.root, confirm)
        except Exception as exc:  # noqa: BLE001  reported to the page in one line; the server carries on
            traceback.print_exc()
            line = next((x.strip() for x in str(exc).splitlines() if x.strip()), type(exc).__name__)
            answer = {"ok": False, "message": f"The action failed: {line}"}
        finally:
            self.server.busy.release()
        self._json(200, answer)

    def _edit(self, method: str) -> None:
        """Run one of the edit addresses, after the trust checks have passed."""
        m = self._manifest()
        if m is None or not m.action("edit"):
            self._not_found()
            return
        data = self._read_body(EDIT_MAX_BODY)
        if data is None:
            return
        locked = method == "_edit_save"
        if locked and not self.server.busy.acquire(blocking=False):
            self._json(409, {"ok": False, "message": "Another action is running."})
            return
        try:
            answer = getattr(self, method)(m, data)
        except EditRefused as exc:
            answer = {"ok": False, "message": str(exc)}
            if str(exc) == CLASH:
                answer["clash"] = True
        except Exception as exc:  # noqa: BLE001  reported to the page in one line; the server carries on
            traceback.print_exc()
            line = next((x.strip() for x in str(exc).splitlines() if x.strip()), type(exc).__name__)
            answer = {"ok": False, "message": f"The action failed: {line}"}
        finally:
            if locked:
                self.server.busy.release()
        self._json(200, answer)

    def _edit_source(self, m, data: dict) -> dict:
        src = read_source(m, data.get("doc"))
        p = src.parts
        text = src.text.replace("\r\n", "\n").replace("\r", "\n")
        review = next((v for k, v in p.rows if k.lower() == "review"), "") if p else ""
        return {"ok": True, "doc": src.entry.id, "title": src.entry.title, "rel": src.rel,
                "base": src.fingerprint, "mode": "form" if p else "whole", "text": text,
                "mixed_endings": src.mixed,
                "head_title": p.title if p else "",
                "rows": [[k, v] for k, v in p.rows] if p else [],
                "body": p.rest.replace("\r\n", "\n").replace("\r", "\n") if p else "",
                "review": review_parts(review, m.approver), "statuses": list(STATUSES),
                "approver": m.approver, "today": date_words(date.today())}

    def _edit_preview(self, m, data: dict) -> dict:
        src = read_source(m, data.get("doc"))
        base = data.get("base")
        prepare_links(m)
        got = preview(m, src, data.get("change"), date.today())
        return {"ok": True, **got, "stale": base != src.fingerprint}

    def _edit_save(self, m, data: dict) -> dict:
        doc = data.get("doc")
        result = save(self.server.config, doc, data.get("base"), data.get("change"), build=run_build)
        return {"ok": True, "changed": result.changed, "backup": result.backup, "base": result.fingerprint,
                "warnings": list(result.warnings), "built": result.built, "href": f"docs/{doc}.html"}

    def _status(self) -> None:
        host = self._trusted_host()
        m = self._manifest() if host and self._route() == "/_actions/status" else None
        if m is None or not any(m.action(a) for a in ACTIONS):
            self._not_found()
            return
        self._json(200, {"site_name": m.site_name, "actions": {a: m.action(a) for a in ACTIONS},
                         "token": self.server.token})

    def _rebuild(self, root: Path, confirm: str) -> dict:
        report = run_build(config=self.server.config)
        return {"ok": True, "message": f"Built {len(report.rendered)} pages, {len(report.skipped)} unchanged",
                "warnings": list(report.warnings)}

    def _reset(self, root: Path, confirm: str) -> dict:
        try:
            result = run_reset(self.server.config, confirm, build=run_build)
        except ResetRefused as exc:
            return {"ok": False, "message": str(exc)}
        try:
            backup = Path(result.backup).resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            backup = Path(result.backup).as_posix()
        return {"ok": True, "message": "Reset done.", "backup": backup, "summary": result.plan.summary(),
                "removed": removal_lines(result.plan), "warnings": list(result.warnings)}


class SiteServer(http.server.ThreadingHTTPServer):
    config: Path
    site_dir: Path
    token: str
    busy: threading.Lock


def make_server(config: Path, port: int = 8080, lan: bool = False) -> SiteServer:
    config = Path(config).resolve()
    site_dir = load_manifest(config).out_dir.resolve()
    handler = functools.partial(Handler, directory=str(site_dir))
    server = SiteServer(("0.0.0.0" if lan else "127.0.0.1", port), handler)
    server.config = config
    server.site_dir = site_dir
    server.token = secrets.token_urlsafe(32)
    server.busy = threading.Lock()
    return server


def already_serving(port: int, site_name: str) -> bool:
    """Whether a copy of this server is already answering on the port for the site of that name."""
    def ask(path: str) -> bytes | None:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", path, headers={"Host": f"localhost:{port}"})
            resp = conn.getresponse()
            return resp.read(65536) if resp.status == 200 else None
        except (OSError, http.client.HTTPException):
            return None
        finally:
            conn.close()

    body = ask("/_actions/status")
    if body is not None:
        try:
            if json.loads(body.decode("utf-8")).get("site_name") == site_name:
                return True
        except (ValueError, AttributeError):
            pass
    # With every action off the status address is not answered, so the site is known by the
    # title of its overview page instead.
    page = ask("/index.html")
    if page is None:
        return False
    found = re.search(r"<title[^>]*>(.*?)</title>", page.decode("utf-8", "replace"), re.S | re.I)
    # The overview page's title is the site's name followed by ": overview".
    return bool(found) and html.unescape(found.group(1)).strip() in (site_name, f"{site_name}: overview")


def port_is_taken(port: int) -> bool:
    """Whether anything accepts a connection on this computer at the port."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            return True
    except OSError:
        return False


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*", metavar="[port] [lan]", help="a port number, and 'lan' to let other computers in")
    ap.add_argument("--config", default=None, help="the settings file of the site to serve")
    ap.add_argument("--open", action="store_true", dest="open_browser",
                    help="open the site in the browser; do not start a second server if one is already running")
    args = ap.parse_args(argv)
    port, lan = 8080, False
    for word in args.words:
        if word.lower() == "lan":
            lan = True
        elif word.isdigit() and 0 < int(word) < 65536:
            port = int(word)
        else:
            print(f"Not understood: '{word}'. Give a port number and, if wanted, the word lan.")
            return 1
    config = find_config(config=Path(args.config) if args.config else None)
    try:
        m = load_manifest(config)
    except Exception as exc:  # noqa: BLE001  any fault in the settings is reported the same way
        print(f"Serve failed: the settings at {config} could not be loaded ({exc})")
        return 1
    if not m.out_dir.is_dir():
        print(f"There is no built site at {m.out_dir} yet. Run build first.")
        return 1
    url = f"http://localhost:{port}/"
    if args.open_browser:
        # Checked before binding: on Windows this server's socket option lets a second copy
        # bind a port that is already in use, so a failed bind cannot be relied on.
        if already_serving(port, m.site_name):
            print(f"The site is already being served at {url}  Opening it in the browser.", flush=True)
            webbrowser.open(url)
            return 0
        if port_is_taken(port):
            print(f"Port {port} is in use by another program, so the site was not started.", flush=True)
            try:
                input("Press Enter to close this window.")
            except EOFError:
                pass
            return 1
    try:
        server = make_server(config, port=port, lan=lan)
    except OSError as exc:
        print(f"Serve failed: port {port} could not be used ({exc})")
        return 1
    print(f"Serving the site at http://localhost:{server.server_address[1]}/  (press Ctrl+C to stop)", flush=True)
    if lan:
        print("Other computers on the network can read the site. The buttons work only on this one.", flush=True)
    if args.open_browser:
        webbrowser.open(f"http://localhost:{server.server_address[1]}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
