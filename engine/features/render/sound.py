"""Sound: real recorded effects from the sound folders set in Settings (never synthesised), music beds from the
music folder (a standing bed, when set, goes low under every reel unless the reel says music none), and place
ambience. Cliprione ships no sounds or music: they are yours. The library index is built once and kept in the data folder."""
import hashlib, json, os, re, subprocess
import numpy as np
import soundfile as sf
import hub

HOME = os.path.expanduser("~")
def libraries():
    """(name, folder) for every sound folder: the ones in Settings, then <data>/sounds."""
    dirs = list(hub.GLOBAL.get("sound_folders") or []) + [os.path.join(hub.DATA, "sounds")]
    return [(os.path.basename(d.rstrip("/\\")) or d, d) for d in dirs]


TAGGED = os.path.join(HOME, ".claude", "skills", "real-sfx", "library_index.json")  # optional: roles measured by the real-sfx skill
music_dir = lambda: hub.GLOBAL.get("music_dir") or os.path.join(hub.DATA, "music")
standing_bed = lambda: (hub.GLOBAL.get("standing_bed") or "").lower()
AUDIO = (".wav", ".ogg", ".mp3", ".flac", ".m4a")
NOWIN = 0x08000000 if os.name == "nt" else 0

# kind: (name words, shortest s, longest s, peak level dBFS it is set to). Names are checked whole-word.
KINDS = {
    "whoosh": (r"whoosh|woosh|swoosh|swish|swipe|whip|fly ?by|transition", 0.2, 2.2, -11),
    "hit": (r"hit|impact|punch|thud|slam|smash|knock|stomp|bass", 0.08, 2.6, -9),
    "boom": (r"boom|explosion|heavy drop|sub ?drop|drop|cinematic", 0.4, 4.5, -8),
    "pop": (r"pop|bubble|blip|pluck|bloop", 0.03, 0.9, -12),
    "click": (r"click|tap|button|select|mouse", 0.02, 0.7, -12),
    "riser": (r"riser|rise|uplifter|build ?up|swell", 0.8, 6.0, -12),
    "ding": (r"ding|chime|bell|notification|ping|success|correct|coin|sparkle", 0.15, 3.0, -12),
    "typing": (r"typing|keyboard|keys|key press|type", 0.3, 10.0, -17),
    "glitch": (r"glitch|static|error|buzz|wrong|fail", 0.1, 3.5, -13),
    "camera": (r"camera|shutter|camcorder|snap", 0.1, 1.8, -12),
}
ROLE_KIND = {"whoosh": "whoosh", "hit": "hit", "sub_drop": "boom", "click": "click", "chime": "ding", "riser": "riser",
             "glitch": "glitch", "error": "glitch"}
PREFER = {"pop": ("pixabay", "humble", "downloads", "kit"), "click": ("pixabay", "humble", "downloads"),
          "ding": ("pixabay", "humble"), "whoosh": ("humble", "kit", "pixabay", "downloads"), "typing": ("pixabay",)}


def _index_path():
    return os.path.join(hub.DATA, "sfx_index.json")


def _scan_sig():
    return [[n, d, os.path.getmtime(d) if os.path.isdir(d) else 0] for n, d in libraries()]


def index():
    """Every effect file with its kind and length. Rebuilt when a library folder changes."""
    p = _index_path()
    if os.path.isfile(p):
        d = json.load(open(p, encoding="utf-8"))
        if d.get("sig") == _scan_sig():
            return d
    tagged = {}
    try:
        for s in json.load(open(TAGGED, encoding="utf-8")).get("sounds", []):
            tagged[os.path.normcase(os.path.normpath(s["path"]))] = s.get("role")
    except (OSError, ValueError):
        pass
    sounds = []
    for lib, root in libraries():
        for dp, _, fs in os.walk(root):
            for f in fs:
                if not f.lower().endswith(AUDIO) or f.startswith("."):
                    continue
                path = os.path.join(dp, f)
                try:
                    dur = sf.info(path).duration
                except Exception:
                    continue
                folder = os.path.basename(dp)
                words = re.sub(r"[_\-()\[\]0-9.]+", " ", os.path.splitext(f)[0]).lower()
                kind = None
                for k, (rx, lo, hi, _) in KINDS.items():
                    if re.search(rf"\b({rx})s?\b", words) and lo <= dur <= hi:
                        kind = k
                        break
                role = tagged.get(os.path.normcase(os.path.normpath(path)))
                if not kind and role in ROLE_KIND:
                    k = ROLE_KIND[role]
                    kind = k if KINDS[k][1] <= dur <= KINDS[k][2] else None
                if role == "ambience" or "ambience" in folder.lower():
                    kind = kind or ("ambience" if dur >= 6 else None)
                if re.search(r"\b(ost|song|remix|music|soundtrack)\b", words) or dur > 180:
                    kind = None  # songs dropped in a sound folder are not effects
                if kind:
                    sounds.append({"path": path, "lib": lib, "kind": kind, "dur": round(dur, 3), "name": words.strip()})
    d = {"sig": _scan_sig(), "sounds": sounds}
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return d


def levels(path):
    """(peak dBFS, rms dBFS) of a file, read once and cached next to the index."""
    cache_p = os.path.join(hub.DATA, "sfx_levels.json")
    try:
        cache = json.load(open(cache_p, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if path in cache:
        return tuple(cache[path])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", "90", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, creationflags=NOWIN).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if not len(a):
        return (-90.0, -90.0)
    peak = 20 * np.log10(max(1e-6, float(np.abs(a).max())))
    act = a[np.abs(a) > 10 ** (-40 / 20)]
    rms = 20 * np.log10(max(1e-6, float(np.sqrt((act ** 2).mean())) if len(act) else 1e-6))
    cache[path] = [round(peak, 1), round(rms, 1)]
    json.dump(cache, open(cache_p, "w", encoding="utf-8"))
    return cache[path]


def kinds():
    out = {}
    for s in index()["sounds"]:
        out[s["kind"]] = out.get(s["kind"], 0) + 1
    return out


def pick(kind, seed, n=0, hint=None):
    """One real recording of that kind, the same one for the same reel and place. None when the libraries have none.
    hint: words to prefer in the file name (e.g. "rain" for an ambience)."""
    kind = (kind or "").lower().strip()
    pool = [s for s in index()["sounds"] if s["kind"] == kind]
    if hint:
        named = [s for s in pool if any(w in s["name"] for w in hint.lower().split())]
        pool = named or pool
    pref = [s for s in pool if s["lib"] in PREFER.get(kind, ())]
    pool = sorted(pref or pool, key=lambda s: s["path"])
    if not pool:
        return None
    s = pool[int(hashlib.md5(f"{seed}|{kind}|{n}".encode()).hexdigest(), 16) % len(pool)]
    peak, rms = levels(s["path"])
    target = KINDS[kind][3] if kind in KINDS else -40
    gain = 10 ** (((target - rms) if kind == "ambience" else (target - peak)) / 20)
    return {"path": s["path"], "kind": kind, "dur": s["dur"], "gain": round(min(gain, 4.0), 3), "role": "sfx",
            "lib": s["lib"]}


def effect(spec, seed, n):
    """A beat's sfx field -> an effect: a kind name ("whoosh"), a file path, or true for the default whoosh."""
    if spec is True:
        spec = "whoosh"
    if not spec or spec is False:
        return None
    spec = str(spec)
    if os.path.isfile(spec):
        peak, _ = levels(spec)
        return {"path": spec, "kind": "file", "gain": round(min(10 ** ((-10 - peak) / 20), 4.0), 3), "role": "sfx"}
    return pick(spec, seed, n)


def beds():
    out = []
    for dp in (music_dir(), os.path.join(music_dir(), "edit")):
        if os.path.isdir(dp):
            out += [os.path.join(dp, f) for f in sorted(os.listdir(dp)) if f.lower().endswith(AUDIO)]
    return out


def music(name, seconds):
    """The bed for a reel's music value: a file of that name in the music folder, else the standing bed (Settings).
    Returns a mix track (low, ducked under the voice, faded at the end) or None for music none."""
    name = (name or "").strip().lower()
    if name in ("none", "off", "no"):
        return None
    files = {os.path.splitext(os.path.basename(p))[0].lower(): p for p in beds()}
    path = files.get(name) or files.get(standing_bed())
    if not path:
        return None
    _, rms = levels(path)
    _, ref = levels(files[standing_bed()]) if standing_bed() in files else (0, rms)
    gain_db = -8 + (ref - rms)  # the standing bed sits at -8 dB; other beds are matched to its loudness
    return {"path": path, "gain": round(10 ** (gain_db / 20), 3), "loop": True, "duck": True, "fade_in": 0.2,
            "fade_out": min(1.5, seconds / 6), "role": "music", "name": os.path.splitext(os.path.basename(path))[0]}


@hub.tool("list_sounds", "The real sound effects on this PC by kind (whoosh, hit, boom, pop, click, riser, ding, typing, "
          "glitch, camera, ambience) and the music beds. A beat's sfx takes one of these kinds.", {})
def list_sounds(args):
    return {"effects": kinds(), "music": [os.path.splitext(os.path.basename(p))[0] for p in beds()],
            "standing_bed": standing_bed(), "libraries": [d for _, d in libraries() if os.path.isdir(d)]}


@hub.route("GET", "/api/render/sounds")
def sounds_route(req):
    return list_sounds({})
