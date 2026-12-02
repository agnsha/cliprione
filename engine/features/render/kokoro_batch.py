"""Speak several lines with Kokoro in one go (the model loads once). Runs in a Python that has kokoro-onnx (Settings > tts_python):
    python kokoro_batch.py job.json
job.json: {"voice": "am_michael", "speed": 1.0, "items": [{"text": "...", "out": "x.wav"}]}"""
import json, os, sys
import soundfile as sf
from kokoro_onnx import Kokoro

TTS = os.environ.get("CLIPRIONE_KOKORO_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "hyperframes", "tts")
LANGS = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}

job = json.load(open(sys.argv[1], encoding="utf-8"))
k = Kokoro(os.path.join(TTS, "models", "kokoro-v1.0.onnx"), os.path.join(TTS, "voices", "voices-v1.0.bin"))
voice = job["voice"]
for it in job["items"]:
    audio, sr = k.create(it["text"], voice=voice, speed=float(job.get("speed", 1.0)), lang=LANGS.get(voice[0], "en-us"))
    sf.write(it["out"], audio, sr)
    print("ok", it["out"], flush=True)
