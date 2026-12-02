"""Voices: Kokoro on this PC, Microsoft edge-tts, ElevenLabs with the user's key. Every line comes back as a wav
plus word timings, which drive the beat timing and the word-by-word captions. Lines are cached by their words and voice."""
import asyncio, base64, difflib, hashlib, importlib.util, json, os, re, subprocess, threading, time
import numpy as np
import soundfile as sf
import requests
import sys
import hub

# engine/vault.py (DPAPI) loaded by path: "import secrets" could give the standard library module of that name
_spec = importlib.util.spec_from_file_location("cliprione_secrets", os.path.join(hub.ROOT, "engine", "vault.py"))
seal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seal)

# Kokoro runs in any Python that has kokoro-onnx: Settings > Folders (tts_python), else the engine's own Python
kokoro_py = lambda: hub.GLOBAL.get("tts_python") or sys.executable
KOKORO_VOICES = os.path.join(os.path.expanduser("~"), ".cache", "hyperframes", "tts", "voices", "voices-v1.0.bin")
BATCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kokoro_batch.py")
ELEVEN = "https://api.elevenlabs.io/v1"
DEFAULT = {"engine": "kokoro", "voice": "am_michael", "speed": 1.0}
ENGINES = ("kokoro", "edge", "elevenlabs")
NOWIN = 0x08000000 if os.name == "nt" else 0
ACCENTS = {"a": "American", "b": "British", "e": "Spanish", "f": "French", "h": "Hindi", "i": "Italian", "j": "Japanese",
           "p": "Portuguese", "z": "Chinese"}
_whisper, _wlock = [None], threading.Lock()


def cache_dir():
    d = os.path.join(hub.DATA, "voice_cache")
    os.makedirs(d, exist_ok=True)
    return d


def settings():
    s = hub.GLOBAL.get("voices") or {}
    return {"default": {**DEFAULT, **(s.get("default") or {})}, "has_key": bool(s.get("elevenlabs_key_enc"))}


def eleven_key():
    sealed = (hub.GLOBAL.get("voices") or {}).get("elevenlabs_key_enc")
    if not sealed:
        raise hub.HttpError(400, "no ElevenLabs key saved: add it on the Voices page, or pick a Kokoro or edge voice")
    try:
        return seal.unlock(sealed)
    except (OSError, ValueError) as e:
        raise hub.HttpError(400, f"the saved ElevenLabs key could not be opened ({e}); enter it again on the Voices page")


# ---------- voice lists ----------

def kokoro_voices():
    try:
        names = sorted(np.load(KOKORO_VOICES).files)
    except OSError:
        return []
    return [{"id": n, "name": n.split("_", 1)[1].title(), "accent": ACCENTS.get(n[0], n[0]),
             "gender": "female" if n[1] == "f" else "male", "lang": n[0]} for n in names]


def edge_voices():
    p = os.path.join(hub.DATA, "edge_voices.json")
    if os.path.isfile(p) and time.time() - os.path.getmtime(p) < 7 * 86400:
        return json.load(open(p, encoding="utf-8"))
    import edge_tts
    try:
        raw = asyncio.run(edge_tts.list_voices())
    except Exception:
        return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else []
    vs = [{"id": v["ShortName"], "name": v["ShortName"].split("-")[-1].replace("Neural", ""), "accent": v["Locale"],
           "gender": v["Gender"].lower(), "lang": v["Locale"][:2]} for v in raw]
    json.dump(vs, open(p, "w", encoding="utf-8"))
    return vs


def eleven_voices():
    if not settings()["has_key"]:
        return []
    p = os.path.join(hub.DATA, "eleven_voices.json")
    if os.path.isfile(p) and time.time() - os.path.getmtime(p) < 86400:
        return json.load(open(p, encoding="utf-8"))
    r = requests.get(f"{ELEVEN}/voices", headers={"xi-api-key": eleven_key()}, timeout=20)
    if r.status_code != 200:
        raise hub.HttpError(400, f"ElevenLabs refused the key (HTTP {r.status_code}); check it on the Voices page")
    vs = [{"id": v["voice_id"], "name": v.get("name") or v["voice_id"], "accent": (v.get("labels") or {}).get("accent", ""),
           "gender": (v.get("labels") or {}).get("gender", ""), "lang": "en"} for v in r.json().get("voices", [])]
    json.dump(vs, open(p, "w", encoding="utf-8"))
    return vs


def check(engine, voice, speed):
    if engine not in ENGINES:
        raise hub.HttpError(400, f"voice engine must be one of {', '.join(ENGINES)}")
    if not voice or not isinstance(voice, str):
        raise hub.HttpError(400, "pick a voice: list_voices shows them")
    if engine == "kokoro" and voice not in {v["id"] for v in kokoro_voices()}:
        raise hub.HttpError(400, f"no Kokoro voice '{voice}'; try am_michael, af_heart or bm_george")
    if engine == "edge" and not re.fullmatch(r"[a-z]{2,3}-[A-Za-z]{2,4}(-[A-Za-z]+)?-\w+Neural", voice):
        raise hub.HttpError(400, f"'{voice}' is not an edge voice name; they look like en-US-AndrewNeural")
    try:
        speed = float(speed)
    except (TypeError, ValueError):
        raise hub.HttpError(400, "speed is a number like 1.0 (0.7 slow, 1.3 fast)")
    if not 0.6 <= speed <= 1.6:
        raise hub.HttpError(400, "speed goes from 0.6 to 1.6")
    return engine, voice, round(speed, 2)


# ---------- word timings ----------

def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def align(script, heard):
    """The script's own words (spelling, numbers, punctuation) on the times the voice said them.
    heard: [(start, end, word)] from the TTS engine or from speech-to-text. Words it missed are spread by length."""
    toks = script.split()
    if not toks:
        return []
    if not heard:
        return []
    a, b = [_norm(t) for t in toks], [_norm(h[2]) for h in heard]
    times = [None] * len(toks)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = (heard[j1 + k][0], heard[j1 + k][1])
        elif tag == "replace":  # "$4,000" said as "four thousand": the script words share that stretch of time
            _spread(toks, times, i1, i2, heard[j1][0], heard[j2 - 1][1])
    i = 0
    while i < len(toks):  # script words nobody heard: share the gap between their neighbours
        if times[i] is None:
            j = i
            while j < len(toks) and times[j] is None:
                j += 1
            lo = times[i - 1][1] if i else (heard[0][0] if heard else 0.0)
            hi = times[j][0] if j < len(toks) else max(lo + 0.25 * (j - i), heard[-1][1])
            _spread(toks, times, i, j, lo, max(hi, lo + 0.12 * (j - i)))
            i = j
        i += 1
    return [{"w": t, "start": round(s, 3), "end": round(max(e, s + 0.06), 3)} for t, (s, e) in zip(toks, times)]


def _spread(toks, times, i1, i2, lo, hi):
    lens = [max(1, len(_norm(t))) for t in toks[i1:i2]]
    tot, at = sum(lens), lo
    for k, n in enumerate(lens):
        d = (hi - lo) * n / tot
        times[i1 + k] = (at, at + d)
        at += d


def estimate(text, start=0.0, wps=2.7):
    """Word times when nothing was spoken (silent reels, quick previews): an even talking pace."""
    toks = text.split()
    out, at = [], start
    for t in toks:
        d = max(0.18, len(_norm(t)) / (wps * 4.6))
        out.append({"w": t, "start": round(at, 3), "end": round(at + d, 3)})
        at += d + 0.04
    return out


def _transcribe(wav):
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, creationflags=NOWIN).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    with _wlock:
        if _whisper[0] is None:
            _whisper[0] = WhisperModel("base", device="cpu", compute_type="int8")
        segs, _ = _whisper[0].transcribe(a, language="en", word_timestamps=True)
        return [(float(w.start), float(w.end), w.word.strip()) for s in segs for w in s.words]


def _trim(wav, words):
    """Cut the engine's silent lead-in and tail (keeps 40 ms) so beats follow each other tightly."""
    a, sr = sf.read(wav, dtype="float32", always_2d=True)
    loud = np.flatnonzero(np.abs(a).max(1) > 0.012)
    if not len(loud):
        return len(a) / sr, words
    s, e = max(0, loud[0] - int(0.04 * sr)), min(len(a), loud[-1] + int(0.06 * sr))
    sf.write(wav, a[s:e], sr)
    off = s / sr
    return (e - s) / sr, [(max(0.0, h[0] - off), max(0.0, h[1] - off), h[2]) for h in words]


# ---------- engines ----------

def _to_wav(src, wav):
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ac", "1", "-ar", "24000", wav],
                       capture_output=True, text=True, creationflags=NOWIN)
    if p.returncode != 0:
        raise hub.HttpError(500, "could not read the voice audio: " + p.stderr[-200:])


def _kokoro(items, voice, speed):
    if not os.path.isfile(kokoro_py()):
        raise hub.HttpError(500, f"no Python for Kokoro at {kokoro_py()}; set it in Settings or pick an edge voice")
    job = os.path.join(cache_dir(), f"job_{os.getpid()}_{threading.get_ident()}.json")
    json.dump({"voice": voice, "speed": speed, "items": [{"text": t, "out": w} for t, w in items]},
              open(job, "w", encoding="utf-8"))
    try:
        p = subprocess.run([kokoro_py(), BATCH, job], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60 + 30 * len(items), creationflags=NOWIN)
    finally:
        os.remove(job)
    if p.returncode != 0:
        raise hub.HttpError(500, "Kokoro failed: " + (p.stderr or p.stdout)[-300:])
    return [_transcribe(w) for _, w in items]


def _edge(text, voice, speed, wav):
    import edge_tts

    async def go():
        c = edge_tts.Communicate(text, voice, rate=f"{round((speed - 1) * 100):+d}%", boundary="WordBoundary")
        words, mp3 = [], bytearray()
        async for ch in c.stream():
            if ch["type"] == "audio":
                mp3 += ch["data"]
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
        return bytes(mp3), words
    try:
        mp3, words = asyncio.run(go())
    except Exception as e:
        raise hub.HttpError(502, f"edge-tts did not answer ({e}); check the internet connection or use a Kokoro voice")
    tmp = wav[:-4] + ".mp3"
    open(tmp, "wb").write(mp3)
    _to_wav(tmp, wav)
    os.remove(tmp)
    return words


def _eleven(text, voice, speed, wav):
    r = requests.post(f"{ELEVEN}/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                      headers={"xi-api-key": eleven_key(), "Content-Type": "application/json"},
                      json={"text": text, "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": max(0.7, min(1.2, speed))}},
                      timeout=120)
    if r.status_code != 200:
        raise hub.HttpError(502, f"ElevenLabs said HTTP {r.status_code}: {r.text[:160]}")
    d = r.json()
    tmp = wav[:-4] + ".mp3"
    open(tmp, "wb").write(base64.b64decode(d["audio_base64"]))
    _to_wav(tmp, wav)
    os.remove(tmp)
    al = d.get("alignment") or {}
    words, cur, s0 = [], "", None
    for ch, s, e in zip(al.get("characters", []), al.get("character_start_times_seconds", []),
                        al.get("character_end_times_seconds", [])):
        if ch.isspace():
            if cur:
                words.append((s0, last, cur))
            cur, s0 = "", None
            continue
        cur, s0, last = cur + ch, s if s0 is None else s0, e
    if cur:
        words.append((s0, last, cur))
    return words


def synthesize_many(lines, engine=None, voice=None, speed=None):
    """[text] -> [{path, duration, words: [{w, start, end}]}] in order; empty lines come back as None."""
    d = settings()["default"]
    engine, voice, speed = check(engine or d["engine"], voice or d["voice"], speed or d["speed"])
    out, todo = [None] * len(lines), []
    for i, text in enumerate(lines):
        text = re.sub(r"\s+", " ", (text or "").replace("*", "")).strip()
        if not text:
            continue
        key = hashlib.sha1(f"{engine}|{voice}|{speed}|{text}".encode()).hexdigest()[:16]
        wav, meta = os.path.join(cache_dir(), key + ".wav"), os.path.join(cache_dir(), key + ".json")
        if os.path.isfile(wav) and os.path.isfile(meta):
            out[i] = json.load(open(meta, encoding="utf-8"))
        else:
            todo.append((i, text, wav, meta))
    if engine == "kokoro" and todo:
        heard = _kokoro([(t, w) for _, t, w, _ in todo], voice, speed)
    else:
        heard = [(_edge if engine == "edge" else _eleven)(t, voice, speed, w) for _, t, w, _ in todo]
    for (i, text, wav, meta), h in zip(todo, heard):
        dur, h = _trim(wav, h)
        words = align(text, h) or estimate(text)
        rec = {"path": wav, "duration": round(dur, 3), "words": words, "engine": engine, "voice": voice, "speed": speed,
               "text": text}
        json.dump(rec, open(meta, "w", encoding="utf-8"), ensure_ascii=False)
        out[i] = rec
    return out


def cached(text, engine, voice, speed):
    """The line's voice if it was made before, else None (previews use this to stay fast)."""
    text = re.sub(r"\s+", " ", (text or "").replace("*", "")).strip()
    key = hashlib.sha1(f"{engine}|{voice}|{round(float(speed), 2)}|{text}".encode()).hexdigest()[:16]
    meta = os.path.join(cache_dir(), key + ".json")
    return json.load(open(meta, encoding="utf-8")) if os.path.isfile(meta) else None


# ---------- tools and routes ----------

@hub.tool("synthesize_voice", "Speak a line: returns the wav path, its length and each word's start and end time. "
          "Engines: kokoro (on this PC), edge (Microsoft voices, needs internet), elevenlabs (the user's key). "
          "Leave engine/voice/speed out to use the default voice.",
          {"text": {"type": "string"}, "engine": {"type": "string", "enum": list(ENGINES)},
           "voice": {"type": "string", "description": "e.g. am_michael, af_heart, bm_george, en-US-AndrewNeural"},
           "speed": {"type": "number", "description": "0.6 to 1.6, 1 = normal"}}, required=["text"])
def synthesize_voice(args):
    text = (args.get("text") or "").strip()
    if not text:
        raise hub.HttpError(400, "give the text to speak")
    if len(text) > 2000:
        raise hub.HttpError(400, "that line is over 2000 characters; split it into beats")
    return synthesize_many([text], args.get("engine"), args.get("voice"), args.get("speed"))[0]


@hub.tool("list_voices", "The voices there are, by engine (kokoro, edge, elevenlabs when a key is saved), and the default.",
          {"engine": {"type": "string", "enum": list(ENGINES)},
           "lang": {"type": "string", "description": "two-letter language for edge voices, default en"}})
def list_voices(args):
    eng, lang = args.get("engine"), (args.get("lang") or "en").lower()
    out = {"default": settings()["default"], "has_key": settings()["has_key"]}
    if eng in (None, "kokoro"):
        out["kokoro"] = kokoro_voices()
    if eng in (None, "edge"):
        out["edge"] = [v for v in edge_voices() if v["lang"] == lang]
    if eng in (None, "elevenlabs"):
        try:
            out["elevenlabs"] = eleven_voices()
        except hub.HttpError as e:
            out["elevenlabs"], out["elevenlabs_error"] = [], str(e)
    return out


@hub.tool("set_voice", "Set the default voice and speed every voiced reel uses unless the reel picks its own.",
          {"engine": {"type": "string", "enum": list(ENGINES)}, "voice": {"type": "string"}, "speed": {"type": "number"}},
          required=["engine", "voice"], writes=True)
def set_voice(args):
    engine, voice, speed = check(args.get("engine"), args.get("voice"), args.get("speed", 1.0))
    hub.GLOBAL.update("voices", lambda v: {**(v or {}), "default": {"engine": engine, "voice": voice, "speed": speed}})
    hub.emit(f"Default voice is now {voice} ({engine}, speed {speed})", "info", "Render")
    return settings()


@hub.route("GET", "/api/voices")
def voices_route(req):
    return list_voices({"engine": req.query.get("engine"), "lang": req.query.get("lang")})


@hub.route("POST", "/api/voices/default")
def default_route(req):
    return set_voice(req.body)


@hub.route("POST", "/api/voices/sample")
def sample_route(req):
    return synthesize_voice(req.body)


@hub.route("POST", "/api/voices/key")
def key_route(req):
    """Save (sealed with Windows DPAPI) or remove the ElevenLabs key. The key is never sent back."""
    key = (req.body.get("key") or "").strip()
    if key and not re.fullmatch(r"[A-Za-z0-9_\-]{20,120}", key):
        raise hub.HttpError(400, "that does not look like an ElevenLabs key (letters and digits, from Profile > API keys)")
    sealed = seal.lock(key) if key else ""
    hub.GLOBAL.update("voices", lambda v: {**(v or {}), "elevenlabs_key_enc": sealed})
    try:
        os.remove(os.path.join(hub.DATA, "eleven_voices.json"))
    except OSError:
        pass
    hub.emit("ElevenLabs key saved" if key else "ElevenLabs key removed", "info", "Render")
    return settings()


@hub.route("POST", "/api/voices/test")
def test_route(req):
    """Try the saved ElevenLabs key against its voice list."""
    try:
        os.remove(os.path.join(hub.DATA, "eleven_voices.json"))
    except OSError:
        pass
    vs = eleven_voices()
    if not settings()["has_key"]:
        raise hub.HttpError(400, "no ElevenLabs key saved yet")
    return {"ok": True, "voices": len(vs)}
