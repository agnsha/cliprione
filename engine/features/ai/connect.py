"""Connect: find the AI apps on this PC and add or remove Cliprione's MCP server in each one's config (backup first)."""
import glob, json, os, re, shutil, subprocess, time, tomllib

import hub
from . import state

# can: what Cliprione can use the app for. chat = the app's own chat gets Cliprione's tools.
APPS = [
    {"id": "claude", "name": "Claude Code", "cli": "claude", "can": ["chat", "assistant", "autopilot"]},
    {"id": "claude_desktop", "name": "Claude Desktop", "cli": None, "can": ["chat"]},
    {"id": "codex", "name": "Codex", "cli": "codex", "can": ["chat", "assistant", "autopilot"]},
    {"id": "cursor", "name": "Cursor", "cli": "cursor-agent", "can": ["chat", "assistant", "autopilot"]},
    {"id": "gemini", "name": "Gemini CLI", "cli": "gemini", "can": ["chat", "assistant", "autopilot"]},
    {"id": "opencode", "name": "OpenCode", "cli": "opencode", "can": ["chat", "assistant", "autopilot"]},
    {"id": "copilot", "name": "Copilot CLI", "cli": "copilot", "can": ["chat", "assistant", "autopilot"]},
]
NAME = "cliprione"


def entry():
    return {"command": "python", "args": [state.MCP_SERVER]}


def config_path(app):
    h = state.home()
    if app == "claude":
        return os.path.join(h, ".claude.json")
    if app == "claude_desktop":
        # the Store (MSIX) build keeps its config in a redirected folder; prefer it when it exists
        pk = glob.glob(os.path.join(state.localappdata(), "Packages", "Claude_*", "LocalCache", "Roaming", "Claude"))
        return os.path.join(pk[0] if pk else os.path.join(state.appdata(), "Claude"), "claude_desktop_config.json")
    return {"codex": os.path.join(h, ".codex", "config.toml"), "cursor": os.path.join(h, ".cursor", "mcp.json"),
            "gemini": os.path.join(h, ".gemini", "settings.json"),
            "opencode": os.path.join(h, ".config", "opencode", "opencode.json"),
            "copilot": os.path.join(h, ".copilot", "mcp-config.json")}[app]


def cli_path(app):
    a = next(x for x in APPS if x["id"] == app)
    p = a["cli"] and state.which(a["cli"])
    if not p and app == "cursor":
        p = state.which("cursor")  # the editor's own command; cursor-agent is the headless one
    return p


def detected(app):
    path = config_path(app)
    return bool(cli_path(app) or os.path.isdir(os.path.dirname(path)))


def read_json(path):
    if not os.path.isfile(path):
        return {}
    try:
        d = json.load(open(path, encoding="utf-8-sig"))
    except ValueError as e:
        raise hub.HttpError(409, f"{path} is not valid JSON ({e}). Fix or move that file, then connect again.")
    if not isinstance(d, dict):
        raise hub.HttpError(409, f"{path} does not hold a JSON object. Fix or move it, then connect again.")
    return d


def write_json(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".cliprione.tmp"
    json.dump(d, open(tmp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def backup(path):
    if not os.path.isfile(path):
        return None
    b = f"{path}.cliprione-{time.strftime('%Y%m%d-%H%M%S')}.bak"
    shutil.copy2(path, b)
    return b


TOML_HEAD = re.compile(r"^\s*\[\s*mcp_servers\s*\.\s*(\"cliprione\"|'cliprione'|cliprione)\s*(\.[^\]]*)?\]\s*$")


def toml_without(text):
    """config.toml minus the [mcp_servers.cliprione] table (and its sub-tables), other lines untouched."""
    out, skip = [], False
    for line in text.splitlines():
        if re.match(r"^\s*\[", line):
            skip = bool(TOML_HEAD.match(line))
        if not skip:
            out.append(line)
    return "\n".join(out).rstrip() + "\n" if out else ""


def is_connected(app):
    path = config_path(app)
    try:
        if app == "codex":
            return os.path.isfile(path) and NAME in (tomllib.load(open(path, "rb")).get("mcp_servers") or {})
        d = read_json(path)
    except (hub.HttpError, tomllib.TOMLDecodeError, OSError):
        return False
    if app == "claude":  # user scope lives at the top; older installs kept servers per project too
        return NAME in (d.get("mcpServers") or {})
    if app == "opencode":
        return NAME in (d.get("mcp") or {})
    return NAME in (d.get("mcpServers") or {})


def apps():
    a = state.ai()
    out = []
    for x in APPS:
        out.append({**x, "detected": detected(x["id"]), "connected": is_connected(x["id"]), "path": config_path(x["id"]),
                    "cli_path": cli_path(x["id"]), "backup": (a["connections"].get(x["id"]) or {}).get("backup")})
    return out


def run_claude_cli(args):
    p = subprocess.run([cli_path("claude"), "mcp", *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return p.returncode, (p.stdout + p.stderr).strip()


def connect(app):
    if app not in {x["id"] for x in APPS}:
        raise hub.HttpError(404, f"no AI app {app}")
    path = config_path(app)
    b = backup(path)
    e = entry()
    # the claude CLI writes the real ~/.claude.json, so it is used only with the real home, never in tests
    if app == "claude" and cli_path("claude") and not state.fake_home():
        run_claude_cli(["remove", "--scope", "user", NAME])
        code, out = run_claude_cli(["add", "--scope", "user", NAME, "--", e["command"], *e["args"]])
        if code:
            raise hub.HttpError(500, f"claude mcp add failed: {out[:300]}. Try again or connect it by hand.")
    elif app == "codex":
        text = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        args = ", ".join(f"'{a}'" for a in e["args"])  # TOML literal strings: Windows paths need no escaping
        text = toml_without(text) + f"\n[mcp_servers.{NAME}]\ncommand = '{e['command']}'\nargs = [{args}]\n"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(text.lstrip("\n"))
        tomllib.load(open(path, "rb"))  # never leave a config Codex can't read
    else:
        d = read_json(path)
        if app == "opencode":
            d.setdefault("$schema", "https://opencode.ai/config.json")
            d.setdefault("mcp", {})[NAME] = {"type": "local", "command": [e["command"], *e["args"]], "enabled": True}
        elif app == "copilot":
            d.setdefault("mcpServers", {})[NAME] = {"type": "local", **e, "tools": ["*"]}
        elif app == "claude":
            d.setdefault("mcpServers", {})[NAME] = {"type": "stdio", **e, "env": {}}
        else:
            d.setdefault("mcpServers", {})[NAME] = e
        write_json(path, d)
    state.update(lambda a: a["connections"].__setitem__(app, {"at": int(time.time()), "path": path, "backup": b}))
    name = next(x["name"] for x in APPS if x["id"] == app)
    hub.emit(f"Connected {name} to Cliprione", kind="ai", source="AI")
    return {"ok": True, "path": path, "backup": b, "note": "Restart the app so it loads Cliprione's tools."}


def remove(app):
    if app not in {x["id"] for x in APPS}:
        raise hub.HttpError(404, f"no AI app {app}")
    path = config_path(app)
    if not is_connected(app):
        return {"ok": True, "path": path, "backup": None}
    b = backup(path)
    if app == "claude" and cli_path("claude") and not state.fake_home():
        code, out = run_claude_cli(["remove", "--scope", "user", NAME])
        if code:
            raise hub.HttpError(500, f"claude mcp remove failed: {out[:300]}")
    elif app == "codex":
        text = toml_without(open(path, encoding="utf-8").read())  # read before "w" empties the file
        open(path, "w", encoding="utf-8").write(text)
    else:
        d = read_json(path)
        (d.get("mcp" if app == "opencode" else "mcpServers") or {}).pop(NAME, None)
        write_json(path, d)
    state.update(lambda a: a["connections"].pop(app, None))
    hub.emit(f"Removed Cliprione from {next(x['name'] for x in APPS if x['id'] == app)}", kind="ai", source="AI")
    return {"ok": True, "path": path, "backup": b}


def status():
    a = state.ai()
    if a["access"] is False:
        return {"ok": False, "warn": True, "label": "AI access off"}
    conn = [x for x in APPS if is_connected(x["id"])]
    ap = a["autopilot"]
    if ap["on"]:
        name = next((x["name"] for x in APPS if x["id"] == ap["app"]), ap["app"])
        return {"ok": True, "label": f"Autopilot on · {name}"}
    if conn:
        return {"ok": True, "label": conn[0]["name"] + (f" +{len(conn) - 1}" if len(conn) > 1 else "") + " connected"}
    if a["chat"].get("key_enc") and a["chat"].get("model"):
        return {"ok": True, "label": "Chat model ready"}
    return {"ok": False, "label": "AI not connected"}


@hub.route("GET", "/api/ai/apps")
def r_apps(req):
    return {"apps": apps(), "access": state.ai()["access"] is not False, "server": state.MCP_SERVER,
            "fake_home": state.fake_home()}


@hub.route("POST", "/api/ai/apps/{app}/connect")
def r_connect(req):
    return connect(req.params["app"])


@hub.route("POST", "/api/ai/apps/{app}/remove")
def r_remove(req):
    return remove(req.params["app"])


@hub.route("POST", "/api/ai/access")
def r_access(req):
    on = req.arg("on")
    if not isinstance(on, bool):
        raise hub.HttpError(400, "send {on: true} or {on: false}")
    state.update(lambda a: a.__setitem__("access", on))
    hub.emit("AI access " + ("on" if on else "off: AI apps can't use Cliprione"), kind="ai", source="AI")
    return {"access": on}


@hub.route("GET", "/api/ai/status")
def r_status(req):
    return status()


@hub.route("GET", "/api/ai/activity")
def r_activity(req):
    evs = [e for e in hub.events_since(0) if e.get("tool")] or [e for e in hub.store().get("activity", []) if e.get("tool")]
    return {"events": evs[-80:][::-1]}
