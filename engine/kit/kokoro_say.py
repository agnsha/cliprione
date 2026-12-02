"""python kokoro_say.py <voice> <speed> <out.wav> <text>   (any Python with kokoro-onnx and soundfile installed)
Model files: CLIPRIONE_KOKORO_DIR (default ~/.cache/hyperframes/tts) holding models/kokoro-v1.0.onnx and voices/voices-v1.0.bin."""
import os, sys, soundfile as sf
from kokoro_onnx import Kokoro
D = os.environ.get("CLIPRIONE_KOKORO_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "hyperframes", "tts")
k = Kokoro(os.path.join(D, "models", "kokoro-v1.0.onnx"), os.path.join(D, "voices", "voices-v1.0.bin"))
v, sp, out, txt = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
a, sr = k.create(txt, voice=v, speed=sp, lang="en-gb" if v[0] == "b" else "en-us")
sf.write(out, a, sr)
