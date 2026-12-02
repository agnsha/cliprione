"""render_reel and preview_reel: a Reel from the store -> the style's reel JSON (beat times and words from the voice),
the frames from render_html, and the mix (voice on top, real effects, the music bed low and ducked).
Clip reels go through the reel kit (engine/kit/clip.py) instead."""
import hashlib, json, os, shutil, subprocess, sys, threading, time
import hub
import core  # Research's media helpers, used read-only (facecam boxes, durations)
import render_html
from . import presets, sound, voice

KIT = core.KIT
GAP = 0.14         # breath between two voiced beats
END_CARD = 2.0     # seconds the end card holds
TAIL = 0.45        # after the last word, so the reel does not end mid-breath
NOWIN = 0x08000000 if os.name == "nt" else 0


def out_dir(*sub):
    d = os.path.join(hub.workspace_dir(), "out", *sub)
    os.makedirs(d, exist_ok=True)
    return d


def get_reel(rid):
    if not rid or not isinstance(rid, str):
        raise hub.HttpError(400, "give the reel id (list_reels shows them)")
    for r in hub.store().get("reels", []):
        if r.get("id") == rid:
            return r
    raise hub.HttpError(404, f"no reel {rid}; list_reels shows the reels in this workspace")


def save_reel(rid, **changes):
    """Render's own keys on the reel (video, square, duration, status, cover...). "updated" stays Make's: it marks edits."""
    hub.store().update("reels", lambda rs: [dict(r, **changes) if r.get("id") == rid else r for r in rs or []], [])


def style_of(reel):
    return reel.get("style") or reel.get("preset") or ""


def signature(reel):
    keep = {k: reel.get(k) for k in ("style", "preset", "fields", "beats", "hook", "hook_style", "title", "voice", "music")}
    return hashlib.sha1(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def voice_of(reel):
    d = voice.settings()["default"]
    v = reel.get("voice") or {}
    if isinstance(v, str):
        v = {"engine": "none"} if v == "none" else {"voice": v}
    return {"engine": v.get("engine") or d["engine"], "voice": v.get("voice") or d["voice"],
            "speed": v.get("speed") or d["speed"]}


# ---------- the reel JSON a style page gets ----------

def build(reel, w=None, h=None, voice_mode="full"):
    """-> (style id, reel JSON for setup(), audio tracks, timing). voice_mode: full (speak missing lines), cached (use
    what was spoken before, estimate the rest: fast previews), none (estimate everything)."""
    sid = style_of(reel)
    spec = presets.get(sid)
    if spec.get("kind") == "clip":
        raise hub.HttpError(400, "clip reels render through the reel kit, not a style page")
    beats_in = [b for b in reel.get("beats") or [] if isinstance(b, dict)]
    if not beats_in:
        raise hub.HttpError(400, "this reel has no beats yet: add at least one beat with text (and a voice line)")
    fields = presets.field_values(spec, reel.get("fields"))
    v = voice_of(reel)
    voiced = bool(spec.get("voice", True)) and v["engine"] != "none" and fields.get("voice", True) is not False
    # no voice line of its own: the beat's text is read, its " | " parts as a pause
    lines = [(b.get("say") or (b.get("text") or "").replace("|", ",") or "").strip() if voiced else "" for b in beats_in]
    spoken = [None] * len(lines)
    timing = "silent"
    if voiced and any(lines):
        if voice_mode == "full":
            spoken = voice.synthesize_many(lines, v["engine"], v["voice"], v["speed"])
            timing = "voice"
        elif voice_mode == "cached":
            voice.check(v["engine"], v["voice"], v["speed"])
            spoken = [voice.cached(t, v["engine"], v["voice"], v["speed"]) if t else None for t in lines]
            timing = "voice" if all(s or not t for s, t in zip(spoken, lines)) else "estimated"
        else:
            timing = "estimated"
    silent_total = float(fields.get("duration") or reel.get("duration") or 0) if timing == "silent" else 0
    untimed = [b for b in beats_in if not b.get("seconds")]
    even = (silent_total - sum(float(b.get("seconds") or 0) for b in beats_in)) / len(untimed) if silent_total and untimed else 0
    beats, at, audio = [], float(spec.get("lead_in", 0.0)), []
    for i, (b, line, sp) in enumerate(zip(beats_in, lines, spoken)):
        hold = float(b.get("seconds") or 0)
        if line and sp:
            words = [{"w": x["w"], "start": round(at + x["start"], 3), "end": round(at + x["end"], 3)} for x in sp["words"]]
            dur = max(sp["duration"] + GAP, hold, 1.0)
            _, rms = sound.levels(sp["path"])
            audio.append({"path": sp["path"], "at": round(at, 3), "gain": round(min(4.0, 10 ** ((-18 - rms) / 20)), 3),
                          "role": "voice"})
        elif line:  # voiced reel, line not spoken yet (preview): an even talking pace
            words = voice.estimate(line, at)
            dur = max((words[-1]["end"] - at) + GAP if words else 1.0, hold, 1.0)
        else:
            dur = hold or even or float(spec.get("beat_seconds", 3.0))
            txt = (b.get("text") or "").replace("|", " ")
            words = voice.estimate(txt, at, wps=len(txt.split()) / max(0.5, dur * 0.8)) if txt.split() else []
        beats.append({"text": b.get("text") or "", "say": line, "start": round(at, 3), "end": round(at + dur, 3),
                      "visual": b.get("visual") or "", "sfx": b.get("sfx"), "words": words})
        at += dur
    end_card = None
    if spec.get("end_card") and fields.get("end_card", True) is not False:
        end_card = {"title": fields.get("end_title") or reel.get("title") or "", "cta": fields.get("cta") or "Follow for more"}
    duration = round(at + (END_CARD if end_card else TAIL), 3)
    W, H = presets.size(spec)
    brand = hub.store().get("brand") or {}
    rj = {"id": reel.get("id") or "reel", "w": w or W, "h": h or H, "fps": 30, "duration": duration,
          "title": reel.get("title") or "", "hook": reel.get("hook") or reel.get("title") or "",
          "hook_style": reel.get("hook_style") or "", "fields": fields,
          "theme": fields.get("theme") if fields.get("theme") in ("dark", "light") else "dark",
          "beats": beats, "captions": fields.get("captions", True) is not False, "brand": {"name": brand.get("name") or ""},
          "end_card": end_card}
    audio += effects(spec, fields, rj)
    bed = sound.music(reel.get("music") or fields.get("music"), duration)
    if bed:
        audio.append(bed)
    if fields.get("ambience"):
        amb = sound.pick("ambience", rj["id"], hint=str(fields["ambience"]))
        if amb:
            audio.append({**amb, "loop": True, "fade_in": 0.6, "fade_out": 1.0})
    return sid, rj, audio, timing


def effects(spec, fields, rj):
    """Real recorded effects: the style's opening hit, one per beat change (or what the beat asks for), the end card.
    Placed just before the beat so they lead into it instead of sitting on a word."""
    if fields.get("sfx", True) is False:
        return []
    plan = {"open": "hit", "beat": "whoosh", "end": "ding", **(spec.get("sfx") or {})}
    seed, out = rj["id"], []

    def add(kind, at, n):
        e = sound.effect(kind, seed, n)
        if e:
            out.append({**e, "at": round(max(0.0, at), 3)})
    if plan.get("open"):
        add(plan["open"], 0.0, 0)
    for i, b in enumerate(rj["beats"]):
        want = b.get("sfx")
        if want is None:
            want = plan.get("beat") if i else None
        elif want is True:
            want = plan.get("beat") or "whoosh"
        if want:
            add(want, b["start"] - (0.12 if i else 0), i + 1)
    if rj.get("end_card") and plan.get("end"):
        add(plan["end"], rj["beats"][-1]["end"], 99)
    return out


# ---------- rendering ----------

def square_from(vertical, out):
    """1080x1080 for X: the vertical picture in the middle on a blurred, darkened fill of itself."""
    fc = ("[0:v]split[a][b];[a]scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080,boxblur=40:2,"
          "eq=brightness=-0.12:saturation=1.1[bg];[b]scale=-2:1080:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:0,setsar=1[v]")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vertical, "-filter_complex", fc, "-map", "[v]", "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "copy",
                        "-movflags", "+faststart", out], capture_output=True, text=True, creationflags=NOWIN)
    if p.returncode != 0:
        raise RuntimeError("square version failed: " + p.stderr[-300:])
    return out


def _progress(label):
    marks = set()

    def cb(i, n, started):
        pct = int(100 * i / max(1, n))
        step = pct // 20 * 20
        if step not in marks and (step or i == 0):
            marks.add(step)
            took = time.time() - started
            eta = f", about {int(took / max(i, 1) * (n - i))} s left" if 0 < i < n else ""
            hub.job_log(f"{label}: frames {step}%{eta}", "render")
    return cb


def render_style(reel):
    sid, rj, audio, timing = build(reel, voice_mode="full")
    n_voice = sum(1 for a in audio if a.get("role") == "voice")
    hub.job_log(f"{reel.get('title') or reel['id']}: {n_voice} voice lines, {len(rj['beats'])} beats, "
                f"{rj['duration']:.1f} s in style {sid}", "render")
    out = os.path.join(out_dir(), reel["id"] + ".mp4")
    w, h = rj["w"], rj["h"]
    _, dur = render_html.video(sid, rj, out, w, h, rj["fps"], audio, _progress(reel.get("title") or reel["id"]))
    effects_used = [os.path.basename(a["path"]) for a in audio if a.get("role") == "sfx"]
    bed = next((a.get("name") for a in audio if a.get("role") == "music"), None)
    return out, dur, {"effects": effects_used, "music": bed, "timing": timing}


def render_clip(reel):
    """Through the reel kit: recipe in our data folder, kit/clip.py renders, the result moves into the workspace."""
    f = presets.field_values(presets.CLIP, reel.get("fields"))
    src = f.get("file") or ""
    if not src or not os.path.isfile(src):
        raise hub.HttpError(400, "this clip reel has no video file: save the clip first (save_clip) or set fields.file")
    full = core.duration(src)
    start = max(0.0, float(f.get("start") or 0))
    end = float(f.get("end") or 0) or min(full, start + 59.0)
    end = min(end, full)
    if end - start < 2:
        raise hub.HttpError(400, f"the clip part is {end - start:.1f} s long; set start/end at least 2 s apart")
    layout, cam, game = f.get("layout") or "full", f.get("cam"), f.get("game")
    if layout == "facecam" and not (cam and game):
        cam, game, _ = core.facecam(src)
        if not cam:
            layout = "full"
            hub.job_log("No webcam found in the clip: rendering one full 9:16 crop", "render")
    name = "cliprione_" + reel["id"]
    recipe = {"name": name, "file": os.path.abspath(src), "start": round(start, 2), "end": round(end, 2),
              "hook": reel.get("hook") or "", "layout": layout, "centre": float(f.get("centre") or 0.5),
              "captions": f.get("captions", True) is not False}
    if layout == "facecam":
        recipe.update(cam=cam, game=game)
    if f.get("question"):
        recipe["question"] = f["question"]
    whoosh = sound.pick("whoosh", reel["id"])
    if whoosh and f.get("sfx", True) is not False:
        recipe["sfx"] = [[whoosh["path"], 0.0]]
    rp = os.path.join(out_dir("recipes"), name + ".json")
    json.dump(recipe, open(rp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    hub.job_log(f"{reel.get('title') or reel['id']}: reel kit render ({layout}, {end - start:.1f} s)", "render")
    p = subprocess.run([sys.executable, os.path.join(KIT, "clip.py"), rp], cwd=KIT, env=core.kit_env(), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800, creationflags=NOWIN)
    made = os.path.join(core.kit_out(), name + ".mp4")
    for extra in ("_phone.mp4", ".ass"):
        try:
            os.remove(os.path.join(core.kit_out(), name + extra))
        except OSError:
            pass
    if p.returncode != 0 or not os.path.isfile(made):
        raise RuntimeError("the reel kit could not render this clip: " + (p.stderr or p.stdout)[-500:])
    out = os.path.join(out_dir(), reel["id"] + ".mp4")
    dur = end - start
    bed = sound.music(reel.get("music") or f.get("music"), dur)
    if bed:  # the stream's own sound stays on top; QKThr low underneath, dipping when the streamer talks
        render_html.mix(made, [{"path": made, "role": "voice"}, bed], dur, out, loudness=-14)
        os.remove(made)
    else:
        shutil.move(made, out)
    return out, dur, {"effects": [os.path.basename(whoosh["path"])] if whoosh else [], "music": bed and bed["name"],
                      "timing": "speech"}


def do_render(rid, shape):
    reel = get_reel(rid)
    before = reel.get("status") or "draft"
    save_reel(rid, status="rendering", render_error=None)
    started = time.time()
    try:
        sig = signature(reel)
        have = reel.get("video") and os.path.isfile(reel["video"]) and reel.get("render_sig") == sig
        if shape == "square" and have:
            out, dur, info = reel["video"], float(reel.get("duration") or core.duration(reel["video"])), {}
        else:
            kind = presets.get(style_of(reel)).get("kind")
            out, dur, info = (render_clip if kind == "clip" else render_style)(reel)
        changes = {"video": out, "duration": round(dur, 2), "status": "rendered", "render_sig": sig,
                   "rendered_at": int(time.time()), "render_info": info}
        if shape == "square":
            hub.job_log(f"{reel.get('title') or rid}: square 1080x1080 for X", "render")
            changes["square"] = square_from(out, os.path.join(out_dir(), rid + "_square.mp4"))
        took = time.time() - started
        changes["render_info"] = {**(info or reel.get("render_info") or {}), "seconds": round(took, 1),
                                  "per_second": round(took / max(dur, 0.1), 2)}
        save_reel(rid, **changes)
        hub.emit(f"Rendered {reel.get('title') or rid}: {dur:.1f} s in {took:.0f} s", "ok", "Render", reel=rid)
        return {**get_reel(rid), "took": round(took, 1)}
    except Exception as e:
        save_reel(rid, status=before if before != "rendering" else "draft", render_error=str(e)[:500])
        raise


@hub.tool("render_reel", "Render a reel to MP4: the voice for every beat, captions on the spoken words, real sound effects "
          "and the music bed low under it. shape vertical = 1080x1920 (saved as video), square = 1080x1080 for X "
          "(saved as square). Runs in the background unless wait is true.",
          {"id": {"type": "string"}, "shape": {"type": "string", "enum": ["vertical", "square"]},
           "wait": {"type": "boolean", "description": "true = return when the file is done"}},
          required=["id"], writes=True)
def render_reel(args):
    rid, shape = args.get("id"), args.get("shape") or "vertical"
    if shape not in ("vertical", "square"):
        raise hub.HttpError(400, "shape is vertical or square")
    reel = get_reel(rid)
    presets.get(style_of(reel))
    box, done = {}, threading.Event()

    def job():
        try:
            box["out"] = do_render(rid, shape)
        except Exception as e:
            box["err"] = e
            raise
        finally:
            done.set()
    if not hub.start_job(f"Render {reel.get('title') or rid}", job, lane="render"):
        busy = hub.JOBS.get("render", {}).get("name")
        raise hub.HttpError(409, f"a render is running ({busy}); try again when it finishes")
    if not args.get("wait"):
        return {"started": True, "id": rid, "shape": shape, "lane": "render",
                "note": "rendering in the background; the reel's status turns rendered when the file is done"}
    done.wait(1800)
    if "err" in box:
        e = box["err"]
        raise e if isinstance(e, hub.HttpError) else hub.HttpError(500, f"render failed: {e}")
    if "out" not in box:
        raise hub.HttpError(504, "the render is still going after 30 minutes; it keeps running in the background")
    r = box["out"]
    return {k: r.get(k) for k in ("id", "status", "video", "square", "duration", "render_info", "took")}


# ---------- previews ----------

def still_stretches(frames, min_len=3.0, changed=0.012):
    """Where the main picture (captions hidden) sits unchanged for more than min_len seconds. Each frame is compared
    with the first frame of its stretch, so a slow drift adds up and counts as movement."""
    import cv2
    out = []
    if not frames:
        return out
    t0, ref = frames[0]
    prev_t = t0
    for t, f in frames[1:]:
        if (cv2.absdiff(f, ref) > 16).mean() > changed:
            if prev_t - t0 >= min_len:
                out.append([round(t0, 2), round(prev_t, 2)])
            t0, ref = t, f
        prev_t = t
    if prev_t - t0 >= min_len:
        out.append([round(t0, 2), round(prev_t, 2)])
    return out


def square_still(png, out):
    from PIL import Image, ImageEnhance, ImageFilter
    im = Image.open(png).convert("RGB")
    s = im.width / 1080
    side = int(1080 * s)
    bg = im.resize((side, int(im.height * side / im.width))).crop((0, (int(im.height * side / im.width) - side) // 2, side,
                                                                    (int(im.height * side / im.width) + side) // 2))
    bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(30 * s))).enhance(0.85)
    fg = im.resize((int(im.width * side / im.height), side))
    bg.paste(fg, ((side - fg.width) // 2, 0))
    bg.save(out)
    return out


@hub.tool("preview_reel", "Stills of a reel at the given seconds (default: the hook frame and each beat), and the "
          "stretches where the main picture sits still for more than 3 s (fix those: viewers scroll). Fast: uses voice "
          "lines spoken before and estimates the rest unless voice is true.",
          {"id": {"type": "string"}, "times": {"type": "array", "items": {"type": "number"}},
           "shape": {"type": "string", "enum": ["vertical", "square"]},
           "voice": {"type": "boolean", "description": "speak missing lines first, for exact timing"}},
          required=["id"])
def preview_reel(args):
    reel = get_reel(args.get("id"))
    if presets.get(style_of(reel)).get("kind") == "clip":
        return preview_clip(reel, args)
    sid, rj, _, timing = build(reel, voice_mode="full" if args.get("voice") else "cached")
    times = args.get("times")
    if times is not None and (not isinstance(times, list) or not all(isinstance(t, (int, float)) for t in times)):
        raise hub.HttpError(400, "times is a list of seconds, like [0, 2.5, 6]")
    if not times:
        times = [0.0] + [round(min(b["end"] - 0.1, b["start"] + 1.4), 2) for b in rj["beats"]]
        if rj.get("end_card"):
            times.append(round(rj["duration"] - 0.3, 2))
    times = [max(0.0, min(float(t), rj["duration"])) for t in times[:24]]
    d = out_dir("previews", reel["id"])
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))
    paths, dur = render_html.stills(sid, rj, times, d, rj["w"], rj["h"], scale=0.4)
    if args.get("shape") == "square":
        paths = [square_still(p, p[:-4] + "_sq.png") for p in paths]
    frames, _ = render_html.sample(sid, {**rj, "captions": False}, fps=4, w=rj["w"], h=rj["h"], scale=0.2)
    still = still_stretches(frames)
    warn = [f"the picture sits still {b - a:.1f} s from {a:.1f} s to {b:.1f} s: add movement or a cut there"
            for a, b in still]
    if timing == "estimated":
        warn.append("timing is estimated: some voice lines are not spoken yet (render, or preview with voice true)")
    return {"id": reel["id"], "style": sid, "duration": dur, "timing": timing,
            "stills": [{"t": t, "path": p} for t, p in zip(times, paths)],
            "beats": [{"start": b["start"], "end": b["end"], "text": b["text"][:60]} for b in rj["beats"]],
            "still": [{"start": a, "end": b, "seconds": round(b - a, 1)} for a, b in still], "warnings": warn}


def preview_clip(reel, args):
    """Clip reels: frames straight from the rendered file or the source clip."""
    src = reel.get("video") if reel.get("video") and os.path.isfile(reel["video"]) else (reel.get("fields") or {}).get("file")
    if not src or not os.path.isfile(src):
        raise hub.HttpError(400, "this clip reel has no video yet: save the clip first")
    dur = core.duration(src)
    times = [max(0.0, min(float(t), dur - 0.05)) for t in (args.get("times") or [0, dur * 0.33, dur * 0.66, dur - 0.3])]
    d = out_dir("previews", reel["id"])
    paths = []
    for t in times:
        p = os.path.join(d, f"{reel['id']}_{t:06.2f}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=432:-2", p],
                       capture_output=True, creationflags=NOWIN)
        paths.append(p)
    return {"id": reel["id"], "style": "clip", "duration": dur, "timing": "speech",
            "stills": [{"t": t, "path": p} for t, p in zip(times, paths)], "still": [], "warnings": []}
