"""Workspaces (separate sets of accounts, brand, reels, posts and training), proxies, browser profiles, multi-run."""
import json, os, shutil, time
from urllib.parse import quote, urlsplit

import requests

import hub
from .common import text

try:  # engine/secrets.py (DPAPI); it shadows the standard library's secrets on purpose
    import vault as dpapi
    dpapi.lock
except (ImportError, AttributeError):
    dpapi = None

TRASH = os.path.join(hub.DATA, "trash")
PROFILE_META = "cliprione-profile.json"
COPY_ON_REQUEST = {"settings": ["settings", "styles"], "training": ["training", "playbook"]}


def browsers_dir(wid=None):
    """Grow opens each account's Chrome from data/browsers/<workspace>/<profile>; profiles are listed per workspace."""
    return os.path.join(hub.DATA, "browsers", wid or hub.workspace_id())


# ---------- workspaces ----------

def workspaces():
    ws = hub.GLOBAL.get("workspaces") or []
    if not ws:  # first start: the one workspace everything lives in until the user makes more
        ws = hub.GLOBAL.set("workspaces", [{"id": "main", "name": "Main", "proxy": None, "browser_profile": None, "autopilot": True}])
    return ws


def find_workspace(key):
    key = text(key, "workspace", 60, required=True)
    for w in workspaces():
        if w["id"] == key or w.get("name", "").lower() == key.lower():
            return w
    names = ", ".join(w.get("name") or w["id"] for w in workspaces())
    raise hub.HttpError(404, f'No workspace called "{key}". Workspaces: {names}.')


def _patch_workspace(wid, **changes):
    def fn(ws):
        return [{**w, **changes} if w["id"] == wid else w for w in ws or []]
    hub.GLOBAL.update("workspaces", fn)
    return find_workspace(wid)


def _counts(wid):
    s = hub.store(wid)
    return {k: len(s.get(k, [])) for k in ("accounts", "reels", "posts")}


def list_workspaces(args=None):
    active = hub.workspace_id()
    out = [{**w, "active": w["id"] == active, "counts": _counts(w["id"])} for w in workspaces()]
    return {"active": active, "multi_run": bool(hub.GLOBAL.get("multi_run", False)), "workspaces": out}


def use_workspace(args):
    w = find_workspace(args.get("id") or args.get("workspace") or args.get("name") or args.get("profile"))
    if w["id"] != hub.workspace_id():
        hub.GLOBAL.set("active", w["id"])
        hub.emit(f"Switched to workspace {w['name']}", "info", "Cliprione")
    return {"active": w["id"], "name": w["name"]}


def _unique_name(name, skip=None):
    if any(w.get("name", "").lower() == name.lower() and w["id"] != skip for w in workspaces()):
        raise hub.HttpError(409, f'A workspace is already called "{name}"; pick another name')


def create_workspace(args):
    name = text(args.get("name"), "name", 40, required=True)
    _unique_name(name)
    copy = args.get("copy") or []
    if isinstance(copy, str):
        copy = [copy]
    bad = [c for c in copy if c not in ("settings", "training", "autopilot")]
    if bad:
        raise hub.HttpError(400, f"copy can hold settings, training and autopilot, not {', '.join(map(str, bad))}")
    on_disk = [d for root in ("workspaces", "browsers") if os.path.isdir(os.path.join(hub.DATA, root))
               for d in os.listdir(os.path.join(hub.DATA, root))]  # data/browsers/shots is Grow's screenshot folder
    taken = {w["id"] for w in workspaces()} | set(on_disk)
    wid, n = hub.slug(name), 2
    while wid in taken:
        wid, n = f"{hub.slug(name)}-{n}", n + 1
    current = find_workspace(hub.workspace_id())
    src, dst = hub.store(current["id"]), hub.store(wid)
    for what in copy:  # accounts, reels and posts are never copied: a workspace is its own set
        for key in COPY_ON_REQUEST.get(what, []):
            v = src.get(key)
            if v is not None:
                dst.set(key, v)
    rec = {"id": wid, "name": name, "proxy": None, "browser_profile": None,
           "autopilot": bool(current.get("autopilot", True)) if "autopilot" in copy else False}
    hub.GLOBAL.update("workspaces", lambda ws: (ws or []) + [rec])
    hub.emit(f"Made workspace {name}" + (f" with {', '.join(copy)} from {current['name']}" if copy else ""), "info", "Cliprione")
    return rec


def rename_workspace(args):
    w = find_workspace(args.get("id") or args.get("workspace"))
    name = text(args.get("name"), "name", 40, required=True)
    _unique_name(name, skip=w["id"])
    hub.emit(f"Renamed workspace {w['name']} to {name}", "info", "Cliprione")
    return _patch_workspace(w["id"], name=name)


def delete_workspace(args):
    w = find_workspace(args.get("id") or args.get("workspace"))
    ws = workspaces()
    if len(ws) < 2:
        raise hub.HttpError(400, "This is the only workspace. Make another one before deleting this one.")
    if args.get("confirm") is not True:
        raise hub.HttpError(400, f"Deleting {w['name']} takes its accounts, reels, posts and training out of Cliprione. "
                                 "Ask the user, then call again with confirm: true.")
    moved, stamp = None, time.strftime('%Y%m%d-%H%M%S')
    for root in ("workspaces", "browsers"):  # into the data folder's trash, so a mistake can be undone by hand
        folder = os.path.join(hub.DATA, root, w["id"])
        if os.path.isdir(folder):
            os.makedirs(os.path.join(TRASH, root), exist_ok=True)
            dst = os.path.join(TRASH, root, f"{w['id']}-{stamp}")
            shutil.move(folder, dst)
            moved = moved or dst
    hub.GLOBAL.update("workspaces", lambda xs: [x for x in xs or [] if x["id"] != w["id"]])
    if hub.workspace_id() == w["id"]:
        hub.GLOBAL.set("active", workspaces()[0]["id"])
    hub.emit(f"Deleted workspace {w['name']}" + (f"; its files are in {moved}" if moved else ""), "warn", "Cliprione")
    return {"deleted": w["id"], "moved_to": moved, "active": hub.workspace_id()}


def set_workspace_links(args):
    """Proxy, browser profile and the autopilot choice of one workspace."""
    w = find_workspace(args.get("id") or args.get("workspace"))
    changes = {}
    if "proxy" in args:
        pid = args["proxy"] or None
        if pid and not any(p["id"] == pid for p in proxies()):
            raise hub.HttpError(404, f"No proxy {pid}; add it under Proxies first")
        changes["proxy"] = pid
    if "browser_profile" in args:
        b = args["browser_profile"] or None
        if b and not os.path.isdir(os.path.join(browsers_dir(w["id"]), b)):
            raise hub.HttpError(404, f"No browser profile {b}; make or import it first")
        changes["browser_profile"] = b
    if "autopilot" in args:
        changes["autopilot"] = bool(args["autopilot"])
    if not changes:
        raise hub.HttpError(400, "Nothing to change: send proxy, browser_profile or autopilot")
    return _patch_workspace(w["id"], **changes)


def set_multi_run(args):
    on = args.get("on")
    if not isinstance(on, bool):
        raise hub.HttpError(400, "on must be true or false")
    hub.GLOBAL.set("multi_run", on)
    hub.emit("Autopilot will run every workspace in turn" if on else "Autopilot runs only the open workspace", "info", "Cliprione")
    return {"multi_run": on}


# ---------- proxies ----------

def proxies():
    return hub.GLOBAL.get("proxies", [])


def _proxy(pid):
    for p in proxies():
        if p["id"] == pid:
            return p
    raise hub.HttpError(404, f"No proxy {pid}")


def proxy_url(p):
    """The full address with the password, for requests and browsers. Only ever kept in memory."""
    if not p.get("username"):
        return p["url"]
    pw = dpapi.unlock(p["password_enc"]) if p.get("password_enc") and dpapi else ""
    u = urlsplit(p["url"])
    auth = quote(p["username"], safe="") + (":" + quote(pw, safe="") if pw else "")
    return f"{u.scheme}://{auth}@{u.hostname}:{u.port}"


def _public(p):
    used = [w["name"] for w in workspaces() if w.get("proxy") == p["id"]]
    return {k: v for k, v in p.items() if k != "password_enc"} | {"has_password": bool(p.get("password_enc")), "used_by": used}


def list_proxies(args=None):
    return [_public(p) for p in proxies()]


def save_proxy(args):
    name = text(args.get("name"), "name", 40, required=True)
    raw = text(args.get("url"), "address", 300, required=True)
    if "://" not in raw:
        raw = "http://" + raw
    u = urlsplit(raw)
    if u.scheme not in ("http", "https", "socks5", "socks5h", "socks4"):
        raise hub.HttpError(400, "The address must start with http://, https:// or socks5://")
    try:
        port = u.port
    except ValueError:
        port = None
    if not u.hostname or not port:
        raise hub.HttpError(400, "Write the address as host:port, for example http://203.0.113.7:8080")
    if u.scheme.startswith("socks"):
        try:
            import socks  # noqa: F401  requests needs PySocks for SOCKS
        except ImportError:
            raise hub.HttpError(400, "SOCKS proxies need the PySocks package, which is not installed. Use an http:// proxy.")
    username = text(args.get("username") or (u.username or ""), "username", 120)
    password = args.get("password") if isinstance(args.get("password"), str) else (u.password or "")
    pid = args.get("id")
    old = _proxy(pid) if pid else {}
    rec = {"id": pid or hub.new_id("proxy"), "name": name, "url": f"{u.scheme}://{u.hostname}:{port}", "username": username}
    if password:
        if not dpapi:
            raise hub.HttpError(500, "Windows encryption is not available, so the password cannot be stored safely")
        rec["password_enc"] = dpapi.lock(password)
    elif old.get("password_enc") and username and username == old.get("username"):
        rec["password_enc"] = old["password_enc"]  # editing the name or address keeps the saved password
    if old.get("last_test") and old.get("url") == rec["url"]:
        rec["last_test"] = old["last_test"]
    hub.GLOBAL.update("proxies", lambda ps: [rec if p["id"] == rec["id"] else p for p in ps or []] if pid else (ps or []) + [rec])
    hub.emit(f"Saved proxy {name}", "info", "Cliprione")
    return _public(rec)


def delete_proxy(args):
    p = _proxy(args.get("id"))
    hub.GLOBAL.update("proxies", lambda ps: [x for x in ps or [] if x["id"] != p["id"]])
    hub.GLOBAL.update("workspaces", lambda ws: [{**w, "proxy": None} if w.get("proxy") == p["id"] else w for w in ws or []])
    hub.emit(f"Removed proxy {p['name']}", "info", "Cliprione")
    return {"deleted": p["id"]}


IP_SITES = ("https://api.ipify.org?format=json", "https://checkip.amazonaws.com")


def test_proxy(args):
    p = _proxy(args.get("id"))
    full = proxy_url(p)
    t0, result = time.time(), None
    for site in IP_SITES:
        try:
            r = requests.get(site, proxies={"http": full, "https": full}, timeout=15)
            r.raise_for_status()
            ip = r.json()["ip"] if site.endswith("json") else r.text.strip()
            result = {"ok": True, "ip": ip, "ms": int((time.time() - t0) * 1000), "at": int(time.time())}
            break
        except requests.exceptions.ProxyError:
            result = {"ok": False, "error": "The proxy refused the connection or asked for a login. Check the address, username and password."}
            break
        except requests.exceptions.ConnectTimeout:
            result = {"ok": False, "error": "The proxy did not answer in 15 seconds. Check the address and that it is online."}
            break
        except (requests.RequestException, ValueError, KeyError) as e:
            result = {"ok": False, "error": f"Could not reach an IP check site through the proxy ({type(e).__name__})."}
    result["at"] = int(time.time())
    hub.GLOBAL.update("proxies", lambda ps: [{**x, "last_test": result} if x["id"] == p["id"] else x for x in ps or []])
    if result["ok"]:
        hub.emit(f"Proxy {p['name']} works: the web sees {result['ip']}", "ok", "Cliprione")
    else:
        hub.emit(f"Proxy {p['name']} failed: {result['error']}", "error", "Cliprione")
    return result


# ---------- browser profiles (Chrome user-data folders Playwright opens) ----------

def _meta(folder):
    try:
        return json.load(open(os.path.join(folder, PROFILE_META), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def list_browser_profiles(args=None):
    root = browsers_dir()
    if not os.path.isdir(root):
        return []
    accounts = hub.store().get("accounts", [])
    out = []
    for name in sorted(os.listdir(root)):
        folder = os.path.join(root, name)
        if not os.path.isdir(folder):
            continue
        out.append({"name": name, "path": folder, "modified": int(os.path.getmtime(folder)), **_meta(folder),
                    "workspaces": [w["name"] for w in workspaces() if w.get("browser_profile") == name],
                    "accounts": [a.get("handle") or a.get("id") for a in accounts
                                 if hub.slug(a.get("browser_profile") or a.get("handle") or a.get("id") or "") == name]})
    return out


def _profile_name(name):
    name = hub.slug(text(name, "name", 40, required=True))
    if os.path.exists(os.path.join(browsers_dir(), name)):
        raise hub.HttpError(409, f"A browser profile called {name} already exists; pick another name")
    return name


def create_browser_profile(args):
    name = _profile_name(args.get("name"))
    folder = os.path.join(browsers_dir(), name)
    os.makedirs(folder)
    json.dump({"created": int(time.time()), "kind": "new"}, open(os.path.join(folder, PROFILE_META), "w", encoding="utf-8"))
    hub.emit(f"Made browser profile {name}", "info", "Cliprione")
    return {"name": name, "path": folder}


SKIP_DIRS = {"Cache", "Code Cache", "GPUCache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache", "GrShaderCache",
             "ShaderCache", "Service Worker", "Crashpad", "optimization_guide_model_store", "blob_storage", "File System"}


def import_browser_profile(path, name):
    """Copy a Chrome profile folder the user picked in a file dialog. Only the window calls this, never the AI:
    the user's own Chrome data is copied only when they choose it themselves."""
    src = os.path.realpath(text(path, "folder", 500, required=True))
    if os.path.isfile(src):  # the dialog picks a file: the Preferences file inside the profile
        src = os.path.dirname(src)
    if not os.path.isfile(os.path.join(src, "Preferences")):
        raise hub.HttpError(400, "That folder is not a Chrome profile (no Preferences file in it). Pick the Preferences "
                                 r"file inside a profile, for example ...\Google\Chrome\User Data\Default\Preferences")
    if os.path.realpath(hub.DATA) in src:
        raise hub.HttpError(400, "That profile is already inside Cliprione's data folder")
    name = _profile_name(name or os.path.basename(src))
    total = 0
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        total += sum(os.path.getsize(os.path.join(root, f)) for f in files if os.path.exists(os.path.join(root, f)))
    if total > 3e9:
        raise hub.HttpError(400, f"That profile is {total / 1e9:.1f} GB without its caches; clear Chrome's history and try again")
    folder = os.path.join(browsers_dir(), name)
    skipped = []

    def copy(a, b):
        try:
            shutil.copy2(a, b)
        except OSError:  # files Chrome holds open while it runs
            skipped.append(os.path.relpath(a, src))
    # Playwright opens a user-data folder; the profile goes in as its Default, next to Local State (the cookie key)
    shutil.copytree(src, os.path.join(folder, "Default"), ignore=shutil.ignore_patterns(*SKIP_DIRS), copy_function=copy)
    local_state = os.path.join(os.path.dirname(src), "Local State")
    if os.path.isfile(local_state):
        copy(local_state, os.path.join(folder, "Local State"))
    json.dump({"created": int(time.time()), "kind": "imported", "imported_from": src, "skipped": len(skipped)},
              open(os.path.join(folder, PROFILE_META), "w", encoding="utf-8"))
    hub.emit(f"Imported browser profile {name} from {src}" + (f" ({len(skipped)} locked files skipped: close Chrome and import again to get them)" if skipped else ""),
             "warn" if skipped else "ok", "Cliprione")
    return {"name": name, "path": folder, "mb": round(total / 1e6), "skipped": len(skipped)}


# ---------- routes (the window) and tools (the AI) ----------

hub.route("GET", "/api/system/workspaces")(lambda req: {**list_workspaces(), "proxies": list_proxies(), "browsers": list_browser_profiles()})
hub.route("POST", "/api/system/workspaces")(lambda req: create_workspace(req.body))
hub.route("POST", "/api/system/workspaces/{id}/use")(lambda req: use_workspace({"id": req.params["id"]}))
hub.route("POST", "/api/system/workspaces/{id}/rename")(lambda req: rename_workspace({**req.body, "id": req.params["id"]}))
hub.route("POST", "/api/system/workspaces/{id}/delete")(lambda req: delete_workspace({"id": req.params["id"], "confirm": req.body.get("confirm")}))
hub.route("POST", "/api/system/workspaces/{id}/links")(lambda req: set_workspace_links({**req.body, "id": req.params["id"]}))
hub.route("POST", "/api/system/multi-run")(lambda req: set_multi_run(req.body))
hub.route("POST", "/api/system/proxies")(lambda req: save_proxy(req.body))
hub.route("POST", "/api/system/proxies/{id}/test")(lambda req: test_proxy({"id": req.params["id"]}))
hub.route("POST", "/api/system/proxies/{id}/delete")(lambda req: delete_proxy({"id": req.params["id"]}))
hub.route("POST", "/api/system/browsers")(lambda req: create_browser_profile(req.body))
hub.route("POST", "/api/system/browsers/import")(lambda req: import_browser_profile(req.body.get("path"), req.body.get("name")))

WS = {"type": "string", "description": "workspace id or name"}
hub.tool("list_workspaces", "List the workspaces (separate sets of accounts, brand, reels, posts and training), which one is open, "
         "and whether autopilot runs all of them in turn (multi_run).")(list_workspaces)
for _name in ("use_workspace", "use_profile"):
    hub.tool(_name, "Switch Cliprione to another workspace. Only when the user or the run names one: workspaces never share data.",
             {"workspace": WS}, ["workspace"], writes=True)(use_workspace)
hub.tool("create_workspace", "Make a new, empty workspace. copy may hold settings, training and autopilot to take those from the "
         "open workspace; accounts, reels and posts are never copied.",
         {"name": {"type": "string"}, "copy": {"type": "array", "items": {"type": "string", "enum": ["settings", "training", "autopilot"]}}},
         ["name"], writes=True)(create_workspace)
hub.tool("rename_workspace", "Rename a workspace.", {"workspace": WS, "name": {"type": "string"}}, ["workspace", "name"], writes=True)(rename_workspace)
hub.tool("delete_workspace", "Delete a workspace (its folder goes to the data folder's trash). Ask the user first, then pass "
         "confirm: true. The last workspace cannot be deleted.", {"workspace": WS, "confirm": {"type": "boolean"}},
         ["workspace", "confirm"], writes=True)(delete_workspace)
hub.tool("list_proxies", "List saved proxies (addresses without passwords), their last test and which workspaces use them.")(list_proxies)
hub.tool("test_proxy", "Check a saved proxy: fetches an IP check site through it and reports the IP the web sees.",
         {"id": {"type": "string"}}, ["id"])(test_proxy)
hub.tool("list_browser_profiles", "List Cliprione's own Chrome profiles (in the data folder) and which workspaces and accounts use them.")(list_browser_profiles)
hub.tool("set_workspace_links", "Give a workspace a proxy (id), a browser profile (folder name) and whether autopilot runs it; "
         "null clears one.", {"workspace": WS, "proxy": {"type": ["string", "null"]}, "browser_profile": {"type": ["string", "null"]},
                              "autopilot": {"type": "boolean"}}, ["workspace"], writes=True)(set_workspace_links)
hub.tool("set_multi_run", "Switch multi-run: on means autopilot runs every workspace in turn.", {"on": {"type": "boolean"}}, ["on"], writes=True)(set_multi_run)
