"""Reference videos ("edit like this"), measured on this PC: cuts and cut rate, shot lengths, brightness, dominant
colours, loudness curve, tempo, and frames that carry text on screen. No AI and no upload: numbers from the file."""
import os, re, subprocess
import numpy as np
import core

FPS = 15  # a cut is found to 1/15 s; enough for the fastest edits people make


def read_frames(f, seconds, fps=FPS, w=64, h=64):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", str(seconds), "-i", f, "-vf", f"fps={fps},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, creationflags=core.NOWIN).stdout
    n = len(raw) // (w * h * 3)
    return np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)


def find_cuts(fr, fps=FPS, min_shot=0.25):
    """Hard cuts: a jump in the colour mix and the picture together, well above the moment's usual motion."""
    if len(fr) < 3:
        return []
    q = (fr // 64).astype(np.int32)
    idx = q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]
    hist = np.stack([np.bincount(i.ravel(), minlength=64) for i in idx]).astype(np.float32)
    hist /= hist.sum(1, keepdims=True)
    hd = np.abs(np.diff(hist, axis=0)).sum(1) / 2
    pd = np.minimum(1, 3 * np.abs(np.diff(fr.astype(np.float32), axis=0)).mean((1, 2, 3)) / 255)
    score = (hd + pd) / 2
    out, last = [], -1e9
    for i, s in enumerate(score):
        lo, hi = max(0, i - fps), min(len(score), i + fps + 1)
        local = np.median(np.delete(score[lo:hi], i - lo)) if hi - lo > 1 else 0
        t = (i + 1) / fps
        if s > max(0.25, 3 * local) and t - last >= min_shot:
            out.append(round(t, 2))
            last = t
    return out


def dominant_colors(fr, k=5):
    import cv2
    px = fr[:: max(1, len(fr) // 40)].reshape(-1, 3).astype(np.float32)
    if len(px) < k:
        return []
    cv2.setRNGSeed(1)
    _, lab, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3,
                             cv2.KMEANS_PP_CENTERS)
    share = np.bincount(lab.ravel(), minlength=k) / len(lab)
    return [{"hex": "#%02x%02x%02x" % tuple(int(c) for c in cen[i]), "share": round(float(share[i]), 3)}
            for i in np.argsort(-share)]


def tempo(a, rate=16000):
    """Beats per minute from the onsets' autocorrelation, or None when there is no steady beat."""
    hop = rate // 100
    n = len(a) // hop
    if n < 300:  # under 3 s: too short to call a beat
        return {"bpm": None, "confidence": 0.0}
    e = np.log1p(1000 * np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1)))
    on = np.maximum(0, np.diff(e))
    on = on - on.mean()
    ac = np.correlate(on, on, "full")[len(on) - 1:]
    if ac[0] <= 0:
        return {"bpm": None, "confidence": 0.0}
    lags = np.arange(33, 101)  # 180 to 60 BPM at 100 frames a second
    best = int(lags[np.argmax(ac[lags])])
    conf = float(ac[best] / ac[0])
    y0, y1, y2 = ac[best - 1], ac[best], ac[best + 1]
    frac = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) else 0
    bpm = 6000 / (best + frac)
    return {"bpm": round(bpm, 1) if conf >= 0.1 else None, "confidence": round(conf, 2)}


def loudness_curve(a, rate=16000, step=0.5):
    hop = int(rate * step)
    n = len(a) // hop
    if not n:
        return []
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1))
    return [round(float(x), 1) for x in np.maximum(-60, 20 * np.log10(rms + 1e-9))]


def lufs(f, seconds):
    p = core.run(["ffmpeg", "-nostats", "-t", str(seconds), "-i", f, "-af", "ebur128", "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", p.stderr or "")
    return float(m[-1]) if m else None


def text_boxes(gray):
    """Boxes that look like a line of text: wide, a readable height, dense in strokes."""
    import cv2
    H, W = gray.shape
    grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    _, bw = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    # long vertical edges (a pillar, a frame border) would glue a caption to the rest of the picture
    bw = cv2.subtract(bw, cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, H // 8))))
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (max(9, W // 14), 3)))  # joins the words of a line
    cnts, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if not (w > 2 * h and 0.015 * H < h < 0.15 * H and w > 0.12 * W):
            continue
        if cv2.countNonZero(bw[y:y + h, x:x + w]) / (w * h) < 0.45:
            continue
        roi = gray[y:y + h, x:x + w]
        _, b = cv2.threshold(roi, 0, 1, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        flips = np.abs(np.diff(b.astype(np.int8), axis=1)).sum(1).mean()  # letters flip light/dark often along a row
        if flips >= w / h:
            boxes.append((int(x), int(y), int(w), int(h)))
    return boxes


def text_times(f, seconds, w=360):
    """Seconds (one frame a second) whose picture carries text."""
    h = w * 16 // 9
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", str(seconds), "-i", f, "-vf",
                          f"fps=1,scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, creationflags=core.NOWIN).stdout
    n = len(raw) // (w * h)
    g = np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w)
    return [i + 0.5 for i in range(n) if text_boxes(g[i])], n


def measure(f, out_dir, max_seconds=180):
    """Everything the page and the AI read about one reference video. Only the first max_seconds are measured."""
    total = core.duration(f)
    sec = min(total, max_seconds)
    fr = read_frames(f, sec)
    cuts = find_cuts(fr)
    bounds = [0.0] + cuts + [round(len(fr) / FPS, 2)]
    shots = [round(b - a, 2) for a, b in zip(bounds, bounds[1:]) if b > a]
    luma = (fr.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean((1, 2)) / 255 if len(fr) else np.zeros(0)
    per_s = [round(float(luma[i:i + FPS].mean()), 3) for i in range(0, len(luma), FPS)]
    a = core.audio(f, rate=16000, seconds=sec)
    curve = loudness_curve(a)
    texts, sampled = text_times(f, sec)
    shots_dir = os.path.join(out_dir, "text")
    os.makedirs(shots_dir, exist_ok=True)
    keep = texts[:: max(1, len(texts) // 6)][:6]
    text_frames = []
    for t in keep:
        p = os.path.join(shots_dir, f"text_{t:06.1f}.jpg")
        core.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", f, "-frames:v", "1", "-vf", "scale=360:-2", p])
        if os.path.exists(p):
            text_frames.append({"at": t, "path": p})
    return {"seconds": round(total, 2), "measured_seconds": round(sec, 2), "cuts": cuts,
            "cut_rate": round(len(cuts) / sec * 60, 1) if sec else 0,  # cuts a minute
            "shots": shots, "shot_avg": round(float(np.mean(shots)), 2) if shots else None,
            "shot_median": round(float(np.median(shots)), 2) if shots else None,
            "brightness": {"avg": round(float(luma.mean()), 3) if len(luma) else None, "per_second": per_s},
            "colors": dominant_colors(fr),
            "loudness": {"lufs": lufs(f, sec), "peak_db": max(curve) if curve else None, "step": 0.5, "curve": curve},
            "tempo": tempo(a), "text_seconds": texts, "text_share": round(len(texts) / sampled, 2) if sampled else 0,
            "text_frames": text_frames}
