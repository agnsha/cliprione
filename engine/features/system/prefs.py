"""Brand and posting settings of the open workspace, the data and output folders, and the engine log."""
import os, sys, time

import hub
from .common import SITES, text, text_list

BRAND = {"name": "", "about": "", "topics": [], "voice": "", "never": [], "links": []}
SETTINGS = {"ask_before_posting": False, "per_thread": 2, "auto_post": False, "output_dir": "",
            "gap_minutes": {"instagram": 120, "youtube": 120, "tiktok": 120, "x": 90, "facebook": 120, "threads": 120, "pinterest": 60}}
LOG = os.path.join(hub.DATA, "logs", "engine.log")


def get_brand(args=None):
    return {**BRAND, **(hub.store().get("brand") or {})}


def set_brand(args):
    new = {}
    for k in ("name", "voice"):
        if k in args:
            new[k] = text(args[k], k, 80 if k == "name" else 600)
    if "about" in args:
        new["about"] = text(args["about"], "about", 1200)
    for k in ("topics", "never", "links"):
        if k in args:
            new[k] = text_list(args[k], k)
    bad = [k for k in new.get("links", []) if not k.startswith(("http://", "https://"))]
    if bad:
        raise hub.HttpError(400, f"Links must start with https://; check {bad[0]}")
    if not new:
        raise hub.HttpError(400, "Nothing to change: send name, about, topics, voice, never or links")
    out = hub.store().update("brand", lambda b: {**BRAND, **(b or {}), **new})
    hub.emit("Brand profile saved", "info", "Cliprione")
    return out


def get_settings(args=None):
    s = hub.store().get("settings") or {}
    return {**SETTINGS, **s, "gap_minutes": {**SETTINGS["gap_minutes"], **(s.get("gap_minutes") or {})},
            "output_folder": output_dir(s), "data_folder": hub.DATA}


def output_dir(s=None):
    s = s if s is not None else (hub.store().get("settings") or {})
    return s.get("output_dir") or os.path.join(hub.DATA, "out")


def set_settings(args):
    unknown = [k for k in args if k not in SETTINGS]
    if unknown:
        raise hub.HttpError(400, f"Unknown setting {unknown[0]}. Settings: {', '.join(SETTINGS)}")
    new = {}
    for k in ("ask_before_posting", "auto_post"):
        if k in args:
            if not isinstance(args[k], bool):
                raise hub.HttpError(400, f"{k} must be true or false")
            new[k] = args[k]
    if "per_thread" in args:
        n = args["per_thread"]
        if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 20:
            raise hub.HttpError(400, "per_thread (replies in one thread) must be a whole number from 0 to 20")
        new["per_thread"] = n
    if "gap_minutes" in args:
        g = args["gap_minutes"]
        if not isinstance(g, dict) or any(k not in SITES for k in g):
            raise hub.HttpError(400, f"gap_minutes must map platforms ({', '.join(SITES)}) to minutes")
        for site, m in g.items():
            if not isinstance(m, int) or isinstance(m, bool) or not 0 <= m <= 1440:
                raise hub.HttpError(400, f"The gap for {site} must be 0 to 1440 minutes")
        new["gap_minutes"] = g
    if "output_dir" in args:
        new["output_dir"] = _check_folder(args["output_dir"])
    if not new:
        raise hub.HttpError(400, "Nothing to change")

    def merge(s):
        s = dict(s or {})
        if "gap_minutes" in new:
            new["gap_minutes"] = {**(s.get("gap_minutes") or {}), **new["gap_minutes"]}
        return {**s, **new}
    hub.store().update("settings", merge)
    if new.get("output_dir"):  # the window may only play files from the data folder and these roots
        hub.GLOBAL.update("media_roots", lambda r: sorted(set(r or []) | {new["output_dir"]}))
    hub.emit("Settings saved", "info", "Cliprione")
    return get_settings()


def _check_folder(p):
    p = text(p, "output folder", 400)
    if not p:
        return ""
    if not os.path.isabs(p):
        raise hub.HttpError(400, r"The output folder must be a full path, like D:\Reels")
    try:
        os.makedirs(p, exist_ok=True)
        probe = os.path.join(p, ".cliprione-write-test")
        open(probe, "w").close()
        os.remove(probe)
    except OSError as e:
        raise hub.HttpError(400, f"Cliprione cannot write to {p} ({e.strerror}); pick another folder")
    return os.path.normpath(p)


# ---------- log: everything the engine prints to stderr (tracebacks included) also goes to data/logs ----------

class _Tee:
    def __init__(self, stream, f):
        self.stream, self.f = stream, f

    def write(self, s):
        try:
            self.f.write(s)
            self.f.flush()
        except (OSError, ValueError):
            pass
        return self.stream.write(s) if self.stream else len(s)

    def flush(self):
        if self.stream:
            self.stream.flush()

    def __getattr__(self, k):
        return getattr(self.stream, k)


def _start_log():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    if os.path.exists(LOG) and os.path.getsize(LOG) > 2e6:
        os.replace(LOG, LOG + ".1")
    f = open(LOG, "a", encoding="utf-8")
    f.write(f"\n---- engine started {time.strftime('%Y-%m-%d %H:%M:%S')} ----\n")
    sys.stderr = _Tee(sys.stderr, f)


try:
    if not isinstance(sys.stderr, _Tee):
        _start_log()
except OSError:
    pass


def logs(req):
    try:
        lines = open(LOG, encoding="utf-8", errors="replace").read().splitlines()[-300:]
    except OSError:
        lines = []
    errors = [e for e in (hub.store().get("activity") or []) if e.get("kind") == "error"][-30:]
    return {"path": LOG, "lines": lines, "errors": errors[::-1]}


hub.route("GET", "/api/system/brand")(lambda req: get_brand())
hub.route("POST", "/api/system/brand")(lambda req: set_brand(req.body))
hub.route("GET", "/api/system/settings")(lambda req: get_settings())
hub.route("POST", "/api/system/settings")(lambda req: set_settings(req.body))
hub.route("GET", "/api/system/logs")(logs)

hub.tool("get_brand", "What this workspace posts about: name, about, topics, voice, never (things it must not do), links.")(get_brand)
hub.tool("set_brand", "Change the brand profile; send only the fields to change. topics, never and links are lists.",
         {"name": {"type": "string"}, "about": {"type": "string"}, "topics": {"type": "array", "items": {"type": "string"}},
          "voice": {"type": "string"}, "never": {"type": "array", "items": {"type": "string"}},
          "links": {"type": "array", "items": {"type": "string"}}}, writes=True)(set_brand)
hub.tool("get_settings", "Posting rules of this workspace: ask_before_posting, per_thread (replies per thread), gap_minutes per "
         "platform, auto_post, and the output and data folders.")(get_settings)
hub.tool("set_settings", "Change posting rules; send only what changes. gap_minutes is {platform: minutes}.",
         {"ask_before_posting": {"type": "boolean"}, "per_thread": {"type": "integer"}, "auto_post": {"type": "boolean"},
          "gap_minutes": {"type": "object"}, "output_dir": {"type": "string"}}, writes=True)(set_settings)


# ---------- folders Cliprione reads from (all workspaces): your sounds, music and the Python that runs Kokoro ----------
FOLDERS = ("sound_folders", "music_dir", "standing_bed", "sfx_dir", "tts_python")


def get_folders(args=None):
    return {k: hub.GLOBAL.get(k) or ([] if k == "sound_folders" else "") for k in FOLDERS}


def set_folders(args):
    new = {}
    if "sound_folders" in args:
        ds = [str(d).strip().strip('"') for d in (args["sound_folders"] or []) if str(d).strip()]
        bad = [d for d in ds if not os.path.isdir(d)]
        if bad:
            raise hub.HttpError(400, f"No folder at {bad[0]}")
        new["sound_folders"] = ds[:12]
    for k in ("music_dir", "sfx_dir"):
        if k in args:
            d = str(args[k] or "").strip().strip('"')
            if d and not os.path.isdir(d):
                raise hub.HttpError(400, f"No folder at {d}")
            new[k] = d
    if "tts_python" in args:
        p = str(args["tts_python"] or "").strip().strip('"')
        if p and not os.path.isfile(p):
            raise hub.HttpError(400, f"No Python at {p}")
        new["tts_python"] = p
    if "standing_bed" in args:
        new["standing_bed"] = os.path.splitext(str(args["standing_bed"] or "").strip())[0][:80]
    for k, v in new.items():
        hub.GLOBAL.set(k, v)
    roots = [d for d in new.get("sound_folders", []) + [new.get("music_dir")] if d]
    if roots:  # the window may play these
        hub.GLOBAL.update("media_roots", lambda r: sorted(set(r or []) | set(roots)))
    hub.emit("Folders saved", "info", "Cliprione")
    return get_folders()


hub.route("GET", "/api/system/folders")(lambda req: get_folders())
hub.route("POST", "/api/system/folders")(lambda req: set_folders(req.body))
