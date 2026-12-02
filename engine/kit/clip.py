"""STREAMER / GAMEPLAY CLIP with word-by-word captions (made automatically), a hook box and an end question.
Your hit with this was the Speed pirate token clip (21.9k, 75.6% stayed): it rode a live search term.
Plain re-uploads of streamers flop, so put the searched thing in the hook and the title.

    python clip.py recipes/clip_example.json

Layouts:
  "full"     - one 9:16 crop of the video (centre = 0..1 across the width)
  "facecam"  - facecam on top, gameplay below; give "cam" and "game" as "w:h:x:y" boxes in the source
"""
import os
from common import ASS_HEAD, OUTDIR, SFX, ass_text, load_recipe, probe_wh, render, src, sub_path, ts

r = load_recipe()
f = src(r["file"])
t0, t1 = float(r["start"]), float(r["end"])
dur = t1 - t0
out = os.path.join(OUTDIR, r["name"] + ".mp4")
os.makedirs(OUTDIR, exist_ok=True)


def transcribe():
    """Speech-to-text for just this part of the video (first run downloads a ~500 MB model)."""
    import subprocess, wave
    import numpy as np
    from faster_whisper import WhisperModel
    wav = os.path.join(OUTDIR, r["name"] + ".wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t0), "-t", str(dur), "-i", f, "-vn", "-ac", "1",
                    "-ar", "16000", wav], check=True)
    wf = wave.open(wav)
    a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    wf.close()
    os.remove(wav)
    print("  making captions (speech-to-text)...")
    segs, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(
        a, language=r.get("language", "en"), word_timestamps=True, vad_filter=True)
    return [(w.start, w.end, w.word.strip()) for s in segs for w in s.words]


def two_lines(t, limit=20):
    t = ass_text(t)
    if "\\N" in t or len(t) <= limit:
        return t
    ws = t.split()
    k = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(t) / 2))
    return " ".join(ws[:k]) + "\\N" + " ".join(ws[k:])


facecam = r.get("layout", "full") == "facecam"
capy = r.get("caption_y", 760 if facecam else 1250)
ass = ASS_HEAD + [
    "Style: Cap,Arial Black,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,7,3,5,60,60,0,1",
    "Style: Hook,Arial Black,78,&H0000E5FF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,18,0,8,50,50,90,1",
    "", "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]
if r.get("hook"):
    ass.append(f"Dialogue: 2,{ts(0)},{ts(2.6)},Hook,,0,0,0,,{{\\fad(0,150)}}{two_lines(r['hook'])}")
words = transcribe() if r.get("captions", True) else []
i = 0
while i < len(words):  # chunks of up to 3 words, the word being said is yellow
    chunk = [words[i]]
    while len(chunk) < 3 and i + len(chunk) < len(words) and words[i + len(chunk)][0] - chunk[-1][1] < 0.35:
        chunk.append(words[i + len(chunk)])
    for k, (ws, we, _) in enumerate(chunk):
        nxt = words[i + len(chunk)][0] if i + len(chunk) < len(words) else dur
        end = chunk[k + 1][0] if k + 1 < len(chunk) else min(max(we, ws + 0.25), nxt)
        if end - ws < 0.02:
            continue
        txt = " ".join(("{\\c&H0000E5FF&}" + ass_text(c[2]).upper() + "{\\c&H00FFFFFF&}") if j == k
                       else ass_text(c[2]).upper() for j, c in enumerate(chunk))
        n = len(" ".join(c[2] for c in chunk))
        fs = 84 if n <= 15 else max(54, int(84 * 15 / n))
        ass.append(f"Dialogue: 1,{ts(ws)},{ts(end)},Cap,,0,0,0,,{{\\pos(540,{capy})\\fs{fs}}}{txt}")
    i += len(chunk)
if r.get("question"):
    ass.append(f"Dialogue: 3,{ts(dur - 3.0)},{ts(dur)},Hook,,0,0,0,,{{\\an5\\pos(540,1150)\\fad(150,0)}}"
               f"{two_lines(r['question'])}")
ass_path = os.path.join(OUTDIR, r["name"] + ".ass")
open(ass_path, "w", encoding="utf-8").write("\n".join(ass) + "\n")

if facecam:
    v = (f"[0:v]split[a][b];[a]crop={r['cam']},scale=1080:700:flags=lanczos[cam];"
         f"[b]crop={r['game']},scale=1080:1220:flags=lanczos[game];[cam][game]vstack")
else:
    w, h = probe_wh(f)
    cw = min(w, int(h * 9 / 16)) // 2 * 2
    x = max(0, min(w - cw, int(w * r.get("centre", 0.5) - cw / 2)))
    v = f"[0:v]crop={cw}:{h}:{x}:0,scale=1080:1920:flags=lanczos"
fc = [f"{v},setsar=1,eq=saturation=1.12:contrast=1.04,subtitles='{sub_path(ass_path)}'[v]"]
inputs = ["-ss", str(t0), "-t", str(dur), "-i", f]
labels = "[0:a]"
for k, (name, at) in enumerate(r.get("sfx", []), start=1):  # e.g. ["boom", 4.2] = assets/sfx/boom.ogg at 4.2 s
    inputs += ["-i", name if os.path.isabs(name) else os.path.join(SFX, name + ".ogg")]
    d = int(at * 1000)
    fc.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.55,adelay={d}|{d}[s{k}]")
    labels += f"[s{k}]"
fc.append(f"{labels}amix=inputs={len(r.get('sfx', [])) + 1}:duration=first:normalize=0,alimiter=limit=0.95[aout]")
render(inputs, fc, ["-map", "[v]", "-map", "[aout]"], out, dur)
