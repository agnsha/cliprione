"""Cliprione's shared core: per-workspace storage, HTTP routes, AI tools, background jobs, the activity feed, schedules.
Every feature module in engine/features/ imports from here and registers itself with the decorators below."""
import json, os, re, threading, time, traceback, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("CLIPRIONE_DATA") or os.path.join(ROOT, "data")  # tests point this at a temp folder
os.makedirs(DATA, exist_ok=True)


# ---------- storage ----------

class Store:
    """One JSON file, read and written whole under a lock. Small and fine for a single user's data."""

    def __init__(self, path):
        self.path, self.lock = path, threading.RLock()

    def _read(self):
        try:
            return json.load(open(self.path, encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}

    def get(self, key, default=None):
        with self.lock:
            v = self._read().get(key)
        return default if v is None else v

    def set(self, key, value):
        return self.update(key, lambda _: value)

    def update(self, key, fn, default=None):
        """fn(old) -> new; returns new. The one way to change data, so two threads never lose each other's write."""
        with self.lock:
            d = self._read()
            d[key] = fn(d.get(key, default))
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = f"{self.path}.{threading.get_ident()}.tmp"
            json.dump(d, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
            return d[key]


GLOBAL = Store(os.path.join(DATA, "global.json"))  # workspaces, AI connections, autopilot: shared by all workspaces
_stores = {}


def workspace_id():
    return GLOBAL.get("active", "main")


def workspace_dir(wid=None):
    d = os.path.join(DATA, "workspaces", wid or workspace_id())
    os.makedirs(d, exist_ok=True)
    return d


def store(wid=None):
    """The open workspace's data: accounts, reels, posts, training, settings."""
    p = os.path.join(workspace_dir(wid), "db.json")
    return _stores.setdefault(p, Store(p))


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def today():
    return time.strftime("%Y-%m-%d")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "x"


# ---------- activity feed ----------

_events, _ev_lock, _ev_seq = [], threading.Lock(), [0]


def emit(text, kind="info", source="Cliprione", **data):
    """One line in the live activity feed (Today page, Connect page) and in the workspace's history."""
    with _ev_lock:
        _ev_seq[0] += 1
        ev = {"id": _ev_seq[0], "at": int(time.time()), "kind": kind, "source": source, "text": text, **data}
        _events.append(ev)
        del _events[:-500]
    store().update("activity", lambda a: ((a or []) + [ev])[-500:])
    return ev


def events_since(eid):
    with _ev_lock:
        return [e for e in _events if e["id"] > eid]


# ---------- HTTP routes ----------

ROUTES = []  # (method, regex, fn)


class Req:
    def __init__(self, body, query, params):
        self.body, self.query, self.params = body, query, params

    def arg(self, k, default=None):
        return self.body.get(k, self.query.get(k, default))


class HttpError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def route(method, path):
    """@route("POST", "/api/reels/{id}/render") -> fn(req) returns a JSON-able value."""
    rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$")

    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


def dispatch(method, path, body, query):
    for m, rx, fn in ROUTES:
        hit = rx.match(path)
        if m == method and hit:
            return fn(Req(body, query, hit.groupdict()))
    raise HttpError(404, f"no route {method} {path}")


# ---------- AI tools (MCP server, in-app chat and the assistant all call these) ----------

TOOLS = {}


def tool(name, description, params=None, required=(), writes=False):
    """@tool("find_clips", "what it does", {"range": {"type": "string"}}) -> fn(args) returns str or JSON-able.
    writes=True marks tools that change data or post; the assistant asks before using them unless Admin is on."""
    def deco(fn):
        TOOLS[name] = {"fn": fn, "description": description, "writes": writes,
                       "schema": {"type": "object", "properties": params or {}, "required": list(required)}}
        return fn
    return deco


def call_tool(name, args, source="AI", quiet=False):
    t = TOOLS.get(name)
    if not t:
        raise HttpError(404, f"no tool {name}")
    try:
        out = t["fn"](args or {})
        if not quiet and (t["writes"] or source == "AI"):  # module-to-module reads stay out of the feed
            emit(_brief(out), kind="tool", source=source, tool=name, args=args)
        return out
    except HttpError as e:
        emit(str(e), kind="error", source=source, tool=name, args=args)
        raise


def _brief(out):
    s = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    return s[:200]


# ---------- background jobs ----------

JOBS = {}  # lane -> {"name", "started", "log": [...], "error"}
_job_lock = threading.Lock()


def start_job(name, fn, *args, lane="main"):
    """Run fn in the background; one job per lane at a time (renders, browser and research don't block each other).
    Returns False when that lane is busy."""
    with _job_lock:
        if JOBS.get(lane, {}).get("name"):
            return False
        JOBS[lane] = {"name": name, "started": int(time.time()), "log": [], "error": None}

    def go():
        try:
            fn(*args)
        except Exception as e:
            JOBS[lane]["error"] = str(e)
            emit(f"{name} failed: {e}", kind="error")
            traceback.print_exc()
        finally:
            JOBS[lane]["name"] = None
    threading.Thread(target=go, daemon=True, name=f"job-{lane}").start()
    return True


def job_log(msg, lane="main"):
    JOBS.setdefault(lane, {"name": None, "log": [], "error": None})["log"].append(time.strftime("%H:%M ") + msg)
    JOBS[lane]["log"] = JOBS[lane]["log"][-80:]
    emit(msg, kind="job", lane=lane)


# ---------- schedules ----------

SCHEDULES = []  # (every_seconds, fn, name)


def every(seconds, name):
    """@every(60, "autopilot") -> fn() runs on that interval in the engine (first run 10 s after start)."""
    def deco(fn):
        SCHEDULES.append([seconds, fn, name, time.time() + 10 - seconds])
        return fn
    return deco


def run_schedules():
    while True:
        time.sleep(5)
        now = time.time()
        for s in SCHEDULES:
            if now - s[3] >= s[0]:
                s[3] = now
                try:
                    s[1]()
                except Exception:
                    traceback.print_exc()
