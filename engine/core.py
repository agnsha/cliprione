"""Media helpers for Cliprione: find stream clips and a video's most replayed parts, download, match a viral edit's
timing by audio, find the webcam, cut, render with the reel kit (kit/clip.py), make a face cover.
Everything runs locally with yt-dlp + ffmpeg. Other modules import this read-only."""
import json, os, re, subprocess, sys
import numpy as np
import hub

ROOT = hub.ROOT
# the reel kit (clip.py: word captions, hook box, facecam layout) ships in engine/kit; Settings > Folders can point at your own copy
KIT = os.environ.get("CLIPRIONE_KIT") or hub.GLOBAL.get("kit_dir") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit")


def kit_out():
    d = os.path.join(hub.DATA, "kit-out")
    os.makedirs(d, exist_ok=True)
    return d


def kit_env():
    """The kit writes into our data folder (the install folder is read-only) and finds recipe sounds by name in sfx_dir."""
    env = {**os.environ, "CLIPRIONE_KIT_OUT": kit_out(), "PYTHONIOENCODING": "utf-8"}
    if hub.GLOBAL.get("sfx_dir"):
        env["CLIPRIONE_SFX"] = hub.GLOBAL["sfx_dir"]
    prog = os.path.join(os.path.expanduser("~"), ".claude", "progress")
    if os.path.isdir(prog):  # an outside progress bar watches this folder when it exists
        env["CLIPRIONE_PROGRESS"] = os.path.join(prog, "kit.json")
    return env
COOKIES = os.path.join(os.path.expanduser("~"), "Downloads", "www.youtube.com_cookies.txt")
NOWIN = 0x08000000 if os.name == "nt" else 0  # no console windows popping up from the desktop app


def media_dir(*parts, wid=None):
    """hub.DATA/media/<workspace>/<parts>: every file Cliprione downloads or makes for a workspace."""
    d = os.path.join(hub.DATA, "media", wid or hub.workspace_id(), *parts)
    os.makedirs(d, exist_ok=True)
    return d


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          creationflags=NOWIN, **kw)


def ytdlp(*args, timeout=600):
    cmd = ["yt-dlp", "--no-warnings", "--js-runtimes", "node", "--remote-components", "ejs:github", *args]
    if os.path.exists(COOKIES):  # YouTube bot checks: the user's exported cookies file, read only
        cmd[1:1] = ["--cookies", COOKIES]
    try:
        return run(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, "", "yt-dlp took too long")


def ytdlp_json(*args):
    """(parsed -J output or None, last error line)."""
    p = ytdlp("-J", *args)
    try:
        return json.loads(p.stdout), ""
    except ValueError:
        err = [ln for ln in (p.stderr or "").splitlines() if ln.strip()]
        return None, (err[-1] if err else "no answer from yt-dlp")[:300]


# ---------- stream clips ----------

def streamer_site(name, site="twitch"):
    """'kick:xqc', 'kick.com/xqc', 'https://www.twitch.tv/kaicenat' or a bare login -> (site, login)."""
    s = name.strip()
    m = re.search(r"(twitch\.tv|kick\.com)/([A-Za-z0-9_-]+)", s)
    if m:
        return ("kick" if "kick" in m.group(1) else "twitch"), m.group(2).lower()
    if s.lower().startswith(("kick:", "twitch:")):
        a, _, b = s.partition(":")
        return a.lower(), b.strip().lower()
    return site, s.lower()


def top_clips(login, rng="day", site="twitch", n=10):
    """A streamer's most viewed clips in the range (day/week): (clips, error or "")."""
    if site == "kick":
        url = f"https://kick.com/{login}/clips?sort=view&range={'week' if rng == 'week' else 'day'}"
    else:
        url = f"https://www.twitch.tv/{login}/clips?filter=clips&range={'7d' if rng == 'week' else '24hr'}"
    d, err = ytdlp_json("--flat-playlist", "--playlist-end", str(n), url)
    if d is None:
        if site == "kick":
            return [], (f"yt-dlp could not list Kick clips for {login} ({err}). Update yt-dlp, or paste a single "
                        f"kick.com/{login}/clips/<clip> link into save_clip.")
        return [], f"could not list Twitch clips for {login}: {err}"
    pre = "kk_" if site == "kick" else "tw_"
    return [{"id": pre + re.sub(r"\W", "", str(e["id"])), "site": site, "streamer": login, "title": e.get("title") or "",
             "url": e["url"], "views": e.get("view_count") or 0, "seconds": e.get("duration") or 0,
             "created": e.get("timestamp") or 0, "thumb": e.get("thumbnail") or ""}
            for e in (d.get("entries") or []) if e.get("url")], ""


def same_moment(a, b):
    """Two clips of one stream made within a clip's length of each other show the same moment (a clip is the
    stretch of stream just before its clipper pressed the button)."""
    if a.get("streamer") != b.get("streamer") or not a.get("created") or not b.get("created"):
        return False
    return abs(a["created"] - b["created"]) <= max(a.get("seconds") or 30, b.get("seconds") or 30) + 10


def mark_clips(clips, used_ids, used_sources):
    """USED and SAME MOMENT marks: same_moment names the better clip of that moment, or "used"."""
    clips = sorted(clips, key=lambda c: -c["views"])
    for i, c in enumerate(clips):
        c["used"] = c["id"] in used_ids
        c["same_moment"] = None
        if not c["used"] and any(same_moment(c, u) for u in used_sources):
            c["same_moment"] = "used"
            continue
        for better in clips[:i]:
            if same_moment(c, better):
                c["same_moment"] = better["id"]
                break
    return clips


def find_refs(clip, n=10):
    """Viral Shorts of the same moment on YouTube: the timing template. Only measured, never reposted.
    A wrong match costs a small download: plan_cuts rejects any video whose audio is not this clip."""
    from urllib.parse import quote
    q = f"{clip['streamer']} {' '.join(clean_title(clip['title']).split()[:6])}"
    # sp=EgIYAQ is YouTube's "under 4 minutes" filter: it surfaces Shorts, which plain search buries
    d, _ = ytdlp_json("--flat-playlist", "--playlist-end", str(n),
                      f"https://www.youtube.com/results?search_query={quote(q)}&sp=EgIYAQ%3D%3D")
    refs = [{"url": e["url"], "title": e.get("title") or "", "views": e.get("view_count") or 0,
             "seconds": e.get("duration") or 0, "channel": e.get("channel") or ""}
            for e in ((d or {}).get("entries") or []) if e.get("url") and 5 <= (e.get("duration") or 0) <= 75]
    return sorted(refs, key=lambda r: -r["views"])


def clean_title(t):
    t = re.sub(r"[^\w\s'?!.,-]", " ", t or "")  # emojis and symbols out
    return re.sub(r"\s+", " ", t).strip()


def draft_hook(clip):
    """The clip's own title as the hook when it says something; None = the user writes one (no made-up promises)."""
    t = clean_title(clip["title"])
    return " ".join(t.upper().split()[:7]) if len(re.findall(r"[A-Za-z]{2,}", t)) >= 3 else None


# ---------- a YouTube video's most replayed parts ----------

def heat_parts(heatmap, seconds, chapters=None, length=30, n=5):
    """Windows of `length` s with the highest average replay heat, best first, never overlapping.
    The first few % are left out on videos over 2 min: everyone watches the start, so it always looks replayed."""
    hm = sorted((h for h in heatmap or [] if h.get("end_time", 0) > h.get("start_time", 0)), key=lambda h: h["start_time"])
    if not hm:
        return []
    seconds = seconds or hm[-1]["end_time"]
    length = max(5, min(length, seconds))
    skip = 0.03 * seconds if seconds > 120 else 0
    step = max(1.0, (hm[0]["end_time"] - hm[0]["start_time"]) / 2)

    def heat(a, b):
        tot = sum(h["value"] * (min(b, h["end_time"]) - max(a, h["start_time"])) for h in hm
                  if h["end_time"] > a and h["start_time"] < b)
        return tot / (b - a)
    cands = []
    t = skip
    while t + length <= seconds + 1e-6:
        cands.append((heat(t, t + length), t))
        t += step
    if not cands:
        cands = [(heat(0, seconds), 0.0)]
    parts = []
    for score, a in sorted(cands, reverse=True):
        if len(parts) >= n:
            break
        if all(a + length <= p["start"] or a >= p["end"] for p in parts):
            inside = [h for h in hm if a <= (h["start_time"] + h["end_time"]) / 2 < a + length]
            peak = max(inside or [h for h in hm if h["end_time"] > a], key=lambda h: h["value"])
            chap = next((c.get("title") for c in chapters or [] if c["start_time"] <= a < c.get("end_time", 1e12)), None)
            parts.append({"start": round(a, 1), "end": round(min(seconds, a + length), 1), "score": round(score, 3),
                          "peak": round((peak["start_time"] + peak["end_time"]) / 2, 1), "chapter": chap})
    return parts


# ---------- media ----------

def download(url, out, audio_only=False, section=None, height=1080):
    """section=(start, end) seconds fetches only that part (long VODs)."""
    fmt = "wa/ba/w" if audio_only else f"bv*[height<={height}]+ba/b[height<={height}]/b"
    extra = ["--download-sections", f"*{section[0]:.2f}-{section[1]:.2f}"] if section else []
    p = ytdlp("-f", fmt, "--merge-output-format", "mp4", *extra, "-o", out, url)
    if p.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(f"download failed: {url}: {(p.stderr or '').strip()[-300:]}")
    return out


def duration(f):
    try:
        return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).stdout)
    except ValueError:
        raise RuntimeError(f"not a video or sound file: {f}")


def audio(f, rate=8000, seconds=None):
    """Mono float samples of a file's sound."""
    lim = ["-t", str(seconds)] if seconds else []
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, *lim, "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                         capture_output=True, creationflags=NOWIN).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def envelope(f, fps=100):
    """Loudness curve at 100 values a second with the slow part taken out: speech rhythm, for matching audio."""
    a = audio(f)
    hop = 8000 // fps
    n = len(a) // hop
    if n < 10:
        return np.zeros(0, np.float32)
    e = np.log1p(200 * np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1)))
    k = np.ones(fps // 2) / (fps // 2)
    return (e - np.convolve(e, k, "same")).astype(np.float32)


def align(q, s):
    """Where q sits inside s: (offset in frames, Pearson r). Normalised cross-correlation via FFT."""
    m = len(q)
    if m < 20 or len(s) < m:
        return 0, 0.0
    q = (q - q.mean()) / (q.std() + 1e-9)
    size = 1 << int(np.ceil(np.log2(len(s) + m)))
    num = np.fft.irfft(np.fft.rfft(s, size) * np.conj(np.fft.rfft(q, size)), size)[:len(s) - m + 1]
    c1, c2 = np.concatenate([[0], np.cumsum(s)]), np.concatenate([[0], np.cumsum(s * s)])
    ws, ws2 = c1[m:] - c1[:-m], c2[m:] - c2[:-m]
    std = np.sqrt(np.maximum(ws2 / m - (ws / m) ** 2, 1e-12))
    r = num / (m * std)
    i = int(np.argmax(r))
    return i, float(r[i])


def plan_cuts(ref, src, fps=100, win=200, step=25):
    """The viral edit's cuts, found in the original source by its audio: a 2 s window slides along the edit,
    and wherever its place in the source jumps, the editor cut. Picture cuts are no use here: a stream edit
    cuts between shots of the same layout. Returns ([(start, end) in source seconds], how it was found)."""
    return match(envelope(ref), envelope(src), fps, win, step)


def match(re_, se, fps=100, win=200, step=25):
    runs = []  # [first ref frame, last ref frame, source - ref offset]
    for t in range(0, len(re_) - win + 1, step):
        off, r = align(re_[t:t + win], se)
        if r < 0.6:
            continue  # music only, a title card, or footage from somewhere else
        d = off - t
        if runs and abs(runs[-1][2] - d) <= 5 and t - runs[-1][1] <= step:
            runs[-1][1] = t
        else:
            runs.append([t, t, d])
    runs = [r for r in runs if r[1] - r[0] >= 2 * step]  # 3+ windows in a row agree: chance hits don't
    if len(runs) > 12:
        return None, "no match (too scattered)"  # a real edit of one clip doesn't cut 12+ times
    segs = [(max(0.0, (a + d) / fps), (b + win + d) / fps) for a, b, d in runs]
    for i in range(1, len(segs)):  # a window straddling a cut reaches into the next shot: end where that shot starts
        ra, rb = runs[i - 1][1] + win, runs[i][0]
        if ra > rb:
            segs[i - 1] = (segs[i - 1][0], segs[i - 1][1] - (ra - rb) / 2 / fps)
            segs[i] = (segs[i][0] + (ra - rb) / 2 / fps, segs[i][1])
    covered = sum(e - s for s, e in segs)
    if segs and covered > 0.5 * len(re_) / fps:
        return merge(segs), f"matched {len(segs)} cut{'s' * (len(segs) > 1)} of the viral edit"
    return None, "no match"


def merge(segs, gap=0.15):
    out = []
    for s, e in segs:
        if out and abs(s - out[-1][1]) < gap:
            out[-1] = (out[-1][0], e)
        else:
            out.append((s, e))
    return out


def viral_timing(clip, src, tmp_dir, log=print):
    """(segments, how, the viral Short it copied or None). The Short's sound is downloaded, measured, deleted."""
    for ref in find_refs(clip)[:2]:
        rf = os.path.join(tmp_dir, "ref.audio")
        try:
            download(ref["url"], rf, audio_only=True)
            segs, how = plan_cuts(rf, src)
        except RuntimeError as e:
            log(f"reference skipped: {e}")
            segs = None
        finally:
            if os.path.exists(rf):
                os.remove(rf)  # the viral video is only a timing template: never kept, never posted
        if segs:
            return [[round(a, 2), round(b, 2)] for a, b in segs], how, {k: ref[k] for k in ("url", "title", "views", "channel")}
    return None, "no viral edit of this moment found", None


def facecam(f):
    """(webcam box, gameplay box, face box) as clip.py's "w:h:x:y", or (None, None, None) when there is no cam."""
    import cv2
    cap = cv2.VideoCapture(f)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    front = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    side = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")  # streamers look at a 2nd screen
    hits, frames = {}, 12
    for k in range(frames):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (k + 0.5) / frames))
        ok, fr = cap.read()
        if not ok:
            continue
        g = cv2.equalizeHist(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY))
        ms = (H // 24, H // 24)
        boxes = [*front.detectMultiScale(g, 1.08, 4, minSize=ms), *side.detectMultiScale(g, 1.08, 4, minSize=ms),
                 *[(W - x - w, y, w, h) for x, y, w, h in side.detectMultiScale(cv2.flip(g, 1), 1.08, 4, minSize=ms)]]
        seen = set()
        for x, y, w, h in boxes:
            key = (int((x + w / 2) / W * 10), int((y + h / 2) / H * 10))  # a webcam stays put, game faces move
            if key not in seen:  # one hit per place per frame
                seen.add(key)
                hits.setdefault(key, []).append((x, y, w, h))
    cap.release()
    stable = [np.median(np.array(v), axis=0) for v in hits.values() if len(v) >= frames * 0.4]
    if not stable:
        return None, None, None
    # several cams (a guest, a duo): the streamer's own is usually the biggest face
    x, y, w, h = max(stable, key=lambda b: b[2] * b[3])
    cw = min(W, int(w * 2.8)) // 2 * 2
    ch = min(H, int(cw * 700 / 1080)) // 2 * 2
    cx = int(max(0, min(W - cw, x + w / 2 - cw / 2)))
    cy = int(max(0, min(H - ch, y + h * 0.6 - ch / 2)))
    gw = min(W, int(H * 1080 / 1220)) // 2 * 2
    return f"{cw}:{ch}:{cx}:{cy}", f"{gw}:{H}:{(W - gw) // 2}:0", f"{int(w)}:{int(h)}:{int(x)}:{int(y)}"


def game_box(f):
    """A centre crop of the full height for the gameplay half under a webcam."""
    import cv2
    cap = cv2.VideoCapture(f)
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    gw = min(W, int(H * 1080 / 1220)) // 2 * 2
    return f"{gw}:{H}:{(W - gw) // 2}:0"


def box_ok(box):
    return bool(box) and re.fullmatch(r"\d+:\d+:\d+:\d+", str(box)) is not None


def frames(f, out_dir, n=4, prefix="frame"):
    """n stills spread over the file, as JPGs: what the AI looks at to check the webcam box."""
    total = duration(f)
    out = []
    for k in range(n):
        t = total * (k + 0.5) / n
        p = os.path.join(out_dir, f"{prefix}_{k + 1}.jpg")
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", f, "-frames:v", "1", "-q:v", "3", p])
        if os.path.exists(p):
            out.append({"at": round(t, 2), "path": p})
    return out


def transcribe(f, language=None):
    """Speech as words with times, by faster_whisper on this PC: [{w, start, end}], language."""
    from faster_whisper import WhisperModel
    a = audio(f, rate=16000)
    if not len(a):
        return [], None
    segs, info = WhisperModel("small", device="cpu", compute_type="int8").transcribe(
        a, language=language, word_timestamps=True, vad_filter=True)
    return [{"w": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)} for s in segs for w in s.words], info.language


def cut(src, segs, out):
    """Join the source parts into one file at full quality."""
    fc, labels = [], ""
    for i, (s, e) in enumerate(segs):
        fc.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}];[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS[a{i}]")
        labels += f"[v{i}][a{i}]"
    fc.append(f"{labels}concat=n={len(segs)}:v=1:a=1[v][a]")
    p = run(["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-c:a", "aac", "-b:a", "192k", out])
    if p.returncode != 0:
        raise RuntimeError("cut failed: " + p.stderr[-400:])
    return out


def render(item):
    """Render a clip with kit/clip.py (word captions, hook box), then make the cover.
    item: {id, cut, hook, cam?, game?, face?, cover_text?, question?, out_dir?}; sets item video and cover."""
    out_dir = item.get("out_dir") or media_dir("reels")
    name = item["id"]
    recipe = {"name": name, "file": item["cut"], "start": 0, "end": round(duration(item["cut"]), 2),
              "hook": item["hook"], "layout": "facecam" if item.get("cam") else "full"}
    if item.get("cam"):
        recipe.update(cam=item["cam"], game=item["game"])
    if item.get("question"):
        recipe["question"] = item["question"]
    rp = os.path.join(out_dir, name + "_recipe.json")
    json.dump(recipe, open(rp, "w", encoding="utf-8"), indent=1)
    p = run([sys.executable, os.path.join(KIT, "clip.py"), rp], cwd=KIT, env=kit_env())
    out = os.path.join(kit_out(), name + ".mp4")
    if p.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("render failed: " + (p.stderr or p.stdout)[-600:])
    final = os.path.join(out_dir, name + ".mp4")
    os.replace(out, final)
    for extra in ("_phone.mp4", ".ass"):
        try:
            os.remove(os.path.join(kit_out(), name + extra))
        except OSError:
            pass
    item["video"] = final
    item["cover"] = cover(item)
    return item


def cover(item):
    """The streamer's face at the loudest moment, filling a 1080x1920 cover, with 2-4 big words."""
    from PIL import Image, ImageDraw, ImageFont
    out_dir = item.get("out_dir") or media_dir("reels")
    e = envelope(item["cut"])
    t = float(np.argmax(np.convolve(e, np.ones(30), "same")) / 100) if len(e) else 1.0
    png = os.path.join(out_dir, item["id"] + "_frame.png")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", item["cut"], "-frames:v", "1", png])
    if not os.path.exists(png):
        run(["ffmpeg", "-v", "error", "-y", "-i", item["cut"], "-frames:v", "1", png])
    im = Image.open(png).convert("RGB")
    if item.get("face"):  # a 9:16 window round the face: head and shoulders, the reaction readable
        fw, fh, fx, fy = map(int, item["face"].split(":"))
        ch = min(im.height, fh * 5)
        cw = min(im.width, ch * 9 // 16)
        x0 = max(0, min(im.width - cw, fx + fw // 2 - cw // 2))
        y0 = max(0, min(im.height - ch, fy + fh // 2 - ch * 2 // 5))
        im = im.crop((x0, y0, x0 + cw, y0 + ch))
    s = max(1080 / im.width, 1920 / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    im = im.crop(((im.width - 1080) // 2, 0, (im.width - 1080) // 2 + 1080, 1920))
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(r"C:\Windows\Fonts\ariblk.ttf", 150)
    words = (item.get("cover_text") or " ".join((item.get("hook") or "").split()[:3])).upper().split()
    lines, cur = [], ""
    for wd in words:  # wrap at the width of the cover
        test = (cur + " " + wd).strip()
        if d.textlength(test.replace("*", ""), font=font) > 960 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = test
    lines.append(cur)
    y = 1920 - 260 - 170 * len(lines)
    for ln in lines:
        x = (1080 - d.textlength(ln.replace("*", ""), font=font)) / 2
        for part in re.split(r"(\*[^*]+\*)", ln):
            if not part:
                continue
            txt, col = (part[1:-1], "#FFD84D") if part.startswith("*") else (part, "white")
            d.text((x, y), txt, font=font, fill=col, stroke_width=12, stroke_fill="black")
            x += d.textlength(txt, font=font)
        y += 170
    out = os.path.join(out_dir, item["id"] + "_cover.jpg")
    im.save(out, quality=92)
    os.remove(png)
    return out


def credit(site, who, url=""):
    if site == "kick":
        return f"Clip: {who} on Kick (kick.com/{who})"
    if site == "twitch":
        return f"Clip: {who} on Twitch (twitch.tv/{who})"
    return f"Video: {who} on YouTube" + (f" ({url})" if url else "")


def caption(hook, credit_line, campaign=False):
    """The hook as a sentence, then who made it. Campaign posts are marked as ads."""
    h = (hook or "").strip()
    return ("#ad " if campaign else "") + (h[:1].upper() + h[1:].lower() + "\n\n" if h else "") + credit_line
