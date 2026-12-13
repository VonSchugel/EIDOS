"""Local-only observatory transport. Simulation advances solely on explicit POSTs."""
import json
import sqlite3
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from .archive import Archive
from .config import default_config, integer, keys, require
from .engine import canonical
from .experiments import run as study, TITLES

ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


class Lab(ThreadingHTTPServer):
    daemon_threads = False
    allow_reuse_address = False

    def __init__(self, archive, port):
        self.guard = threading.Lock()
        self.slots = threading.BoundedSemaphore(8)
        self.archive = archive
        runs = archive.listing()["runs"]
        if runs:
            self.current = runs[0]["run"]
        else:
            cfg = default_config()
            cfg["evolution"]["mode"] = "quality_diversity"
            self.current = archive.new(cfg)
            archive.advance(self.current, 48)
        super().__init__(("127.0.0.1", port), Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def dispatch(self, path, params, body):
        archive = self.archive
        if body is None:
            if path == "/api/archive":
                keys(params, ("code", "offset"))
                code = params.get("code", [None])[0]
                require(code is None or code in TITLES, "Unknown study filter")
                return archive.listing(code, int(params.get("offset", [0])[0]))
            if path == "/api/study":
                keys(params, ("id",), ("id",))
                require(len(params["id"]) == 1, "Choose one stored study")
                return archive.study_by_id(int(params["id"][0]))
            require(path in ("/api/state", "/api/lineage"), "Unknown endpoint")
            keys(params, ("run", "tick"))
            rid = int(params["run"][0]) if "run" in params else self.current
            tick = int(params["tick"][0]) if "tick" in params else None
            if path == "/api/lineage":
                row = archive.get(rid)
                return dict(events=archive.lineage(rid, row["tick"] if tick is None else tick))
            return dict(archive.view(rid, tick), titles=TITLES)
        spec = {"/api/step": ("run", "tick", "count"), "/api/new": ("config",),
                "/api/branch": ("run", "tick", "changes"), "/api/load": ("run",),
                "/api/study": ("code", "seed"), "/api/summary": ("ids",), "/api/stop": ()}
        require(path in spec, "Unknown command")
        keys(body, spec[path], spec[path])
        engine = None
        if path == "/api/step":
            require(body["run"] == self.current and type(body["tick"]) is int,
                    "Run changed in another window. Reload first.")
            engine = archive.advance(self.current, integer(body["count"], "count", 1, 16), body["tick"])
        elif path == "/api/new":
            self.current = archive.new(body["config"])
        elif path == "/api/branch":
            integer(body["tick"], "tick")
            self.current = archive.branch(body["run"], body["tick"], body["changes"])
        elif path == "/api/load":
            archive.get(body["run"])
            self.current = body["run"]
        elif path == "/api/study":
            return archive.study(study(body["code"], body["seed"]))
        elif path == "/api/summary":
            return archive.summarize_studies(body["ids"])
        else:
            threading.Thread(target=self.shutdown, daemon=True).start()
            return {"stopped": True}
        return dict(archive.view(self.current, engine=engine), titles=TITLES)


class Handler(BaseHTTPRequestHandler):
    timeout = 4
    server_version = "EIDOS"

    def log_message(self, fmt, *args):
        pass

    def send(self, data, mime="application/json", status=200):
        raw = data if type(data) is bytes else canonical(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        try:
            port = self.server.server_port
            host = self.headers.get("Host", "")
            # Read bounded bodies before an early rejection. Closing the
            # Windows socket with unread bytes can discard the error response.
            if self.command == "POST":
                size = integer(int(self.headers.get("Content-Length", 0)), "payload", 0, 65536)
                payload = self.rfile.read(size)
            if (host not in (f"127.0.0.1:{port}", f"localhost:{port}") or
                self.headers.get("Origin", "http://" + host) != "http://" + host or
                    self.headers.get("Sec-Fetch-Site") == "cross-site"):
                return self.send(dict(error="Local requests only"), status=403)
            url = urlsplit(self.path)
            if self.command == "GET" and url.path in ASSETS:
                name, mime = ASSETS[url.path]
                return self.send((Path(__file__).parent / "static" / name).read_bytes(), mime)
            body = None
            if self.command == "POST":
                require(self.headers.get_content_type() == "application/json", "JSON required")
                body = json.loads(payload.decode("utf8"))
                require(type(body) is dict, "Expected a JSON object")
            with self.server.guard:
                data = self.server.dispatch(url.path, parse_qs(url.query, max_num_fields=4), body)
            self.send(data)
        except (ValueError, RecursionError, OverflowError) as err:
            self.send({"error": str(err)[:240]}, status=400)
        except sqlite3.Error as err:
            self.send({"error": "Archive error. " + str(err)}, status=409)
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_POST = do_GET


def serve(filename, port=8765, launch=False):
    archive = Archive(filename)
    try:
        with Lab(archive, port) as lab:
            url = f"http://127.0.0.1:{lab.server_port}/"
            print("EIDOS on " + url + "  |  Ctrl+C to stop", flush=True)
            if launch:
                webbrowser.open(url)
            lab.serve_forever(poll_interval=0.15)
    except KeyboardInterrupt:
        pass
    finally:
        archive.close()
