"""Pictures: covers (1080x1920, looks bold/box/bar/frame/face), 16:9 thumbnails, single picture posts and carousel slides."""
import os, subprocess
import hub
import core
import render_html
from . import presets, reels

LOOKS = ("bold", "box", "bar", "frame", "face")
COVER = os.path.join(render_html.STYLES, "_shared", "cover.html")
NOWIN = 0x08000000 if os.name == "nt" else 0


def compose(img, text, look, w, h, out):
    """Text over a picture with _shared/cover.html, saved as JPG."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg = render_html._page(pw, w, h)
        try:
            pg.goto("file:///" + COVER.replace("\\", "/"))
            pg.evaluate("a => window.draw(a)", {"img": img or "", "text": text, "look": look, "w": w, "h": h})
            pg.screenshot(path=out, type="jpeg", quality=92)
        finally:
            b.close()
    return out


def frame_at(video, t, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", out],
                   capture_output=True, creationflags=NOWIN)
    if not os.path.isfile(out):
        raise hub.HttpError(400, f"could not take a frame at {t:.1f} s from {video}")
    return out


def face_frame(reel, out):
    """Clip reels: the streamer's face at the loudest moment, cropped 9:16 round the face."""
    from PIL import Image
    import numpy as np
    f = reel.get("fields") or {}
    src = f.get("file") if f.get("file") and os.path.isfile(f["file"]) else reel.get("video")
    if not src or not os.path.isfile(src):
        raise hub.HttpError(400, "this clip reel has no video yet: save the clip first")
    e = core.envelope(src)
    t = float(np.argmax(np.convolve(e, np.ones(30), "same")) / 100) if len(e) else 1.0
    frame_at(src, t, out)
    face = f.get("face") or (core.facecam(src)[2] if not f.get("face") else None)
    im = Image.open(out).convert("RGB")
    if face:
        fw, fh, fx, fy = map(int, face.split(":"))
        ch = min(im.height, fh * 5)
        cw = min(im.width, ch * 9 // 16)
        x0 = max(0, min(im.width - cw, fx + fw // 2 - cw // 2))
        y0 = max(0, min(im.height - ch, fy + fh // 2 - ch * 2 // 5))
        im = im.crop((x0, y0, x0 + cw, y0 + ch))
    im.save(out)
    return out


def style_frame(reel, t, w, h, out_dir, name):
    sid, rj, _, _ = reels.build(reel, w, h, voice_mode="cached")
    if t is None:
        b = rj["beats"][0]
        t = max(b["start"], b["end"] - 0.1)
    paths, _ = render_html.stills(sid, {**rj, "captions": False}, [t], out_dir, w, h, scale=1.0, fmt="jpeg", name=name)
    return paths[0], rj


@hub.tool("render_cover", "Make a 1080x1920 cover for a reel: text with one *starred* word (yellow), a look "
          "(bold, box, bar, frame, face) and the moment t. Clip reels default to face: the streamer's face at the "
          "loudest moment with big tilted words. Saved as the reel's cover.",
          {"id": {"type": "string"}, "text": {"type": "string"}, "t": {"type": "number"},
           "look": {"type": "string", "enum": list(LOOKS)}}, required=["id"], writes=True)
def render_cover(args):
    reel = reels.get_reel(args.get("id"))
    clip = presets.get(reels.style_of(reel)).get("kind") == "clip"
    look = args.get("look") or ("face" if clip else "bold")
    if look not in LOOKS:
        raise hub.HttpError(400, f"look is one of {', '.join(LOOKS)}")
    text = (args.get("text") or reel.get("cover_text") or reel.get("hook") or reel.get("title") or "").strip()
    if not text:
        raise hub.HttpError(400, "give the cover text, with one *word* starred for the yellow")
    d = reels.out_dir("covers")
    bg = os.path.join(d, reel["id"] + "_bg.jpg")
    if clip:
        face_frame(reel, bg) if args.get("t") is None else frame_at((reel.get("fields") or {}).get("file") or reel["video"], float(args["t"]), bg)
    elif args.get("t") is not None and reel.get("video") and os.path.isfile(reel["video"]):
        frame_at(reel["video"], float(args["t"]), bg)
    else:
        bg, _ = style_frame(reel, args.get("t"), 1080, 1920, d, reel["id"] + "_bg")
    out = compose(bg, text, look, 1080, 1920, os.path.join(d, reel["id"] + "_cover.jpg"))
    reels.save_reel(reel["id"], cover=out, cover_text=text)
    return {"id": reel["id"], "cover": out, "look": look, "text": text,
            "note": "" if text.count("*") == 2 else "star one word (*like this*) to make it yellow"}


@hub.tool("render_thumbnail", "A 1280x720 thumbnail for a long video: text with one *starred* word over a picture "
          "(image path, or a frame of video at t, or a reel's video).",
          {"text": {"type": "string"}, "image": {"type": "string"}, "video": {"type": "string"}, "t": {"type": "number"},
           "id": {"type": "string", "description": "a reel or long video id, for the file name"},
           "look": {"type": "string", "enum": list(LOOKS)}}, required=["text"], writes=True)
def render_thumbnail(args):
    look = args.get("look") or "bold"
    if look not in LOOKS:
        raise hub.HttpError(400, f"look is one of {', '.join(LOOKS)}")
    name = hub.slug(args.get("id") or args["text"])
    d = reels.out_dir("thumbs")
    img = args.get("image") or ""
    if img and not os.path.isfile(img):
        raise hub.HttpError(400, f"no image at {img}")
    video = args.get("video")
    if not img and not video and args.get("id"):
        try:
            video = reels.get_reel(args["id"]).get("video")
        except hub.HttpError:
            pass
    if not img and video:
        if not os.path.isfile(video):
            raise hub.HttpError(400, f"no video at {video}")
        img = frame_at(video, float(args.get("t") or 1.0), os.path.join(d, name + "_bg.jpg"))
    return {"thumbnail": compose(img, args["text"], look, 1280, 720, os.path.join(d, name + "_thumb.jpg"))}


def _reel_for(args):
    if args.get("id"):
        return reels.get_reel(args["id"])
    sid = args.get("style") or "post"
    spec = presets.get(sid)
    ex = spec.get("example") or {}
    return {"id": hub.slug(args.get("title") or sid), "style": sid, "title": args.get("title") or ex.get("title", ""),
            "hook": args.get("hook") or ex.get("hook", ""), "fields": {**ex.get("fields", {}), **(args.get("fields") or {})},
            "beats": args.get("beats") or ex.get("beats", []), "voice": {"engine": "none"}}


def _size(args):
    s = args.get("size") or "portrait"
    if s not in ("portrait", "square"):
        raise hub.HttpError(400, "size is portrait (1080x1350) or square (1080x1080)")
    return 1080, 1350 if s == "portrait" else 1080


@hub.tool("render_image", "A single picture post (1080x1350 portrait or 1080x1080 square) drawn by a style: from a reel id, "
          "or from style + title/hook/fields/beats. t picks the moment (default: the first beat fully built).",
          {"id": {"type": "string"}, "style": {"type": "string"}, "title": {"type": "string"}, "hook": {"type": "string"},
           "fields": {"type": "object"}, "beats": {"type": "array", "items": {"type": "object"}},
           "size": {"type": "string", "enum": ["portrait", "square"]}, "t": {"type": "number"}}, writes=True)
def render_image(args):
    reel, (w, h) = _reel_for(args), _size(args)
    path, _ = style_frame(reel, args.get("t"), w, h, reels.out_dir("images"), f"{reel['id']}_{h}")
    if args.get("id"):
        reels.save_reel(reel["id"], image=path)
    return {"image": path, "size": [w, h]}


@hub.tool("render_slides", "Carousel images from a reel's beats: the hook first, then one picture per beat, "
          "1080x1350 (or square). From a reel id, or style + beats.",
          {"id": {"type": "string"}, "style": {"type": "string"}, "beats": {"type": "array", "items": {"type": "object"}},
           "hook": {"type": "string"}, "title": {"type": "string"}, "size": {"type": "string", "enum": ["portrait", "square"]}},
          writes=True)
def render_slides(args):
    reel, (w, h) = _reel_for(args), _size(args)
    if args.get("id") and args.get("style"):
        reel = {**reel, "style": args["style"]}
    sid, rj, _, _ = reels.build(reel, w, h, voice_mode="cached")
    times = [min(0.8, rj["beats"][0]["end"] - 0.05)] + [max(b["start"], b["end"] - 0.08) for b in rj["beats"]]
    d = reels.out_dir("slides", reel["id"])
    paths, _ = render_html.stills(sid, {**rj, "captions": False}, times, d, w, h, scale=1.0, fmt="jpeg")
    if args.get("id"):
        reels.save_reel(reel["id"], slides=paths)
    return {"slides": paths, "size": [w, h]}
