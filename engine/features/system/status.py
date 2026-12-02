"""Setup checks for the Help page: Python libraries, ffmpeg, yt-dlp, Chrome, the kokoro voice, AI apps, disk space."""
import importlib.metadata as md
import importlib.util, json, os, platform, re, shutil, subprocess, sys, time

import hub

LIBS = [("numpy", "numbers for audio and video"), ("PIL", "covers and images"), ("cv2", "facecam finding"),
        ("playwright", "Cliprione's Chrome"), ("faster_whisper", "speech captions"), ("requests", "web calls"),
        ("edge_tts", "Edge voices"), ("soundfile", "audio files"), ("cryptography", "keys at rest"), ("yt_dlp", "downloads")]
AI_APPS = [("claude", "Claude Code"), ("codex", "Codex"), ("gemini", "Gemini CLI"), ("opencode", "OpenCode"),
           ("cursor-agent", "Cursor"), ("copilot", "Copilot CLI")]
KOKORO_MODEL = os.path.join(os.environ.get("CLIPRIONE_KOKORO_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "hyperframes", "tts"), "models", "kokoro-v1.0.onnx")
_cache = {"at": 0, "out": None}


def _run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (p.stdout or p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _check(cid, name, ok, status, detail="", fix=""):
    return {"id": cid, "name": name, "ok": ok, "status": status, "detail": detail, "fix": fix if ok is not True else ""}


def _libs():
    dists = md.packages_distributions()
    out = []
    for mod, why in LIBS:
        if importlib.util.find_spec(mod) is None:
            out.append(_check("lib-" + mod, mod, False, "missing", why, f"Run: python -m pip install {(dists.get(mod) or [mod])[0]}"))
            continue
        ver = ""
        for d in dists.get(mod, []):
            try:
                ver = md.version(d)
                break
            except md.PackageNotFoundError:
                continue
        out.append(_check("lib-" + mod, mod, True, ver or "installed", why))
    return out


def _ffmpeg():
    path = shutil.which("ffmpeg")
    if not path:
        return _check("ffmpeg", "ffmpeg", False, "not found", "cuts, renders and audio",
                      "Install it (winget install Gyan.FFmpeg), then restart Cliprione so it is on PATH.")
    first = _run([path, "-version"]).splitlines()
    ver = re.sub(r"^ffmpeg version\s+", "", first[0]) if first else "installed"
    gpl = any("--enable-gpl" in l for l in first)
    return _check("ffmpeg", "ffmpeg", True, ver[:60], path + (" · GPL build, used from PATH and not bundled with Cliprione" if gpl else ""))


def _ytdlp():
    path = shutil.which("yt-dlp")
    ver = _run([path, "--version"]) if path else _run([sys.executable, "-m", "yt_dlp", "--version"])
    if not ver:
        return _check("yt-dlp", "yt-dlp", False, "not found", "clip and video downloads", "Run: python -m pip install -U yt-dlp")
    age = None
    m = re.match(r"(\d{4})\.(\d{2})\.(\d{2})", ver)
    if m:
        age = (time.time() - time.mktime((int(m[1]), int(m[2]), int(m[3]), 0, 0, 0, 0, 0, -1))) / 86400
    old = age is not None and age > 60  # sites change; an old yt-dlp is the usual reason downloads fail
    return _check("yt-dlp", "yt-dlp", "warn" if old else True, ver, path or "python -m yt_dlp",
                  "It is over two months old. Run: python -m pip install -U yt-dlp" if old else "")


def _chrome():
    roots = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for r in roots:
        app = os.path.join(r, "Google", "Chrome", "Application")
        if os.path.isfile(os.path.join(app, "chrome.exe")):
            vers = sorted((d for d in os.listdir(app) if re.fullmatch(r"[\d.]+", d)), key=lambda v: [int(x) for x in v.split(".")])
            return _check("chrome", "Google Chrome", True, vers[-1] if vers else "installed", os.path.join(app, "chrome.exe"))
    return _check("chrome", "Google Chrome", False, "not found", "posting and the browser tools",
                  "Install Google Chrome from google.com/chrome; Cliprione drives its own profiles in it.")


def _kokoro():
    py = hub.GLOBAL.get("tts_python") or sys.executable
    ok = os.path.isfile(KOKORO_MODEL) and subprocess.run([py, "-c", "import kokoro_onnx"], capture_output=True, timeout=30,
                                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    if ok:
        return _check("kokoro", "Kokoro voice", True, "ready", py)
    return _check("kokoro", "Kokoro voice", "warn", "not set up", "the free local voice; Edge voices still work",
                  f"pip install kokoro-onnx soundfile, and put kokoro-v1.0.onnx and voices-v1.0.bin under {os.path.dirname(os.path.dirname(KOKORO_MODEL))} "
                  "(models/ and voices/). Or pick an Edge voice under Voices.")


def _ai_apps():
    found = [(cmd, label, shutil.which(cmd)) for cmd, label in AI_APPS]
    on = [f"{label}" for cmd, label, p in found if p]
    return _check("ai", "AI apps on PATH", True if on else "warn", ", ".join(on) if on else "none found",
                  "; ".join(f"{label}: {p}" for cmd, label, p in found if p),
                  "" if on else "Install Claude Code, Codex or another AI app, or use your own model under AI > Chat."), \
        [{"cmd": cmd, "name": label, "path": p} for cmd, label, p in found]


def _disk():
    u = shutil.disk_usage(hub.DATA)
    free = u.free / 1e9
    drive = os.path.splitdrive(os.path.realpath(hub.DATA))[0] or hub.DATA
    ok = True if free >= 10 else "warn" if free >= 3 else False  # a render needs ~0.5 GB while it runs
    return _check("disk", "Disk space", ok, f"{free:.1f} GB free on {drive}", f"{u.total / 1e9:.0f} GB drive",
                  f"Free up space on {drive}: below 3 GB renders and downloads fail.")


def versions():
    app_ver = ""
    try:
        app_ver = json.load(open(os.path.join(hub.ROOT, "package.json"), encoding="utf-8")).get("version", "")
    except (OSError, ValueError):
        pass
    return {"cliprione": app_ver, "python": platform.python_version(), "windows": platform.version(), "data": hub.DATA}


def setup_status(args=None, fresh=False):
    if not fresh and _cache["out"] and time.time() - _cache["at"] < 60:
        return _cache["out"]
    ai, apps = _ai_apps()
    checks = [_ffmpeg(), _ytdlp(), _chrome(), _kokoro(), ai, _disk()] + _libs()
    out = {"checks": checks, "ai_apps": apps, "versions": versions(), "at": int(time.time()),
           "problems": [c for c in checks if c["ok"] is not True]}
    _cache.update(at=time.time(), out=out)
    return out


def disk_free_gb():
    return shutil.disk_usage(hub.DATA).free / 1e9


hub.route("GET", "/api/system/status")(lambda req: setup_status(fresh=req.query.get("fresh") == "1"))
hub.tool("setup_status", "Setup checks: Python libraries, ffmpeg, yt-dlp, Chrome, the kokoro voice, AI apps on PATH and disk "
         "space, each with what to do when it is missing.")(lambda args: setup_status())
