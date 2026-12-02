"""Cliprione engine. Listens on 127.0.0.1 only; every call needs the token the window starts it with.
    python app.py <port> <token> [--watch-stdin]
Loads every module in engine/features/; each registers its routes, tools and schedules through hub.py."""
import importlib, json, mimetypes, os, pkgutil, sys, threading, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub
import features

LOADED, FAILED = [], {}
for m in pkgutil.iter_modules(features.__path__):
    try:
        importlib.import_module(f"features.{m.name}")
        LOADED.append(m.name)
    except Exception:  # one broken feature never takes the app down; Help shows it
        FAILED[m.name] = traceback.format_exc(limit=3)
        traceback.print_exc()


@hub.route("GET", "/api/boot")
def boot(req):
    return {"workspace": hub.workspace_id(), "workspaces": hub.GLOBAL.get("workspaces", [{"id": "main", "name": "Main"}]),
            "features": LOADED, "failed": FAILED, "jobs": hub.JOBS}


@hub.route("GET", "/api/events")
def events(req):
    return {"events": hub.events_since(int(req.query.get("since", 0))), "jobs": hub.JOBS}


@hub.route("GET", "/api/tools")
def tools(req):
    return [{"name": n, "description": t["description"], "inputSchema": t["schema"], "writes": t["writes"]}
            for n, t in sorted(hub.TOOLS.items())]


@hub.route("POST", "/api/tool/{name}")
def tool_call(req):
    out = hub.call_tool(req.params["name"], req.body.get("args") or {}, req.body.get("source", "AI"))
    return {"result": out}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def head(self, code, ctype, length):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")  # the window is a file:// page; the token guards it
        self.send_header("Access-Control-Allow-Headers", "X-Token, Content-Type")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.end_headers()

    def send(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.head(code, "application/json", len(data))
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "X-Token, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE")
        self.end_headers()

    def handle_any(self, method):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if self.headers.get("X-Token") != TOKEN and q.get("t") != TOKEN:
            return self.send(403, {"error": "token"})
        if u.path == "/media":
            return self.media(q.get("p", ""))
        body = {}
        if method != "GET":
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
        try:
            self.send(200, hub.dispatch(method, u.path, body, q))
        except hub.HttpError as e:
            self.send(e.code, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self.send(500, {"error": str(e)})

    def media(self, p):
        """Files Cliprione made or reads: inside its data folder, the reel kit's output, or a style's example.jpg/example.mp4. Supports Range for video."""
        p = os.path.realpath(p)
        allowed = [os.path.realpath(hub.DATA)] + [os.path.realpath(x) for x in hub.GLOBAL.get("media_roots", [])]
        styles = os.path.realpath(os.path.join(hub.ROOT, "engine", "styles")) + os.sep  # the style previews, read-only
        shown = p.startswith(styles) and os.path.basename(p) in ("example.jpg", "example.mp4")
        if not (shown or any(p.startswith(a + os.sep) for a in allowed)) or not os.path.isfile(p):
            return self.send(404, {"error": "not found"})
        size = os.path.getsize(p)
        ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
        rng = self.headers.get("Range")
        with open(p, "rb") as f:
            if rng and rng.startswith("bytes="):
                a, _, b = rng[6:].partition("-")
                a, b = int(a or 0), min(int(b) if b else size - 1, size - 1)
                f.seek(a)
                data = f.read(b - a + 1)
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return self.wfile.write(data)
            data = f.read()
        self.head(200, ctype, len(data))
        self.wfile.write(data)

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def do_DELETE(self):
        self.handle_any("DELETE")


if __name__ == "__main__":
    port, TOKEN = int(sys.argv[1]), sys.argv[2]
    if len(TOKEN) < 16:
        sys.exit("token too short")
    if "--watch-stdin" in sys.argv:  # started by the window: when it goes, so does the engine
        threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
    # the MCP server (a separate process the AI apps start) finds the running engine here
    json.dump({"port": port, "token": TOKEN, "pid": os.getpid()}, open(os.path.join(hub.DATA, "engine.json"), "w"))
    threading.Thread(target=hub.run_schedules, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"cliprione engine ready on {port} with {len(LOADED)} features", flush=True)
    srv.serve_forever()
