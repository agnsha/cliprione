"""Frame renderer for reel styles. A style is one HTML page (engine/styles/<id>/index.html) that defines
    window.setup(reel) -> {duration: seconds}   (may be async; load images, lay out beats)
    window.seek(t)                              (draw the frame at t seconds; deterministic, no timers; may be async)
This steps t through the reel, captures each frame in headless Chrome and pipes them into ffmpeg,
then lays the audio tracks (voice, effects, music) under it."""
import base64, json, os, subprocess, time

STYLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "styles")
NOWIN = 0x08000000 if os.name == "nt" else 0


def _page(pw, w, h, scale=1.0):
    b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu-vsync", "--autoplay-policy=no-user-gesture-required",
                                                                 "--allow-file-access-from-files"])
    pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.errors = errors
    return b, pg


def _open(pg, style, reel):
    path = os.path.join(STYLES, style, "index.html")
    if not os.path.isfile(path):
        raise RuntimeError(f"no style {style}: add engine/styles/{style}/index.html")
    pg.goto("file:///" + path.replace("\\", "/"))
    try:
        info = pg.evaluate("async r => (await window.setup(r)) || {}", reel)
    except Exception as e:
        raise RuntimeError(f"style {style} failed in setup: {str(e)[:300]}")
    return float(info.get("duration") or reel.get("duration") or 10)


def _grab(cdp, fmt="jpeg"):
    """CDP capture is a third faster than page.screenshot and gives the same pixels."""
    args = {"format": fmt, "optimizeForSpeed": True}
    if fmt == "jpeg":
        args["quality"] = 92
    return base64.b64decode(cdp.send("Page.captureScreenshot", args)["data"])


def stills(style, reel, times, out_dir, w=1080, h=1920, scale=0.4, fmt="png", name=None):
    """Pictures at the given seconds (None = opening, two middle beats, the end). Returns (paths, duration)."""
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    with sync_playwright() as pw:
        b, pg = _page(pw, w, h, scale)
        try:
            dur = _open(pg, style, reel)
            times = times or [0.0, dur * 0.33, dur * 0.66, max(0.0, dur - 0.5)]
            out = []
            for t in times:
                pg.evaluate("t => window.seek(t)", min(float(t), dur))
                ext = "jpg" if fmt == "jpeg" else "png"
                p = os.path.join(out_dir, f"{name or reel.get('id', 'reel')}_{float(t):06.2f}.{ext}")
                if fmt == "jpeg":
                    pg.screenshot(path=p, type="jpeg", quality=93)
                else:
                    pg.screenshot(path=p)
                out.append(p)
            return out, dur
        finally:
            b.close()


def sample(style, reel, fps=4, w=1080, h=1920, scale=0.25):
    """Small grey frames over the whole reel (numpy arrays), for measuring how much the picture moves."""
    import cv2, numpy as np
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg = _page(pw, w, h, scale)
        try:
            dur = _open(pg, style, reel)
            cdp = pg.context.new_cdp_session(pg)
            frames = []
            for i in range(int(dur * fps) + 1):
                pg.evaluate("t => window.seek(t)", min(i / fps, dur))
                img = cv2.imdecode(np.frombuffer(_grab(cdp, "png"), np.uint8), cv2.IMREAD_GRAYSCALE)
                frames.append((i / fps, img))
            return frames, dur
        finally:
            b.close()


def video(style, reel, out, w=1080, h=1920, fps=30, audio=(), progress=None, loudness=-14):
    """Render to MP4. audio: [{"path", "at", "gain", "loop", "from", "fade_in", "fade_out", "role": voice|sfx|music,
    "duck": bool}] mixed under the picture (see mix)."""
    from playwright.sync_api import sync_playwright
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    silent = out + ".video.mp4"
    with sync_playwright() as pw:
        b, pg = _page(pw, w, h)
        try:
            dur = _open(pg, style, reel)
            cdp = pg.context.new_cdp_session(pg)
            n = max(1, int(round(dur * fps)))
            ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
                                   "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", silent],
                                  stdin=subprocess.PIPE, creationflags=NOWIN)
            started = time.time()
            try:
                for i in range(n):
                    pg.evaluate("t => window.seek(t)", i / fps)
                    ff.stdin.write(_grab(cdp))
                    if progress and i % 15 == 0:
                        progress(i, n, started)
            finally:
                ff.stdin.close()
            if ff.wait() != 0:
                raise RuntimeError("ffmpeg could not encode the frames")
            if pg.errors:
                raise RuntimeError(f"style {style} threw while drawing: {pg.errors[0][:300]}")
        finally:
            b.close()
    mix(silent, list(audio), dur, out, loudness=loudness)
    os.remove(silent)
    if progress:
        progress(n, n, started)
    return out, dur


def mix(picture, tracks, dur, out, loudness=None):
    """Picture + audio tracks -> out. Each track: path, at (s), gain, loop, from (seek into the file, s),
    fade_in / fade_out (s), role (voice/sfx/music/source), duck (music that dips under the voice).
    No tracks: a silent stereo track, so every platform accepts the file. loudness: target LUFS for the whole mix."""
    ins, fc, labels, voices, ducked = ["-i", picture], [], [], [], []
    for k, t in enumerate(tracks, start=1):
        ins += (["-stream_loop", "-1"] if t.get("loop") else []) + (["-ss", f"{float(t['from']):.3f}"] if t.get("from") else [])
        ins += ["-i", t["path"]]
        d = int(float(t.get("at", 0)) * 1000)
        chain = f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={float(t.get('gain', 1.0)):.4f}"
        if t.get("loop") or t.get("fade_out"):
            chain += f",atrim=0:{max(0.1, dur - float(t.get('at', 0))):.3f}"
        if t.get("fade_in"):
            chain += f",afade=t=in:d={float(t['fade_in']):.2f}"
        if t.get("fade_out"):
            f = float(t["fade_out"])
            chain += f",afade=t=out:st={max(0.0, dur - float(t.get('at', 0)) - f):.3f}:d={f:.2f}"
        chain += f",adelay={d}|{d}"
        if t.get("duck"):
            fc.append(chain + f"[m{k}]")
            ducked.append(k)
            continue
        fc.append(chain + f"[a{k}]")
        (voices if t.get("role") == "voice" else labels).append(f"[a{k}]")
    if not tracks:
        ins += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        fc.append("[1:a]anull[aout]")
    else:
        if len(ducked) > 1:
            raise ValueError("only one ducked music track per mix")
        if voices and ducked:  # music dips about 8 dB while someone speaks, and comes back up in the gaps
            fc.append(f"{''.join(voices)}amix=inputs={len(voices)}:duration=longest:normalize=0,asplit=2[vox][key]")
            fc.append(f"[m{ducked[0]}][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350:makeup=1[a{ducked[0]}]")
            labels = ["[vox]"] + labels + [f"[a{ducked[0]}]"]
        else:
            labels = voices + labels + [f"[m{k}]" for k in ducked]
        norm = f",loudnorm=I={loudness}:TP=-1.5:LRA=11,aresample=48000" if loudness else ""
        fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0{norm},alimiter=limit=0.95[aout]")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[aout]",
                        "-t", f"{dur:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-movflags", "+faststart", out],
                       capture_output=True, text=True, creationflags=NOWIN)
    if p.returncode != 0:
        raise RuntimeError("audio mix failed: " + p.stderr[-400:])


def demo(style, reel_json_path, out_dir):
    """python render_html.py <style> <reel.json> <out_dir> : stills + a full render, for building a style."""
    reel = json.load(open(reel_json_path, encoding="utf-8"))
    shots, dur = stills(style, reel, None, out_dir)
    mp4, _ = video(style, reel, os.path.join(out_dir, f"{style}.mp4"))
    print(json.dumps({"stills": shots, "video": mp4, "duration": dur}, indent=1))


if __name__ == "__main__":
    import sys
    demo(*sys.argv[1:4])
