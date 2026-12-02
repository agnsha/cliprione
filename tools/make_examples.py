"""Render every style's own example into engine/styles/<id>/example.mp4 (a short silent loop) and example.jpg (a telling frame).
    python tools/make_examples.py [style-id ...]      (no ids = all styles)
Uses the same code as preview_reel/render_reel (reels.build -> render_html page); a style that fails is skipped and listed.
Progress: ~/.claude/progress/style-examples.json when that folder exists."""
import json, os, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("CLIPRIONE_DATA", tempfile.mkdtemp(prefix="cliprione-examples-"))  # never touch the real data folder
sys.path.insert(0, os.path.join(ROOT, "engine"))
import hub  # noqa: E402
import render_html as rh  # noqa: E402
from features.render import presets, reels  # noqa: E402

PROGRESS = os.path.join(os.path.expanduser("~"), ".claude", "progress", "style-examples.json")
SECONDS, FPS, HOOK_AT = 5.0, 24, 1.2
TELLING = {"longform": 3.5, "duo": 3.5}  # styles whose opening second is a title card or an empty board
state = {"done": 0, "total": 0, "start": int(time.time() * 1000)}


lock = threading.Lock()


def write_progress():
    os.makedirs(os.path.dirname(PROGRESS), exist_ok=True)
    with lock:
        tmp = PROGRESS + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"label": "Rendering style previews", "done": state["done"], "total": state["total"], "unit": "styles",
                       "startedAt": state["start"]}, f)
        for _ in range(20):  # a reader holding the file for a moment makes Windows refuse the rename
            try:
                return os.replace(tmp, PROGRESS)
            except PermissionError:
                time.sleep(0.05)


def example_reel(sid, spec):
    ex = spec.get("example") or {}
    return {"id": "example_" + sid, "style": sid, "title": ex.get("title") or "", "hook": ex.get("hook") or "",
            "hook_style": ex.get("hook_style") or "", "beats": ex.get("beats") or [], "music": "none",
            "fields": {**(ex.get("fields") or {}), "sfx": False}}


def render(pw, sid, spec):
    _, rj, _, _ = reels.build(example_reel(sid, spec), voice_mode="none")
    w, h = rj["w"], rj["h"]
    out_w = 360 if h > w else 640  # 360x640 or 640x360
    d = os.path.join(rh.STYLES, sid)
    mp4, jpg = os.path.join(d, "example.mp4"), os.path.join(d, "example.jpg")
    b, pg = rh._page(pw, w, h, out_w / w)
    try:
        dur = min(rh._open(pg, sid, rj), SECONDS)
        pg.evaluate("t => window.seek(t)", min(TELLING.get(sid, HOOK_AT), dur - 0.1))
        pg.screenshot(path=jpg, type="jpeg", quality=85)
        fade = f"fade=t=in:st=0:d=0.15,fade=t=out:st={dur - 0.3:.2f}:d=0.3"  # dips at the seam so the loop does not jump
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-", "-vf", fade,
                               "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-pix_fmt", "yuv420p",
                               "-movflags", "+faststart", mp4], stdin=subprocess.PIPE, creationflags=rh.NOWIN)
        try:
            for i in range(int(dur * FPS)):
                pg.evaluate("t => window.seek(t)", i / FPS)
                ff.stdin.write(pg.screenshot(type="jpeg", quality=90))
        finally:
            ff.stdin.close()
        if ff.wait() != 0:
            raise RuntimeError("ffmpeg could not encode the frames")
        if pg.errors:
            raise RuntimeError(f"threw while drawing: {pg.errors[0][:200]}")
    finally:
        b.close()


def main():
    from playwright.sync_api import sync_playwright
    specs = {k: v for k, v in presets.presets().items() if k != "clip" and os.path.isfile(os.path.join(rh.STYLES, k, "index.html"))}
    ids = sys.argv[1:] or sorted(specs)
    state["total"] = len(ids)
    stop = threading.Event()

    def ticker():
        while not stop.wait(1):
            write_progress()
    write_progress()
    threading.Thread(target=ticker, daemon=True).start()
    failed = {}
    with sync_playwright() as pw:
        for sid in ids:
            try:
                render(pw, sid, specs[sid])
                print("ok  ", sid, flush=True)
            except Exception as e:
                failed[sid] = str(e)[:300]
                print("FAIL", sid, "-", failed[sid], flush=True)
            state["done"] += 1
    stop.set()
    write_progress()
    print(f"{len(ids) - len(failed)}/{len(ids)} styles have previews", ("; failed: " + ", ".join(failed)) if failed else "")


if __name__ == "__main__":
    main()
