"""Shared helpers for the reel kit. You don't need to edit this file."""
import json, os, subprocess, sys, time

KIT = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(KIT, "assets", "logos")
SFX = os.environ.get("CLIPRIONE_SFX") or os.path.join(KIT, "assets", "sfx")  # recipe sounds by name: <SFX>/boom.ogg
OUTDIR = os.environ.get("CLIPRIONE_KIT_OUT") or os.path.join(KIT, "out")      # Cliprione passes a folder in its data
PROG = os.environ.get("CLIPRIONE_PROGRESS")  # optional progress json for an outside progress bar

ASS_HEAD = ["[Script Info]", "WrapStyle: 2", "PlayResX: 1080", "PlayResY: 1920", "ScriptType: v4.00+", "",
            "[V4+ Styles]",
            "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,"
            "Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,"
            "MarginV,Encoding"]


def load_recipe():
    if len(sys.argv) < 2:
        sys.exit(f"usage: python {os.path.basename(sys.argv[0])} recipes/<your recipe>.json")
    path = sys.argv[1]
    r = json.load(open(path, encoding="utf-8"))
    r.setdefault("name", os.path.splitext(os.path.basename(path))[0])
    return r


def src(f):
    """A footage path: either a full path, or a file name inside kit/src."""
    p = f if os.path.isabs(f) else os.path.join(KIT, "src", f)
    if not os.path.exists(p):
        sys.exit(f"footage not found: {p}\n  download it first:  python get.py <youtube link>")
    return p


HILITE = "&H003FD3F5&"  # yellow #F5D33F for *keyword* in recipe text


def ass_text(t, base="&H00FFFFFF&"):
    """Write a line break as | in recipes; this turns it into a subtitle line break.
    Wrap a word in *stars* to make it yellow (base = the line's normal colour)."""
    import re
    t = t.replace("{", "(").replace("}", ")").replace("|", r"\N")
    return re.sub(r"\*([^*]+)\*", lambda m: "{\\c" + HILITE + "}" + m.group(1) + "{\\c" + base + "}", t)


def ts(s):
    s = max(0.0, s)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def sub_path(p):
    return p.replace("\\", "/").replace(":", "\\:")


def probe_wh(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", f], capture_output=True, text=True).stdout
    w, h = map(int, o.strip().split(",")[:2])
    return w, h


def render(inputs, fc, maps, out, seconds, fps=60):
    """Run ffmpeg, show progress, then also write a smaller _phone copy (under 30 MB for phone transfer)."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), *maps, "-t", f"{seconds:.3f}",
           "-r", str(fps), "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-progress", "pipe:1", out]
    frames, start = int(seconds * fps), int(time.time() * 1000)
    label = f"Rendering {os.path.basename(out)}"

    def prog(done):
        if not PROG:
            return
        try:
            os.makedirs(os.path.dirname(PROG), exist_ok=True)
            json.dump({"label": label, "done": done, "total": frames, "unit": "frames", "startedAt": start},
                      open(PROG + ".tmp", "w"))
            os.replace(PROG + ".tmp", PROG)
        except OSError:
            pass

    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    for line in p.stdout:
        if line.startswith("frame="):
            done = min(frames, int(line.split("=")[1]))
            prog(done)
            print(f"\r  {label}: {100 * done // max(frames, 1)}%", end="", flush=True)
    if p.wait() != 0:
        sys.exit("\nffmpeg failed - check the timestamps and file names in your recipe")
    prog(frames)
    phone = out[:-4] + "_phone.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                    "-c:a", "copy", "-movflags", "+faststart", phone], check=True)
    print(f"\n  done: {out}\n  phone copy: {phone}")
