"""GLOBAL `ai` settings with their defaults, model prices, and paths every AI part shares."""
import os, shutil, time

import hub

ENGINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MCP_SERVER = os.path.join(ENGINE, "mcp_server.py")
AI_DIR = os.path.join(hub.DATA, "ai")
os.makedirs(AI_DIR, exist_ok=True)

# API list prices in USD per million tokens (Anthropic first-party, 2026-11). written = 5-minute cache write (1.25x input).
MODELS = {
    "claude-fable-5-2": {"name": "Fable 5.2", "in": 8.00, "out": 40.00, "read": 0.20, "write": 10.00},
    "claude-opus-5-5": {"name": "Opus 5.5", "in": 4.00, "out": 20.00, "read": 0.20, "write": 5.00},
    "claude-sonnet-5-5": {"name": "Sonnet 5.5", "in": 2.00, "out": 10.00, "read": 0.10, "write": 2.50},
    "claude-haiku-5-5": {"name": "Haiku 5.5", "in": 0.10, "out": 0.50, "read": 0.01, "write": 0.125},
}

PLATFORMS = ["instagram", "youtube", "tiktok", "x", "facebook", "threads", "pinterest"]

# a tier is a preset: runs a day, platforms per run, minutes per platform, model, token saver
TIERS = {
    "low": {"runs_per_day": 2, "platforms_per_run": 2, "minutes_per_platform": 10, "model": "claude-haiku-5-5", "token_saver": True},
    "medium": {"runs_per_day": 3, "platforms_per_run": 3, "minutes_per_platform": 15, "model": "claude-sonnet-5-5", "token_saver": True},
    "high": {"runs_per_day": 4, "platforms_per_run": 4, "minutes_per_platform": 20, "model": "claude-sonnet-5-5", "token_saver": False},
    "max": {"runs_per_day": 4, "platforms_per_run": 7, "minutes_per_platform": 25, "model": "claude-opus-5-5", "token_saver": False},
}

DEFAULT_TIMES = {2: ["11:00", "19:00"], 3: ["10:00", "15:00", "20:00"], 4: ["09:00", "13:00", "17:00", "21:00"]}

AUTOPILOT = {"on": False, "app": "claude", "runs_per_day": 3, "times": DEFAULT_TIMES[3], "tier": "medium",
             "model": "claude-sonnet-5-5", "token_saver": True, "extra_runs": 0, "platforms_per_run": 3,
             "minutes_per_platform": 15, "stop_minutes": 90, "instructions": "", "reports": [], "plan": {}}

DEFAULTS = {"access": True, "connections": {}, "autopilot": AUTOPILOT, "admin": False, "usage": [],
            "chat": {"base_url": "", "key_enc": "", "model": "", "vision": False}}


def ai():
    """GLOBAL ai with every default filled in (one level deep for autopilot and chat)."""
    a = {**DEFAULTS, **(hub.GLOBAL.get("ai") or {})}
    a["autopilot"] = {**AUTOPILOT, **(a.get("autopilot") or {})}
    a["chat"] = {**DEFAULTS["chat"], **(a.get("chat") or {})}
    return a


def update(fn):
    """fn(ai dict) changes it in place; written through GLOBAL.update so no other write is lost."""
    def go(old):
        a = {**DEFAULTS, **(old or {})}
        a["autopilot"] = {**AUTOPILOT, **(a.get("autopilot") or {})}
        a["chat"] = {**DEFAULTS["chat"], **(a.get("chat") or {})}
        fn(a)
        return a
    return hub.GLOBAL.update("ai", go)


def home():
    """The home folder every AI app config is found under; CLIPRIONE_HOME points tests at a fake one."""
    return os.environ.get("CLIPRIONE_HOME") or os.path.expanduser("~")


def fake_home():
    return bool(os.environ.get("CLIPRIONE_HOME"))


def appdata():
    return os.path.join(home(), "AppData", "Roaming") if fake_home() else os.environ.get("APPDATA", os.path.join(home(), "AppData", "Roaming"))


def localappdata():
    return os.path.join(home(), "AppData", "Local") if fake_home() else os.environ.get("LOCALAPPDATA", os.path.join(home(), "AppData", "Local"))


def which(name):
    """A CLI on PATH, or Claude Code's own install folder."""
    p = shutil.which(name)
    if not p and name == "claude":
        p = os.path.join(home(), ".local", "bin", "claude.exe")
        p = p if os.path.isfile(p) else None
    return p


def cost(model, tin=0, tout=0, read=0, written=0):
    m = MODELS.get(model)
    if not m:
        return None
    return round((tin * m["in"] + tout * m["out"] + read * m["read"] + written * m["write"]) / 1e6, 4)


def model_id(name):
    """'claude-sonnet-5-5[1m]', 'sonnet' or 'Claude Sonnet 5.5' -> our model id, or None."""
    n = (name or "").lower()
    for mid, m in MODELS.items():
        if mid in n:
            return mid
    for mid, m in MODELS.items():
        if m["name"].split()[0].lower() in n:
            return mid
    return None


def record_usage(kind, app, model, tin=0, tout=0, read=0, written=0, turns=0, minutes=0, cost_usd=None, workspace=None):
    """One line in GLOBAL ai.usage: what a run, an assistant turn or a chat turn used."""
    mid = model_id(model) or model
    c = cost(mid, tin, tout, read, written)
    rec = {"at": int(time.time()), "day": hub.today(), "kind": kind, "app": app, "model": mid, "tokens_in": tin,
           "tokens_out": tout, "read": read, "written": written, "turns": turns, "minutes": round(minutes, 1),
           "cost": c if c is not None else cost_usd, "cli_cost": cost_usd, "workspace": workspace or hub.workspace_id()}
    update(lambda a: a.__setitem__("usage", (a.get("usage") or [])[-1999:] + [rec]))
    return rec
