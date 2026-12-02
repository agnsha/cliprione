"""Long videos (16:9, YouTube): outline -> chapters with a script each -> a voice per chapter -> render with the longform
style (chapter cards, the user's pictures or clips, narration captions, a progress bar per chapter). Store key long_videos."""
import os, time
import hub

CARD = 2.1  # seconds the chapter title card holds before the narration starts
STYLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "styles")


def _all():
    return hub.store().get("long_videos", [])


def _get(vid):
    v = next((x for x in _all() if x["id"] == vid), None)
    if not v:
        raise hub.HttpError(404, f"no long video {vid}; list_long_videos shows the ids")
    return v


def _put(v):
    v["updated"] = int(time.time())
    hub.store().update("long_videos", lambda a: [v if x["id"] == v["id"] else x for x in (a or [])] if any(x["id"] == v["id"] for x in (a or [])) else (a or []) + [v])
    return v


def _out_dir():
    d = os.path.join(hub.workspace_dir(), "out", "long")
    os.makedirs(d, exist_ok=True)
    return d


@hub.tool("list_long_videos", "Every 16:9 long video: id, title, status, chapters, length, video file.")
def list_long_videos(args):
    return [{"id": v["id"], "title": v.get("title"), "status": v.get("status"), "chapters": len(v.get("chapters", [])),
             "seconds": v.get("duration"), "video": v.get("video"), "thumbnail": v.get("thumbnail")} for v in _all()]


@hub.tool("get_long_video", "One long video with its outline, chapters, scripts and voice status.", {"id": {"type": "string"}}, required=["id"])
def get_long_video(args):
    return _get(args.get("id"))


@hub.tool("save_long_video", "Create or update a long video. chapters: [{title, script, media: [image or clip paths]}]. "
          "Changing a chapter's script drops its voice so it is narrated again.",
          {"id": {"type": "string"}, "title": {"type": "string"}, "description": {"type": "string"}, "outline": {"type": "string"},
           "chapters": {"type": "array", "items": {"type": "object"}}, "style": {"type": "string"},
           "look": {"type": "string", "enum": ["doc", "paper"]}, "voice": {"type": "object"}, "thumbnail_text": {"type": "string"}},
          writes=True)
def save_long_video(args):
    old = _get(args["id"]) if args.get("id") else {"id": hub.new_id("long"), "created": int(time.time()), "status": "draft", "chapters": []}
    v = dict(old)
    for k in ("title", "description", "outline", "look", "voice", "thumbnail_text"):
        if k in args:
            v[k] = args[k]
    style = args.get("style", v.get("style", "longform"))
    if not os.path.isfile(os.path.join(STYLES, style, "index.html")):
        raise hub.HttpError(400, f"no style {style}; use longform")
    v["style"] = style
    if "chapters" in args:
        if not isinstance(args["chapters"], list):
            raise hub.HttpError(400, "chapters is a list of {title, script, media}")
        prev = {c.get("id"): c for c in old.get("chapters", [])}
        chs = []
        for c in args["chapters"]:
            if not isinstance(c, dict):
                raise hub.HttpError(400, "each chapter is {title, script, media}")
            p = prev.get(c.get("id"), {})
            ch = {"id": c.get("id") or hub.new_id("ch"), "title": str(c.get("title") or "").strip(), "script": str(c.get("script") or "").strip(),
                  "media": [m for m in (c.get("media") or []) if isinstance(m, str) and m]}
            missing = [m for m in ch["media"] if not os.path.isfile(m)]
            if missing:
                raise hub.HttpError(400, f"no file at {missing[0]}; pick pictures or clips that exist")
            if p.get("voice") and p.get("script") == ch["script"]:
                ch["voice"] = p["voice"]
            chs.append(ch)
        v["chapters"] = chs
    if not v.get("title"):
        raise hub.HttpError(400, "give the long video a title")
    if v.get("status") in ("rendered",) and "chapters" in args:
        v["status"] = "draft"
    return _put(v)


@hub.tool("delete_long_video", "Delete a long video (its rendered files stay on disk).", {"id": {"type": "string"}}, required=["id"], writes=True)
def delete_long_video(args):
    _get(args.get("id"))
    hub.store().update("long_videos", lambda a: [x for x in (a or []) if x["id"] != args["id"]])
    return {"deleted": args["id"]}


@hub.tool("narrate_long_video", "Speak every chapter's script with the video's voice (or the default voice). Chapters already "
          "narrated with the same script are kept.", {"id": {"type": "string"}, "force": {"type": "boolean"}}, required=["id"], writes=True)
def narrate_long_video(args):
    v = _get(args.get("id"))
    if "synthesize_voice" not in hub.TOOLS:
        raise hub.HttpError(503, "the voice engine is not loaded yet; check Help for features that failed to load")
    if not any(c["script"] for c in v["chapters"]):
        raise hub.HttpError(400, "write a script in at least one chapter first")
    voice = v.get("voice") or {}
    done = 0
    for c in v["chapters"]:
        if not c["script"] or (c.get("voice") and not args.get("force")):
            continue
        r = hub.call_tool("synthesize_voice", {"text": c["script"], **{k: voice[k] for k in ("engine", "voice", "speed") if voice.get(k)}}, "Long videos")
        c["voice"] = {"path": r["path"], "duration": r["duration"], "words": [_word(w) for w in r.get("words") or []]}
        done += 1
    v["status"] = "narrated"
    _put(v)
    hub.emit(f"Narrated {done} chapter(s) of {v['title']}", "make", "Long videos")
    return {"id": v["id"], "narrated": done, "seconds": round(sum(CARD + c.get("voice", {}).get("duration", 0) for c in v["chapters"]), 1)}


def _word(w):
    if isinstance(w, dict):
        return {"w": w.get("w") or w.get("word") or "", "start": float(w["start"]), "end": float(w["end"])}
    return {"w": w[2], "start": float(w[0]), "end": float(w[1])}  # (start, end, text)


def build_reel(v):
    """The longform reel: a chapter card, then the chapter's narration as one beat; audio tracks for the voices."""
    t, beats, chapters, audio = 0.0, [], [], []
    for c in v["chapters"]:
        start = t
        voice = c.get("voice")
        words = (c["script"] or c["title"]).split()
        dur = voice["duration"] if voice else max(2.0, len(words) * 0.38)
        b = {"text": c["script"] or c["title"], "say": c["script"], "start": t + CARD, "end": t + CARD + dur, "visual": ""}
        if voice:
            b["words"] = [{"w": w["w"], "start": w["start"] + t + CARD, "end": w["end"] + t + CARD} for w in voice["words"]]
            audio.append({"path": voice["path"], "at": t + CARD, "gain": 1.0})
        beats.append(b)
        t += CARD + dur + 0.6
        chapters.append({"title": c["title"], "start": round(start, 3), "end": round(t, 3), "media": c["media"]})
    reel = {"id": v["id"], "w": 1920, "h": 1080, "fps": 30, "duration": t, "title": v.get("title"), "hook": "", "beats": beats,
            "fields": {"look": v.get("look") or "doc", "chapters": chapters}, "captions": True, "brand": {"name": ""}, "end_card": None}
    return reel, audio


@hub.tool("render_long_video", "Render the long video to a 1920x1080 MP4 in the background (render lane). Narrate first for sound.",
          {"id": {"type": "string"}}, required=["id"], writes=True)
def render_long_video(args):
    v = _get(args.get("id"))
    if not v["chapters"]:
        raise hub.HttpError(400, "add at least one chapter before rendering")
    reel, audio = build_reel(v)
    out = os.path.join(_out_dir(), f"{hub.slug(v['title'])}_{v['id'][-6:]}.mp4")

    def go():
        import render_html
        v["status"] = "rendering"
        _put(v)
        try:
            render_html.video(v.get("style") or "longform", reel, out, w=1920, h=1080, fps=30, audio=audio,
                              progress=lambda i, n, s: i % 300 == 0 and hub.job_log(f"{v['title']}: frame {i}/{n}", "render"))
        except Exception:
            v["status"] = "failed"
            _put(v)
            raise
        v.update(status="rendered", video=out, duration=round(reel["duration"], 1))
        _put(v)
        hub.emit(f"Long video rendered: {v['title']}", "make", "Long videos", path=out)

    if not hub.start_job(f"Render {v['title']}", go, lane="render"):
        raise hub.HttpError(409, "another render is running; try again when it finishes")
    return {"id": v["id"], "rendering": True, "out": out, "seconds": round(reel["duration"], 1)}


@hub.tool("preview_long_video", "Stills of the long video (a frame from each chapter) to check before rendering.",
          {"id": {"type": "string"}}, required=["id"])
def preview_long_video(args):
    import render_html
    v = _get(args.get("id"))
    if not v["chapters"]:
        raise hub.HttpError(400, "add at least one chapter first")
    reel, _ = build_reel(v)
    times = [c["start"] + CARD + 1.0 for c in reel["fields"]["chapters"]][:6]
    shots, _ = render_html.stills(v.get("style") or "longform", reel, times, os.path.join(_out_dir(), v["id"] + "_preview"), w=1920, h=1080, scale=0.33)
    return {"stills": shots}


@hub.tool("long_video_thumbnail", "A 1280x720 thumbnail for a long video (needs the render feature's render_thumbnail).",
          {"id": {"type": "string"}, "text": {"type": "string", "description": "star one word: *like this*"}}, required=["id"], writes=True)
def long_video_thumbnail(args):
    v = _get(args.get("id"))
    if "render_thumbnail" not in hub.TOOLS:
        raise hub.HttpError(503, "thumbnails need the render feature, which is not loaded; see Help")
    text = args.get("text") or v.get("thumbnail_text") or v["title"]
    pic = next((m for c in v["chapters"] for m in c["media"] if not m.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))), None)
    clip = next((m for c in v["chapters"] for m in c["media"] if m.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))), None)
    a = {"text": text, "id": v["id"]}
    if pic:
        a["image"] = pic
    elif clip or v.get("video"):
        a["video"], a["t"] = clip or v["video"], 4.0
    r = hub.call_tool("render_thumbnail", a, "Long videos")
    v.update(thumbnail=r.get("thumbnail"), thumbnail_text=text)
    _put(v)
    return {"thumbnail": v["thumbnail"]}
