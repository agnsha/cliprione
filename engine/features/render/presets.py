"""The presets registry: every engine/styles/<id>/style.json (text styles from Render, drawn styles from Draw),
read fresh on each call so a new style folder shows up without a code change, plus the "clip" preset (the reel kit)."""
import json, os
import hub

STYLES = os.path.join(hub.ROOT, "engine", "styles")
ASPECTS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}

CLIP = {
    "id": "clip", "name": "Stream clip", "kind": "clip", "aspect": "9:16", "voice": False,
    "description": "A Twitch/Kick/YouTube moment cut with the reel kit: facecam on top and gameplay below (or one full crop), "
                   "word captions from the speech, a hook box for the first 2.6 s and an end question.",
    "fields": {
        "file": {"type": "file", "default": "", "help": "The clip video on this PC (save_clip puts it in the workspace)."},
        "start": {"type": "number", "default": 0, "help": "Start in the file, seconds."},
        "end": {"type": "number", "default": 0, "help": "End in the file, seconds (0 = the whole file, up to 59 s)."},
        "layout": {"type": "select", "default": "facecam", "options": ["facecam", "full"],
                   "help": "facecam = webcam box on top, gameplay below. full = one 9:16 crop."},
        "cam": {"type": "text", "default": "", "help": "Webcam box in the source as w:h:x:y (found by save_clip)."},
        "game": {"type": "text", "default": "", "help": "Gameplay box in the source as w:h:x:y."},
        "face": {"type": "text", "default": "", "help": "The streamer's face box as w:h:x:y, for the face cover."},
        "centre": {"type": "number", "default": 0.5, "help": "full layout: where to crop across the width, 0 to 1."},
        "question": {"type": "text", "default": "", "help": "End question shown the last 3 s, | for a new line."},
        "captions": {"type": "bool", "default": True, "help": "Word captions from the speech."},
    },
    "example": {"title": "He did not see that coming", "hook": "HE DID NOT SEE *THAT* COMING", "hook_style": "callout",
                "fields": {"layout": "facecam", "question": "WOULD YOU HAVE RUN?|YES OR NO"},
                "beats": []},
}


def presets():
    """{id: style.json} for every style folder with an index.html, plus clip. Broken files are skipped and listed."""
    out, broken = {"clip": dict(CLIP)}, {}
    for d in sorted(os.listdir(STYLES)) if os.path.isdir(STYLES) else []:
        sj, page = os.path.join(STYLES, d, "style.json"), os.path.join(STYLES, d, "index.html")
        if d.startswith(("_", ".")) or not (os.path.isfile(sj) and os.path.isfile(page)):
            continue
        try:
            s = json.load(open(sj, encoding="utf-8-sig"))
        except ValueError as e:
            broken[d] = f"style.json is not valid JSON: {e}"
            continue
        s["id"] = d  # the folder name is the id, whatever the file says
        s.setdefault("name", d.title())
        s.setdefault("aspect", "9:16")
        s.setdefault("kind", "text")
        s.setdefault("voice", True)
        s.setdefault("fields", {})
        s.setdefault("example", {})
        out[d] = s
    presets.broken = broken
    return out


presets.broken = {}


def get(pid):
    p = presets().get(pid or "")
    if not p:
        raise hub.HttpError(404, f"no preset '{pid}'; list_presets shows the ones there are")
    return p


def size(preset):
    return ASPECTS.get(preset.get("aspect"), (1080, 1920))


def field_values(preset, given):
    """The preset's defaults with the reel's own values on top."""
    vals = {k: f.get("default") for k, f in (preset.get("fields") or {}).items()}
    vals.update({k: v for k, v in (given or {}).items() if v is not None})
    return vals


def _summary(p, full=False):
    keep = ("id", "name", "description", "aspect", "kind", "voice", "fields", "end_card", "music")
    s = {k: p[k] for k in keep if k in p}
    if full:
        s["example"] = p.get("example", {})
    return s


@hub.tool("list_presets", "Every reel preset (text styles, drawn styles and the stream clip): id, name, what it looks like, "
          "aspect, whether it is voiced, and its fields. Pass id for one preset with its worked example.",
          {"id": {"type": "string", "description": "one preset id, to get its example too"},
           "kind": {"type": "string", "enum": ["text", "drawn", "clip"], "description": "only this kind"}})
def list_presets(args):
    ps = presets()
    if args.get("id"):
        return _summary(get(args["id"]), full=True)
    kind = args.get("kind")
    return {"presets": [_summary(p) for p in ps.values() if not kind or p.get("kind") == kind],
            "broken": presets.broken}


@hub.route("GET", "/api/render/presets")
def presets_route(req):
    full = req.query.get("full") == "1"
    return {"presets": [_summary(p, full) for p in presets().values()], "broken": presets.broken}
