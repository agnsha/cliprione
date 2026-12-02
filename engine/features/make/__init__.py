"""Make: the reel itself (store key "reels"), styles, campaigns and submissions, and the AI tools around them.
Rendering belongs to REN and DRAW: their tools are called through hub.call_tool, and Make keeps working without them."""
import json, os, re, time
import hub
from . import catalog as cat

SOURCE = "Make"


def bad(msg, code=400):
    return hub.HttpError(code, msg)


def now():
    return int(time.time())


# ---------- input checks ----------

def _text(v, key, limit):
    if v is None:
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = str(v)
    if not isinstance(v, str):
        raise bad(f"{key} must be text")
    v = v.strip()
    if len(v) > limit:
        raise bad(f"{key} is {len(v)} characters long; keep it under {limit}")
    return v


def _num(v, key, lo, hi, default=None):
    if v is None or v == "":
        return default
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise bad(f"{key} must be a number")
    if not lo <= x <= hi:
        raise bad(f"{key} must be between {lo:g} and {hi:g}")
    return x


def _choice(v, key, options, empty_ok=True):
    v = _text(v, key, 40)
    if (v or not empty_ok) and v not in options:
        raise bad(f"{key} must be one of: {', '.join(options)}")
    return v


def _guess_seconds(s):
    words = len(s.split())
    return max(1.5, round(words / 2.6 + 0.4, 1)) if words else 2.5  # about 156 words a minute


BEAT_KEYS = ("text", "say", "seconds", "visual", "sfx")


def _beats(v):
    if v is None:
        return []
    if not isinstance(v, list):
        raise bad("beats must be a list of {text, say, seconds, visual, sfx}")
    if len(v) > 60:
        raise bad("a reel holds at most 60 beats; split it into two reels")
    out = []
    for i, b in enumerate(v, 1):
        if isinstance(b, str):
            b = {"text": b}
        if not isinstance(b, dict):
            raise bad(f"beat {i} must be an object like {{\"text\": \"...\", \"seconds\": 3}}")
        text, say = _text(b.get("text"), f"beat {i} text", 400), _text(b.get("say"), f"beat {i} voice line", 800)
        sfx = b.get("sfx")
        sfx = "hit" if sfx is True else _text(sfx, f"beat {i} sound", 40) if sfx else ""
        secs = _num(b.get("seconds"), f"beat {i} seconds", 0.3, 60) or _guess_seconds(say or text)
        extra = {k: x for k, x in b.items() if k not in BEAT_KEYS}  # what a renderer adds to a beat rides along
        out.append({**extra, "text": text, "say": say, "seconds": round(secs, 2),
                    "visual": _text(b.get("visual"), f"beat {i} picture", 400), "sfx": sfx})
    return out


def _hashtags(v):
    if v in (None, ""):
        return []
    items = re.split(r"[\s,]+", v) if isinstance(v, str) else v
    if not isinstance(items, list):
        raise bad("hashtags must be a list like [\"#gta6\", \"#twitch\"] or one line of text")
    out = []
    for t in items:
        t = re.sub(r"[^\w]", "", str(t).lstrip("#"))
        if t and ("#" + t).lower() not in (o.lower() for o in out):
            out.append("#" + t)
    if len(out) > 30:
        raise bad("at most 30 hashtags; 3 to 5 that fit the reel work best")
    return out


def _fields(v):
    if v is None:
        return {}
    if not isinstance(v, dict):
        raise bad("fields must be an object of preset field values, like {\"title_color\": \"#ffffff\"}")
    out = {}
    for k, x in v.items():
        if not isinstance(k, str) or not 0 < len(k) <= 60:
            raise bad("field names must be 1 to 60 characters")
        if isinstance(x, str):
            x = _text(x, f"field {k}", 4000)
        elif x is not None and not isinstance(x, (int, float, bool)):
            raise bad(f"field {k} must be text, a number or true/false")
        out[k] = x
    return out


def _voice(v):
    if not v:
        return None
    if not isinstance(v, dict):
        raise bad("voice must be {engine: kokoro/edge/elevenlabs, voice, speed}")
    out = {"engine": _choice(v.get("engine"), "voice engine", ["kokoro", "edge", "elevenlabs"]),
           "voice": _text(v.get("voice"), "voice name", 80), "speed": _num(v.get("speed"), "voice speed", 0.5, 2)}
    out = {k: x for k, x in out.items() if x not in (None, "")}
    return out or None


def _source(v):
    if not v:
        return None
    if not isinstance(v, dict):
        raise bad("source must be {kind, url, streamer, channel, views}")
    out = dict(v)
    out["kind"] = _choice(v.get("kind"), "source kind", cat.SOURCE_KINDS)
    for k in ("url", "streamer", "channel"):
        if k in v:
            out[k] = _text(v.get(k), f"source {k}", 500)
    if "views" in v:
        out["views"] = int(_num(v.get("views"), "source views", 0, 1e12, 0))
    return out


def _segments(v):
    if not v:
        return []
    try:
        segs = [[round(float(a), 3), round(float(b), 3)] for a, b in v]
    except (TypeError, ValueError):
        raise bad("segments must be a list of [start, end] seconds")
    if any(a < 0 or b <= a for a, b in segs):
        raise bad("every segment needs 0 <= start < end")
    return segs


def _path(key):
    return lambda v: _text(v, key, 1000) or None


def _maybe(key, limit=80):
    return lambda v: _text(v, key, limit) or None


def _queue(v):
    x = _num(v, "queue", 1, 10000)
    return None if x is None else int(x)


CLEAN = {
    "account": _maybe("account"), "style": _maybe("style"), "preset": _maybe("preset"),
    "format": lambda v: _choice(v, "format", list(cat.FORMATS)),
    "title": lambda v: _text(v, "title", 200), "hook": lambda v: _text(v, "hook", 300),
    "hook_style": lambda v: _choice(v, "hook_style", list(cat.HOOK_STYLES)),
    "fields": _fields, "beats": _beats, "caption": lambda v: _text(v, "caption", 2200), "hashtags": _hashtags,
    "cover_text": lambda v: _text(v, "cover_text", 120),
    "status": lambda v: _choice(v, "status", cat.STATUSES, empty_ok=False),
    "video": _path("video"), "square": _path("square"), "cover": _path("cover"), "thumbnail": _path("thumbnail"),
    "duration": lambda v: _num(v, "duration", 0, 3600), "source": _source, "segments": _segments,
    "campaign": _maybe("campaign"), "credit": lambda v: _text(v, "credit", 200), "voice": _voice,
    "music": lambda v: _choice(v, "music", cat.MUSIC), "variants_of": _maybe("variants_of"),
    "trial": bool, "notes": lambda v: _text(v, "notes", 4000), "queue": _queue,
}
CONTENT = {"style", "preset", "title", "hook", "hook_style", "fields", "beats", "voice", "music"}


def _clean(patch):
    out = {}
    for k, v in patch.items():
        if k in ("id", "created", "updated", "confirm"):
            continue
        if k in CLEAN:
            out[k] = CLEAN[k](v)
        elif re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k) and len(json.dumps(v, default=str)) < 20000:
            out[k] = v  # other modules may add their own keys to a reel
        else:
            raise bad(f"reel key {k!r} is not allowed; known keys: {', '.join(sorted(CLEAN))}")
    if out.get("style"):
        styles = _all_styles()
        if out["style"] not in styles:
            raise bad(f"no style {out['style']!r}; list_styles shows the ids")
        out.setdefault("preset", styles[out["style"]]["preset"])
    if out.get("account"):
        accounts = hub.store().get("accounts", []) or []
        if accounts and out["account"] not in [a.get("id") for a in accounts]:
            raise bad(f"no account {out['account']!r}; list_accounts shows the ids")
    return out


def _settle(r, changed):
    """Status follows the content: a reel without a hook needs one; an edit after a render makes it a draft again."""
    if changed & CONTENT and r.get("status") == "rendered" and "status" not in changed:
        r["status"] = "draft"
    if r.get("status") in ("draft", "needs_hook", None, ""):
        r["status"] = "draft" if (r.get("hook") or "").strip() else "needs_hook"
    if r.get("status") == "posted":
        r["queue"] = None
    if "beats" in changed and "duration" not in changed and not r.get("video"):
        r["duration"] = round(sum(b["seconds"] for b in r.get("beats") or []), 1)
    src = r.get("source") or {}
    if not r.get("credit") and src.get("streamer") and src.get("kind") in ("twitch", "kick"):
        r["credit"] = f"{src['kind']}.{'tv' if src['kind'] == 'twitch' else 'com'}/{src['streamer']}"
    r["updated"] = now()
    return r


# ---------- reels in the store ----------

def _reels():
    return hub.store().get("reels", []) or []


def _find(rid):
    rid = _text(rid, "id", 80)
    if not rid:
        raise bad("give the reel id (reel_...); list_reels shows them")
    r = next((r for r in _reels() if r.get("id") == rid), None)
    if not r:
        raise bad(f"no reel {rid}; list_reels shows the ids", 404)
    return r


def _put(r):
    def go(rs):
        rs = [x for x in rs or [] if x.get("id") != r["id"]]
        return rs + [r]
    hub.store().update("reels", go, [])
    return r


def _change(rid, fn):
    """fn(reel) changes the reel in place, under the store lock, so a render finishing meanwhile is never lost."""
    hit = []

    def go(rs):
        for r in rs or []:
            if r.get("id") == rid:
                fn(r)
                hit.append(r)
        return rs or []
    hub.store().update("reels", go, [])
    if not hit:
        raise bad(f"no reel {rid}; list_reels shows the ids", 404)
    return hit[0]


def _copy(src, **changes):
    r = json.loads(json.dumps(src))
    for k in ("video", "square", "cover", "thumbnail", "queue", "trial"):
        r.pop(k, None)
    r.update(id=hub.new_id("reel"), created=now(), status="draft", variants_of=None, **changes)
    return _settle(r, {"beats"})


SUMMARY = ("id", "title", "status", "style", "preset", "format", "hook", "hook_style", "duration", "account",
           "video", "square", "cover", "thumbnail", "queue", "variants_of", "campaign", "updated")


def _summary(r):
    return {k: r.get(k) for k in SUMMARY}


# ---------- presets (REN, DRAW) and styles ----------

_preset_cache = [0.0, {}]


def _presets():
    """The renderers' presets by id, or {} when no renderer is installed. A broken renderer never breaks Make."""
    if "list_presets" not in hub.TOOLS:
        return {}
    if time.time() - _preset_cache[0] < 20:
        return _preset_cache[1]
    try:
        raw = hub.call_tool("list_presets", {}, source=SOURCE)
        if isinstance(raw, str):
            raw = json.loads(raw)
    except Exception:
        return {}
    if isinstance(raw, dict) and isinstance(raw.get("presets"), (list, dict)):
        raw = raw["presets"]
    if isinstance(raw, list):
        raw = {p.get("id"): p for p in raw if isinstance(p, dict) and p.get("id")}
    raw = {k: v for k, v in raw.items() if isinstance(v, dict)} if isinstance(raw, dict) else {}
    _preset_cache[:] = [time.time(), raw]
    return raw


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _still(p):
    for v in (p.get("still"), p.get("example_still"), p.get("thumb"), p.get("cover"), (p.get("example") or {}).get("still")):
        if isinstance(v, str) and v:
            return v
    return None


def _example_files(sid):
    """Absolute paths of engine/styles/<id>/example.jpg (still) and example.mp4 (loop) when they exist. Built from hub.ROOT,
    so a packaged build (resources/engine) finds them too."""
    d = os.path.join(hub.ROOT, "engine", "styles", sid)
    return {k: p for k, p in (("still", os.path.join(d, "example.jpg")), ("loop", os.path.join(d, "example.mp4")))
            if os.path.isfile(p)}


def _styles_state():
    st = hub.store().get("styles") or {}
    return {"enabled": st.get("enabled") or {}, "mix": st.get("mix") or "balanced", "custom": st.get("custom") or []}


def _all_styles():
    presets, state = _presets(), _styles_state()
    by_norm = {_norm(pid): pid for pid in presets}
    out, used = {}, set()
    for s in cat.STYLES:
        pid = next((by_norm[n] for n in [_norm(s["id"])] + [_norm(a) for a in s["aliases"]] if n in by_norm), None)
        p = presets.get(pid) or {}
        used.add(pid)
        out[s["id"]] = {**{k: v for k, v in s.items() if k != "aliases"}, "preset": pid or s["id"], "installed": bool(pid),
                        "aspect": p.get("aspect") or "9:16", "example": p.get("example"), "still": _still(p),
                        "loop": None, **_example_files(pid or s["id"])}
    for pid, p in presets.items():  # a preset the catalogue does not know yet still shows up
        if pid in used:
            continue
        ex = p.get("example") or {}
        out[pid] = {"id": pid, "name": p.get("name") or pid, "kind": p.get("kind") or "text",
                    "description": p.get("description") or "", "preset": pid, "format": "story",
                    "sample": ex.get("hook") or "", "default_on": True, "track": "new", "installed": True,
                    "aspect": p.get("aspect") or "9:16", "example": p.get("example"), "still": _still(p),
                    "loop": None, **_example_files(pid)}
    for c in state["custom"]:
        base = out.get(c.get("base")) or {}
        out[c["id"]] = {"id": c["id"], "name": c["name"], "kind": "custom", "description": c.get("description", ""),
                        "preset": base.get("preset") or c.get("base"), "base": c.get("base"), "rules": c.get("rules", []),
                        "format": base.get("format", "story"), "sample": base.get("sample", ""), "default_on": True,
                        "track": "new", "installed": bool(base.get("installed")), "aspect": base.get("aspect", "9:16"),
                        "example": base.get("example"), "still": base.get("still"), "loop": base.get("loop"), "custom": True}
    for s in out.values():
        s["enabled"] = bool(state["enabled"].get(s["id"], s["default_on"]))
    return out


def _style_stats():
    """Posted results per style, from Grow's posts and metrics: what the ranking on the Styles page shows."""
    st = hub.store()
    reels = {r.get("id"): r for r in _reels()}
    metrics, agg = st.get("metrics", {}) or {}, {}
    for p in st.get("posts", []) or []:
        r = reels.get(p.get("reel"))
        if not r or not r.get("style"):
            continue
        m = (metrics.get(p.get("id")) or [{}])[-1]
        a = agg.setdefault(r["style"], {"posts": 0, "views": 0, "stayed": []})
        a["posts"] += 1
        a["views"] += m.get("views") or 0
        if m.get("stayed") is not None:
            a["stayed"].append(m["stayed"])
    out = {sid: {"posts": a["posts"], "avg_views": round(a["views"] / a["posts"]),
                 "stayed": round(sum(a["stayed"]) / len(a["stayed"]), 3) if a["stayed"] else None}
           for sid, a in agg.items()}
    for i, sid in enumerate(sorted(out, key=lambda s: -out[s]["avg_views"]), 1):
        out[sid]["rank"] = i
    return out


def styles_view(full=True):
    styles, stats, state = _all_styles(), _style_stats(), _styles_state()
    rows = []
    for s in styles.values():
        row = {**s, "stats": stats.get(s["id"])}
        if not full:
            row = {k: row[k] for k in ("id", "name", "kind", "description", "preset", "installed", "enabled", "track",
                                       "format", "stats") if k in row}
        rows.append(row)
    return {"mix": state["mix"], "proven_share": cat.MIX[state["mix"]], "styles": rows}


# ---------- reel tools ----------

@hub.tool("list_formats", "Proven reel structures to start from: story with a twist, counted list, versus, myth flip, "
          "test with numbers, before/after, POV, stream clip, quiz, one tip. Each has its beat skeleton, ideal length "
          "in seconds, hook style and caption template. Also returns the 8 hook styles.")
def list_formats(a):
    return {"formats": [{"id": k, **v} for k, v in cat.FORMATS.items()],
            "hook_styles": {k: {"name": v["name"], "how": v["how"]} for k, v in cat.HOOK_STYLES.items()}}


def _blank_beats(fmt):
    return json.loads(json.dumps(cat.FORMATS[fmt]["beats"]))


def create(a):
    if not isinstance(a, dict):
        raise bad("args must be an object")
    fmt = _choice(a.get("format"), "format", list(cat.FORMATS))
    styles = _all_styles()
    style_id, preset_id = _text(a.get("style"), "style", 80), _text(a.get("preset"), "preset", 80)
    if style_id and style_id not in styles:
        raise bad(f"no style {style_id!r}; list_styles shows the ids")
    if not style_id and preset_id:
        style_id = next((s["id"] for s in styles.values() if s["preset"] == preset_id), "")
    if not style_id:
        style_id = cat.FORMATS[fmt]["style"] if fmt else "story"
    style = styles[style_id]
    preset_id = preset_id or style["preset"]
    preset = _presets().get(preset_id) or {}
    example = (style.get("example") or preset.get("example") or {}) if not fmt else {}
    fmt = fmt or (style.get("format") if style.get("format") in cat.FORMATS else "story")
    defaults = {k: f.get("default") for k, f in (preset.get("fields") or {}).items() if isinstance(f, dict)}
    from_example = not a.get("beats") and bool(example.get("beats"))
    skeleton = not a.get("beats") and not from_example
    beats = a.get("beats") or example.get("beats") or _blank_beats(fmt)
    # a style started without a format and without a preset example opens on the style's sample line
    hook = a.get("hook") if a.get("hook") is not None else (example.get("hook") or ("" if a.get("format") else style.get("sample", "")))
    title = a.get("title") or example.get("title") or hook
    accounts = hub.store().get("accounts", []) or []
    r = {"id": hub.new_id("reel"), "created": now(), "status": "draft", "format": fmt, "style": style_id,
         "preset": preset_id, "title": title, "hook": hook,
         "hook_style": a.get("hook_style") or example.get("hook_style") or cat.FORMATS[fmt]["hook_style"],
         "fields": {**defaults, **(example.get("fields") or {}), **(a.get("fields") or {})}, "beats": beats,
         "caption": a.get("caption") or cat.FORMATS[fmt]["caption"].format(hook=(hook or title).rstrip(".!?")),
         "hashtags": a.get("hashtags") or [], "cover_text": a.get("cover_text") or "",
         "account": a.get("account") or (accounts[0].get("id") if len(accounts) == 1 else None),
         "music": a.get("music") or "", "voice": a.get("voice"), "source": a.get("source"),
         "segments": a.get("segments") or [], "campaign": a.get("campaign"), "credit": a.get("credit") or "",
         "trial": bool(a.get("trial")), "variants_of": None,
         "notes": a.get("notes") or (f"Started from the {style['name']} example: replace its lines with your own."
                                     if from_example or (not a.get("hook") and hook) else "")}
    r = {**r, **_clean({k: v for k, v in r.items() if k in CLEAN})}
    if skeleton and hook and r["beats"]:  # the skeleton's opening placeholder is the hook
        r["beats"][0]["text"] = hook
    return _put(_settle(r, {"beats"}))


@hub.tool("create_reel", "Start a reel. Give a format (list_formats) and/or a style (list_styles) or preset; missing "
          "fields, beats, title and hook come from the preset's example or the format's beat skeleton. Beat text in "
          "[brackets] is a placeholder to replace. Returns the reel.",
          {"format": {"type": "string"}, "style": {"type": "string"}, "preset": {"type": "string"},
           "title": {"type": "string"}, "hook": {"type": "string"},
           "hook_style": {"type": "string", "enum": list(cat.HOOK_STYLES)}, "fields": {"type": "object"},
           "beats": {"type": "array", "items": {"type": "object", "properties": {
               "text": {"type": "string"}, "say": {"type": "string"}, "seconds": {"type": "number"},
               "visual": {"type": "string"}, "sfx": {"type": "string"}}}},
           "caption": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}},
           "cover_text": {"type": "string"}, "account": {"type": "string"}, "music": {"type": "string", "enum": cat.MUSIC},
           "voice": {"type": "object"}, "source": {"type": "object"}, "segments": {"type": "array"},
           "campaign": {"type": "string"}, "credit": {"type": "string"}, "trial": {"type": "boolean"},
           "notes": {"type": "string"}}, writes=True)
def create_reel(a):
    return create(a)


def update(a):
    r0 = _find(a.get("id"))
    patch = _clean(a)
    if "fields" in patch:  # fields merge, so one value can change alone; null removes one
        merged = {**(r0.get("fields") or {}), **patch["fields"]}
        patch["fields"] = {k: v for k, v in merged.items() if v is not None}

    def go(r):
        r.update(patch)
        _settle(r, set(patch))
    return _change(r0["id"], go)


@hub.tool("update_reel", "Change a reel: any reel key (title, hook, hook_style, style, preset, fields (merged; null "
          "removes one), beats (the whole list), caption, hashtags, cover_text, voice, music, credit, notes, status, "
          "video, cover, ...). Editing a rendered reel's content makes it a draft until it is rendered again.",
          {"id": {"type": "string"}, "title": {"type": "string"}, "hook": {"type": "string"},
           "hook_style": {"type": "string", "enum": list(cat.HOOK_STYLES)}, "style": {"type": "string"},
           "fields": {"type": "object"}, "beats": {"type": "array"}, "caption": {"type": "string"},
           "hashtags": {"type": "array", "items": {"type": "string"}}, "cover_text": {"type": "string"},
           "voice": {"type": "object"}, "music": {"type": "string"}, "credit": {"type": "string"},
           "notes": {"type": "string"}, "status": {"type": "string", "enum": cat.STATUSES}},
          required=["id"], writes=True)
def update_reel(a):
    return update(a)


@hub.tool("get_reel", "One reel with everything: fields, beats, caption, files, status.", {"id": {"type": "string"}},
          required=["id"])
def get_reel(a):
    return _find(a.get("id"))


def query_reels(a):
    status = [s for s in re.split(r"[\s,]+", _text(a.get("status"), "status", 200)) if s]
    for s in status:
        _choice(s, "status", cat.STATUSES)
    style, account = _text(a.get("style"), "style", 80), _text(a.get("account"), "account", 80)
    q = _text(a.get("query"), "query", 200).lower()
    queued = a.get("queued") in (True, 1, "true", "1")  # routes pass query strings
    out = []
    for r in _reels():
        if status and r.get("status") not in status or style and r.get("style") != style:
            continue
        if account and r.get("account") != account or queued and not r.get("queue"):
            continue
        if q and q not in " ".join(str(r.get(k) or "") for k in ("title", "hook", "caption", "notes", "id")).lower():
            continue
        out.append(r)
    out.sort(key=lambda r: (r.get("queue") or 1e9) if queued else -(r.get("updated") or 0))
    return out[: int(_num(a.get("limit"), "limit", 1, 1000, 200))]


@hub.tool("list_reels", "Reels, newest first (or in posting order with queued=true). Filters: status (draft, "
          "needs_hook, rendering, rendered, posted; several with commas), style, account, query (words in title, "
          "hook, caption, notes). Returns summaries; get_reel has the rest.",
          {"status": {"type": "string"}, "style": {"type": "string"}, "account": {"type": "string"},
           "query": {"type": "string"}, "queued": {"type": "boolean"}, "limit": {"type": "integer"}})
def list_reels(a):
    return [_summary(r) for r in query_reels(a)]


def duplicate(a):
    src = _find(a.get("id"))
    r = _copy(src, title=(src.get("title") or "Reel") + " (copy)")
    if a.get("changes"):
        if not isinstance(a["changes"], dict):
            raise bad("changes must be an object of reel keys")
        r.update(_clean(a["changes"]))
        _settle(r, set(a["changes"]))
    return _put(r)


@hub.tool("duplicate_reel", "Copy a reel as a new draft (files and queue place are not copied); optional changes "
          "apply to the copy.", {"id": {"type": "string"}, "changes": {"type": "object"}}, required=["id"], writes=True)
def duplicate_reel(a):
    return duplicate(a)


def delete(a):
    r = _find(a.get("id"))
    if a.get("confirm") is not True:
        return (f"Deleting reel {r['id']} ('{r.get('title') or 'untitled'}') removes it from Cliprione for good; its "
                f"rendered files stay on disk. Call delete_reel again with confirm=true to delete it.")
    hub.store().update("reels", lambda rs: [x for x in rs or [] if x.get("id") != r["id"]], [])
    return {"deleted": r["id"], "title": r.get("title")}


@hub.tool("delete_reel", "Delete a reel. Without confirm=true it only says what would be deleted; ask the user first.",
          {"id": {"type": "string"}, "confirm": {"type": "boolean"}}, required=["id"], writes=True)
def delete_reel(a):
    return delete(a)


HOOK_ORDER = ["outcome", "gap", "mistake", "callout", "number", "myth", "test", "pain"]


def _hook_from(style, topic, beats):
    return cat.HOOK_STYLES[style]["template"].format(topic=topic.rstrip(".!?"), n=max(3, min(10, beats - 2)))


def variants(a):
    src = _find(a.get("id"))
    hooks = a.get("hooks") or []
    if not isinstance(hooks, list) or not all(isinstance(h, str) and h.strip() for h in hooks):
        raise bad("hooks must be a list of opening lines")
    want = a.get("hook_styles") or [s for s in HOOK_ORDER if s != src.get("hook_style")]
    for s in want:
        _choice(s, "hook style", list(cat.HOOK_STYLES), empty_ok=False)
    n = int(_num(a.get("count"), "count", 2, 4, min(4, max(2, len(hooks) or 3))))
    topic = src.get("title") or src.get("hook") or "this"
    root, made = src.get("variants_of") or src["id"], []
    for i in range(n):
        hs = want[i % len(want)]
        hook = _text(hooks[i], "hook", 300) if i < len(hooks) else _hook_from(hs, topic, len(src.get("beats") or []))
        beats = json.loads(json.dumps(src.get("beats") or [])) or [{"text": "", "say": "", "seconds": 2.5, "visual": "", "sfx": ""}]
        beats[0].update(text=hook, say=hook if beats[0].get("say") else "")
        r = _copy(src, hook=hook, hook_style=hs, beats=beats,
                  title=f"{src.get('title') or 'Reel'} · {cat.HOOK_STYLES[hs]['name'].lower()} opening")
        r["variants_of"] = root
        if i >= len(hooks):
            r["notes"] = "Opening drafted from the hook style's template: make it specific before rendering."
        made.append(_put(r))
    return made


@hub.tool("make_hook_variants", "Make 2-4 copies of a reel that differ only in the opening beat and hook style, to "
          "test openings. Give your own hooks (best) or let templates draft them from the title. variants_of links "
          "them to the original.",
          {"id": {"type": "string"}, "count": {"type": "integer", "minimum": 2, "maximum": 4},
           "hooks": {"type": "array", "items": {"type": "string"}},
           "hook_styles": {"type": "array", "items": {"type": "string", "enum": list(cat.HOOK_STYLES)}}},
          required=["id"], writes=True)
def make_hook_variants(a):
    return [_summary(r) for r in variants(a)]


def _topics():
    """(topic, why, where) from the brand, the training (more of / less of) and today's trends."""
    st = hub.store()
    brand, training = st.get("brand") or {}, st.get("training") or {}
    less = {str(t.get("text", "")).lower() for t in training.get("topics") or [] if t.get("dir") == "less"}
    out = [(t["text"], "You asked for more of this", "training") for t in training.get("topics") or []
           if t.get("dir") == "more" and t.get("text")]
    bt = brand.get("topics") or []
    out += [(t, "What this workspace posts about", "brand") for t in (re.split(r"\s*,\s*", bt) if isinstance(bt, str) else bt) if t]
    vids = ((st.get("trends") or {}).get("videos") or {}).values()
    for v in sorted(vids, key=lambda v: -(v.get("vph") or 0))[:6]:
        if v.get("title"):
            out.append((re.sub(r"\s*#\S+", "", v["title"]).strip()[:90],
                        f"Trending: {v.get('views', 0):,} views, {v.get('vph', 0):,} an hour", "trend"))
    seen, keep = set(), []
    for t, why, where in out:
        k = t.lower()
        if k and k not in seen and not any(x and x in k for x in less):
            seen.add(k)
            keep.append((t, why, where))
    return keep


def propose(a):
    count = int(_num(a.get("count"), "count", 1, 12, 6))
    topics = _topics()
    if not topics:
        return {"ideas": [], "stored": False, "note": "No topics yet. Add topics to the brand (Settings), more-of topics "
                "(Learn > Topics) or run Trends, then ask again."}
    view = styles_view(full=False)
    on = [s for s in view["styles"] if s["enabled"] and s["kind"] != "clip"] or [s for s in view["styles"] if s["id"] == "story"]
    proven = [s for s in on if s["track"] == "proven" or (s.get("stats") or {}).get("rank", 99) <= 3] or on
    fresh = [s for s in on if s not in proven] or on
    ideas, used = [], {"p": 0, "f": 0}
    for i in range(count):
        topic, why, where = topics[i % len(topics)]
        k = "p" if used["p"] < view["proven_share"] * (i + 1) else "f"  # spreads proven and new evenly
        pool = proven if k == "p" else fresh
        s = pool[used[k] % len(pool)]
        used[k] += 1
        fmt = s["format"] if s.get("format") in cat.FORMATS else "story"
        hs = cat.FORMATS[fmt]["hook_style"]
        ideas.append({"id": hub.new_id("idea"), "title": topic, "topic": topic, "format": fmt, "style": s["id"],
                      "hook_style": hs, "hook": _hook_from(hs, topic, len(cat.FORMATS[fmt]["beats"])),
                      "why": why, "from": where, "at": now()})
    stored = False
    if a.get("save", True) and "set_next_run" in hub.TOOLS:
        try:
            hub.call_tool("set_next_run", {"add_ideas": ideas}, source=SOURCE)
            stored = True
        except Exception:
            pass
    return {"ideas": ideas, "stored": stored,
            "note": "Saved to the next run's ideas." if stored else "Not saved: Research's set_next_run is not installed."}


@hub.tool("propose_reels", "Idea cards for new reels from the brand's topics, the more-of / less-of training topics "
          "and today's trends, spread over the enabled styles by the style mix. Saved into the next run's ideas when "
          "Research is installed. Each card says why. Make one with create_reel(format, style, title, hook).",
          {"count": {"type": "integer", "minimum": 1, "maximum": 12}, "save": {"type": "boolean"}})
def propose_reels(a):
    return propose(a)


def queue(a):
    ids = a.get("ids") or []
    if isinstance(ids, str):
        ids = [x for x in re.split(r"[\s,]+", ids) if x]
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        raise bad("ids must be a list of reel ids in posting order")
    mode = _choice(a.get("mode") or "replace", "mode", ["replace", "append", "remove"])
    known = {r["id"]: r for r in _reels()}
    missing = [x for x in ids if x not in known]
    if missing:
        raise bad(f"no reels {', '.join(missing)}; list_reels shows the ids")
    posted = [x for x in ids if known[x].get("status") == "posted"]
    if posted and mode != "remove":
        raise bad(f"already posted: {', '.join(posted)}; only unposted reels can be queued")
    current = [r["id"] for r in sorted(known.values(), key=lambda r: r.get("queue") or 0) if r.get("queue")]
    order = ids if mode == "replace" else [x for x in current if x not in ids] + (ids if mode == "append" else [])
    order = list(dict.fromkeys(order))

    def go(rs):
        for r in rs or []:
            r["queue"] = order.index(r["id"]) + 1 if r.get("id") in order else None
        return rs or []
    hub.store().update("reels", go, [])
    rows = [{"queue": i + 1, "id": x, "title": known[x].get("title"), "status": known[x].get("status")}
            for i, x in enumerate(order)]
    not_ready = [x["id"] for x in rows if x["status"] != "rendered"]
    return {"queue": rows, "note": f"Not rendered yet: {', '.join(not_ready)}" if not_ready else "All rendered."}


@hub.tool("queue_reels", "Set the posting order. mode replace (default: these ids, in this order, are the queue), "
          "append (add to the end) or remove. Grow posts from the front. Returns the queue.",
          {"ids": {"type": "array", "items": {"type": "string"}},
           "mode": {"type": "string", "enum": ["replace", "append", "remove"]}}, required=["ids"], writes=True)
def queue_reels(a):
    return queue(a)


# ---------- styles ----------

def save_style_(a):
    styles, msgs = _all_styles(), []
    if a.get("mix"):
        mix = _choice(a["mix"], "mix", list(cat.MIX), empty_ok=False)
        hub.store().update("styles", lambda s: {**(s or {}), "mix": mix})
        msgs.append(f"Style mix is {mix}.")
    sid = _text(a.get("id"), "id", 60)
    if "enabled" in a and not a.get("name"):
        if sid not in styles:
            raise bad(f"no style {sid!r}; list_styles shows the ids")
        on = bool(a["enabled"])
        hub.store().update("styles", lambda s: {**(s or {}), "enabled": {**((s or {}).get("enabled") or {}), sid: on}})
        msgs.append(f"{styles[sid]['name']} is {'on' if on else 'off'}.")
    if a.get("name") or a.get("description"):
        name, desc = _text(a.get("name"), "name", 60), _text(a.get("description"), "description", 600)
        base = _text(a.get("base"), "base", 60)
        if not name or not desc:
            raise bad("a new style needs a name and a description of how it looks and sounds")
        if base not in styles or styles[base].get("custom"):
            raise bad("base must be a built-in style id (list_styles) that renders the new style")
        rules = a.get("rules") or []
        rules = [x.strip() for x in (rules.splitlines() if isinstance(rules, str) else rules) if str(x).strip()]
        if len(rules) > 20 or any(len(str(x)) > 200 for x in rules):
            raise bad("at most 20 rules, each under 200 characters")
        sid = sid or "my-" + hub.slug(name)
        if sid in styles and not styles[sid].get("custom"):
            raise bad(f"{sid!r} is a built-in style; give the new style another name")
        row = {"id": sid, "name": name, "description": desc, "base": base, "rules": [str(x) for x in rules],
               "created": now()}
        hub.store().update("styles", lambda s: {**(s or {}), "custom": [c for c in (s or {}).get("custom") or []
                                                                         if c["id"] != sid] + [row]})
        msgs.append(f"Saved style {name} ({sid}), rendered by {styles[base]['name']}.")
    if not msgs:
        raise bad("give mix, or id + enabled, or name + description + base for a new style")
    return {"done": " ".join(msgs), "id": sid or None}


@hub.tool("save_style", "Make or change a custom style from a description (name, description, base = the built-in "
          "style that renders it, rules: what to always/never do). Also switches any style on or off (id + enabled) "
          "and sets the style mix (proven, balanced, experimental).",
          {"id": {"type": "string"}, "name": {"type": "string"}, "description": {"type": "string"},
           "base": {"type": "string"}, "rules": {"type": "array", "items": {"type": "string"}},
           "enabled": {"type": "boolean"}, "mix": {"type": "string", "enum": list(cat.MIX)}}, writes=True)
def save_style(a):
    return save_style_(a)


def delete_style_(a):
    sid = _text(a.get("id"), "id", 60)
    st = _styles_state()
    if not any(c["id"] == sid for c in st["custom"]):
        raise bad(f"{sid!r} is not one of your styles; only styles made with save_style can be deleted", 404)
    hub.store().update("styles", lambda s: {**(s or {}), "custom": [c for c in (s or {}).get("custom") or [] if c["id"] != sid],
                                            "enabled": {k: v for k, v in ((s or {}).get("enabled") or {}).items() if k != sid}})
    return {"deleted": sid}


@hub.tool("delete_style", "Delete one of your own styles (made with save_style). Reels that used it keep their content.",
          {"id": {"type": "string"}}, required=["id"], writes=True)
def delete_style(a):
    return delete_style_(a)


@hub.tool("list_styles", "Every style: id, name, kind (text, drawn, clip, custom), description, which preset renders it "
          "and whether that renderer is installed, on/off, proven or new, best format, and posted results (posts, "
          "average views, stayed, rank). Plus the style mix and the share of reels it gives proven styles.",
          {"kind": {"type": "string"}, "enabled": {"type": "boolean"}})
def list_styles(a):
    v = styles_view(full=False)
    if a.get("kind"):
        v["styles"] = [s for s in v["styles"] if s["kind"] == a["kind"]]
    if "enabled" in a:
        v["styles"] = [s for s in v["styles"] if s["enabled"] == bool(a["enabled"])]
    return v


# ---------- campaigns ----------

def _campaigns():
    return hub.store().get("campaigns", []) or []


def _submissions():
    return hub.store().get("submissions", []) or []


def _url(v, key, required=False):
    v = _text(v, key, 1000)
    if v and not re.fullmatch(r"https://\S+", v):
        raise bad(f"{key} must be a full https:// link")
    if required and not v:
        raise bad(f"{key} is missing: paste the link")
    return v


def _tags(v):
    items = re.split(r"[\s,]+", v) if isinstance(v, str) else (v or [])
    if not isinstance(items, list):
        raise bad("tags must be a list like [\"#ad\", \"@brand\"]")
    return list(dict.fromkeys(str(t).strip() for t in items if str(t).strip()))[:30]


def save_campaign_(a):
    cid = _text(a.get("id"), "id", 60)
    old = next((c for c in _campaigns() if c["id"] == cid), None) if cid else None
    if cid and not old:
        raise bad(f"no campaign {cid}; list_campaigns shows the ids", 404)
    merged = {**(old or {}), **{k: v for k, v in a.items() if k != "id"}}
    c = {"id": cid or hub.new_id("camp"), "name": _text(merged.get("name"), "name", 120),
         "url": _url(merged.get("url"), "url"), "platform": _choice(merged.get("platform") or "any", "platform", cat.PLATFORMS),
         "rate": _num(merged.get("rate"), "rate (dollars per 1,000 views)", 0, 10000, 0),
         "tags": _tags(merged.get("tags")), "rules": _text(merged.get("rules"), "rules", 4000),
         "status": _choice(merged.get("status") or "active", "status", cat.CAMPAIGN_STATUS),
         "created": (old or {}).get("created") or now()}
    if not c["name"]:
        raise bad("a campaign needs a name")
    hub.store().update("campaigns", lambda cs: [x for x in cs or [] if x["id"] != c["id"]] + [c], [])
    return c


@hub.tool("save_campaign", "Add or change a paid clipping campaign (Content Rewards, Whop): name, url, platform, rate "
          "in dollars per 1,000 views, required tags, rules, status (active, paused, ended). Give id to change one.",
          {"id": {"type": "string"}, "name": {"type": "string"}, "url": {"type": "string"},
           "platform": {"type": "string", "enum": cat.PLATFORMS}, "rate": {"type": "number"},
           "tags": {"type": "array", "items": {"type": "string"}}, "rules": {"type": "string"},
           "status": {"type": "string", "enum": cat.CAMPAIGN_STATUS}}, writes=True)
def save_campaign(a):
    return save_campaign_(a)


def _campaign(ref):
    ref = _text(ref, "campaign", 120)
    c = next((c for c in _campaigns() if c["id"] == ref or c["name"].lower() == ref.lower()), None)
    if not c:
        raise bad(f"no campaign {ref!r}; list_campaigns shows them", 404)
    return c


def record(a):
    c = _campaign(a.get("campaign"))
    url = _url(a.get("url"), "url", required=True)
    old = next((s for s in _submissions() if s["campaign"] == c["id"] and s["url"] == url), None)
    s = {**(old or {}), "id": (old or {}).get("id") or hub.new_id("sub"), "campaign": c["id"], "url": url,
         "post": _text(a.get("post", (old or {}).get("post")), "post", 80) or None,
         "at": int(_num(a.get("at"), "at", 0, 4e9, (old or {}).get("at") or now())),
         "views": int(_num(a.get("views"), "views", 0, 1e12, (old or {}).get("views") or 0)),
         "status": _choice(a.get("status") or (old or {}).get("status") or "pending", "status", cat.SUBMISSION_STATUS)}
    hub.store().update("submissions", lambda ss: [x for x in ss or [] if x.get("id") != s["id"]] + [s], [])
    return {**s, "earned": round(s["views"] / 1000 * (c.get("rate") or 0), 2), "campaign_name": c["name"]}


@hub.tool("record_submission", "Record a video submitted to a campaign, or update its views and status (pending, "
          "approved, paid, rejected). The same campaign + url updates the same submission.",
          {"campaign": {"type": "string", "description": "campaign id or name"}, "url": {"type": "string"},
           "post": {"type": "string"}, "views": {"type": "integer"},
           "status": {"type": "string", "enum": cat.SUBMISSION_STATUS}}, required=["campaign", "url"], writes=True)
def record_submission(a):
    return record(a)


def campaigns_view(status=""):
    subs = _submissions()
    rows = []
    for c in sorted(_campaigns(), key=lambda c: -(c.get("created") or 0)):
        if status and c.get("status") != status:
            continue
        mine = [s for s in subs if s["campaign"] == c["id"]]
        views = sum(s.get("views") or 0 for s in mine)
        rows.append({**c, "submissions": len(mine), "views": views,
                     "earned": round(views / 1000 * (c.get("rate") or 0), 2)})
    rates = {c["id"]: c.get("rate") or 0 for c in _campaigns()}
    names = {c["id"]: c["name"] for c in _campaigns()}
    out_subs = [{**s, "campaign_name": names.get(s["campaign"], s["campaign"]),
                 "earned": round((s.get("views") or 0) / 1000 * rates.get(s["campaign"], 0), 2)}
                for s in sorted(subs, key=lambda s: -(s.get("at") or 0))]
    return {"campaigns": rows, "submissions": out_subs}


@hub.tool("list_campaigns", "Paid clipping campaigns with their submissions, views and estimated earnings.",
          {"status": {"type": "string", "enum": cat.CAMPAIGN_STATUS}})
def list_campaigns(a):
    return campaigns_view(_text(a.get("status"), "status", 20))


# ---------- routes for the pages (reads and autosave stay out of the feed) ----------

RENDER_TOOLS = ("list_presets", "preview_reel", "render_reel", "render_cover", "render_image", "render_slides",
                "render_thumbnail", "save_account", "set_next_run")


def _accounts():
    return [{k: a.get(k) for k in ("id", "handle", "streamers", "clip_range", "styles", "status")}
            for a in hub.store().get("accounts", []) or []]


@hub.route("GET", "/api/make/catalog")
def r_catalog(req):
    st = hub.store()
    return {"formats": list_formats({})["formats"], "hook_styles": cat.HOOK_STYLES, "music": cat.MUSIC, "sfx": cat.SFX,
            "presets": _presets(), "tools": [t for t in RENDER_TOOLS if t in hub.TOOLS], "accounts": _accounts(),
            "covers_custom": bool(((st.get("settings") or {}).get("covers") or {}).get("custom")),
            "platforms": cat.PLATFORMS, **styles_view()}


@hub.route("GET", "/api/make/reels")
def r_reels(req):
    return query_reels(req.query)


@hub.route("POST", "/api/make/reels")
def r_create(req):
    r = create(req.body)
    hub.emit(f"Started reel \"{r['title']}\" ({r['style']})", "make", SOURCE, reel=r["id"])
    return r


@hub.route("GET", "/api/make/reels/{id}")
def r_get(req):
    return _find(req.params["id"])


@hub.route("POST", "/api/make/reels/{id}")
def r_update(req):
    return update({**req.body, "id": req.params["id"]})


@hub.route("POST", "/api/make/reels/{id}/duplicate")
def r_duplicate(req):
    r = duplicate({"id": req.params["id"]})
    hub.emit(f"Copied reel \"{r['title']}\"", "make", SOURCE, reel=r["id"])
    return r


@hub.route("POST", "/api/make/reels/{id}/variants")
def r_variants(req):
    made = variants({**req.body, "id": req.params["id"]})
    hub.emit(f"Made {len(made)} openings to test for \"{_find(req.params['id']).get('title')}\"", "make", SOURCE)
    return made


@hub.route("DELETE", "/api/make/reels/{id}")
def r_delete(req):
    out = delete({"id": req.params["id"], "confirm": req.body.get("confirm") is True})
    if isinstance(out, str):
        raise bad(out, 409)
    hub.emit(f"Deleted reel \"{out['title']}\"", "make", SOURCE)
    return out


@hub.route("POST", "/api/make/queue")
def r_queue(req):
    return queue(req.body)


@hub.route("POST", "/api/make/styles")
def r_styles(req):
    out = save_style_(req.body)
    hub.emit(out["done"], "make", SOURCE)
    return {**out, **styles_view()}


@hub.route("DELETE", "/api/make/styles/{id}")
def r_style_delete(req):
    out = delete_style_({"id": req.params["id"]})
    hub.emit(f"Deleted style {out['deleted']}", "make", SOURCE)
    return out


@hub.route("POST", "/api/make/clip-accounts")
def r_clip_accounts(req):
    """Streamers and clip range for the clip style are the account's (Grow's); written through its save_account."""
    if "save_account" not in hub.TOOLS:
        raise bad("Accounts belong to Grow, which is not installed yet; streamers can be set once it is.", 409)
    aid = _text(req.body.get("id"), "id", 80)
    acc = next((a for a in hub.store().get("accounts", []) or [] if a.get("id") == aid), None)
    if not acc:
        raise bad(f"no account {aid}", 404)
    raw = req.body.get("streamers") or ""
    raw = ",".join(map(str, raw)) if isinstance(raw, list) else raw
    streamers = [s.lower() for s in re.split(r"[\s,]+", _text(raw, "streamers", 1000)) if s]
    if any(not re.fullmatch(r"[a-z0-9_]{2,25}", s) for s in streamers):
        raise bad("streamers are Twitch or Kick logins: letters, numbers and _ only, separated by commas")
    rng = _choice(req.body.get("clip_range") or acc.get("clip_range") or "day", "clip range", ["day", "week"])
    hub.call_tool("save_account", {**acc, "streamers": streamers, "clip_range": rng}, source=SOURCE)
    return {"id": aid, "streamers": streamers, "clip_range": rng}


@hub.route("POST", "/api/make/covers")
def r_covers(req):
    on = bool(req.body.get("custom"))
    hub.store().update("settings", lambda s: {**(s or {}), "covers": {**((s or {}).get("covers") or {}), "custom": on}})
    hub.emit(f"Custom covers on posts {'on' if on else 'off'}", "make", SOURCE)
    return {"custom": on}


@hub.route("GET", "/api/make/campaigns")
def r_campaigns(req):
    return campaigns_view(req.query.get("status", ""))


@hub.route("POST", "/api/make/campaigns")
def r_campaign_save(req):
    c = save_campaign_(req.body)
    hub.emit(f"Saved campaign {c['name']}", "make", SOURCE)
    return c


@hub.route("DELETE", "/api/make/campaigns/{id}")
def r_campaign_delete(req):
    c = _campaign(req.params["id"])
    hub.store().update("campaigns", lambda cs: [x for x in cs or [] if x["id"] != c["id"]], [])
    hub.store().update("submissions", lambda ss: [s for s in ss or [] if s.get("campaign") != c["id"]], [])
    hub.emit(f"Deleted campaign {c['name']}", "make", SOURCE)
    return {"deleted": c["id"]}


@hub.route("POST", "/api/make/submissions")
def r_submission(req):
    s = record(req.body)
    hub.emit(f"Submission for {s['campaign_name']}: {s['views']:,} views", "make", SOURCE)
    return s


@hub.route("DELETE", "/api/make/submissions/{id}")
def r_submission_delete(req):
    sid = req.params["id"]
    if not any(s.get("id") == sid for s in _submissions()):
        raise bad(f"no submission {sid}", 404)
    hub.store().update("submissions", lambda ss: [s for s in ss or [] if s.get("id") != sid], [])
    return {"deleted": sid}
