"""check_reel: measure a rendered reel against the rules that held up in real numbers (15-35 s, sound from frame 0,
no gap over 1 s, about -14 LUFS, movement on frame 0, no still picture over 3 s) and hand back a contact sheet to look at."""
import os, re, subprocess
import numpy as np
import hub
import core
from .reels import get_reel, out_dir

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def gray(f, fps, w=36, h=64, seconds=None):
    """Small grey frames at fps, as an array (n, h, w)."""
    lim = ["-t", str(seconds)] if seconds else []
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, *lim, "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, creationflags=NOWIN).stdout
    n = len(raw) // (w * h)
    return np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w).astype(np.float32)


def lufs(f):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vn", "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace", creationflags=NOWIN).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(m[-1]) if m else None


def runs(mask, step):
    """(start, end) seconds of each run of True in mask, sampled every step seconds."""
    out, a = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and a is None:
            a = i
        elif not v and a is not None:
            out.append((round(a * step, 2), round(i * step, 2)))
            a = None
    return out


def measure(f):
    dur = core.duration(f)
    a = core.audio(f)  # 8 kHz mono
    win = 400  # 50 ms
    n = len(a) // win
    db = 20 * np.log10(np.sqrt((a[:n * win].reshape(n, win) ** 2).mean(1)) + 1e-9) if n else np.zeros(0)
    loud = db > -38
    first = round(float(np.argmax(loud)) * 0.05, 2) if loud.any() else None
    gaps = [(s, e) for s, e in runs(~loud, 0.05) if e - s > 1.0 and e < dur - 0.4 and s > 0]
    fr = gray(f, 4)
    diff = np.abs(np.diff(fr, axis=0)).mean((1, 2)) if len(fr) > 1 else np.zeros(0)
    still = [(s, e) for s, e in runs(diff < 1.2, 0.25) if e - s > 3.0]
    head = gray(f, 10, seconds=0.6)
    move0 = float(np.abs(np.diff(head, axis=0)).mean()) if len(head) > 1 else 0.0
    return {"seconds": round(dur, 1), "first_sound": first, "gaps": gaps, "lufs": lufs(f), "still": still,
            "frame0_motion": round(move0, 2), "frame0_dark": bool(len(head) and head[0].mean() < 18)}


def sheet(f, dur, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"fps=8/{max(dur, 1):.2f},scale=240:-2,tile=4x2:padding=4", "-frames:v", "1", out],
                   creationflags=NOWIN, check=False)
    return out if os.path.exists(out) else None


def verdict(m):
    rules = []
    def rule(name, ok, got, fix, warn=False):
        rules.append({"rule": name, "result": "pass" if ok else ("warn" if warn else "fail"), "measured": got, "fix": None if ok else fix})
    s = m["seconds"]
    rule("Length 15-35 s (single moments 15-20, stories about 30)", 15 <= s <= 35, f"{s} s", "cut to 35 s or less: clips of 5-6 s each, end on the payoff", warn=s <= 45 and s >= 10)
    fs = m["first_sound"]
    rule("Voice or sound at 0.0 s", fs is not None and fs <= 0.3, "no sound" if fs is None else f"starts at {fs} s",
         "start the first spoken line on frame 0; trim the lead-in")
    rule("No silence over 1 s", not m["gaps"], ", ".join(f"{a}-{b} s" for a, b in m["gaps"][:4]) or "none",
         "fill each gap with speech, a sound effect, or cut it out")
    lu = m["lufs"]
    rule("Loudness about -14 LUFS", lu is not None and -16.5 <= lu <= -11.5, "n/a" if lu is None else f"{lu:.1f} LUFS",
         "normalise to -14 LUFS (music low under the voice)", warn=lu is not None and -19 <= lu <= -9)
    rule("Frame 0 is action, not a still or black", m["frame0_motion"] >= 2 and not m["frame0_dark"],
         f"motion {m['frame0_motion']}{', dark' if m['frame0_dark'] else ''}", "open on the moving face or the action itself; no title card, pause menu or fade-in")
    rule("No still picture over 3 s", not m["still"], ", ".join(f"{a}-{b} s" for a, b in m["still"][:4]) or "none",
         "add a cut, zoom or new picture inside each still stretch")
    return rules


@hub.tool("check_reel", "Measure a rendered reel (or any video file) against the rules that held in real numbers: "
          "15-35 s, voice or sound at 0.0 s, no silence over 1 s, about -14 LUFS, movement on frame 0, no still picture "
          "over 3 s. Returns pass/warn/fail per rule with the fix, and a contact sheet (8 frames) to look at. "
          "Run it after every render and before posting; fix every fail first.",
          {"id": {"type": "string", "description": "reel id"}, "path": {"type": "string", "description": "or a video file"}})
def check_reel(args):
    if args.get("path"):
        f, rid = os.path.realpath(str(args["path"])), None
    else:
        reel = get_reel(args.get("id"))
        f, rid = reel.get("video"), reel["id"]
    if not f or not os.path.isfile(f):
        raise hub.HttpError(400, "no rendered video yet: render the reel first")
    m = measure(f)
    rules = verdict(m)
    d = out_dir("checks")
    pic = sheet(f, m["seconds"], os.path.join(d, f"{rid or 'file'}_sheet.jpg"))
    fails = [r for r in rules if r["result"] == "fail"]
    out = {"reel": rid, "file": f, "passed": sum(r["result"] == "pass" for r in rules), "of": len(rules),
           "ready": not fails, "rules": rules, "contact_sheet": pic, "measures": m}
    if rid:
        hub.store().update("reels", lambda rs: [{**r, "check": {k: out[k] for k in ("passed", "of", "ready")} | {"rules": rules}}
                                                if r.get("id") == rid else r for r in rs or []])
    return out


if __name__ == "__main__":  # self-check of the rules on made-up numbers
    good = {"seconds": 30, "first_sound": 0.0, "gaps": [], "lufs": -14.2, "still": [], "frame0_motion": 6.0, "frame0_dark": False}
    assert all(r["result"] == "pass" for r in verdict(good))
    bad = {**good, "seconds": 70, "first_sound": 1.4, "gaps": [(3.0, 4.6)], "frame0_dark": True}
    assert [r["result"] for r in verdict(bad)][:3] == ["fail", "fail", "fail"]
    assert runs([False, True, True, False, True], 0.5) == [(0.5, 1.5), (2.0, 2.5)]
    print("check ok")
