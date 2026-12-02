"""Self-check for Research's logic: the audio match that finds a viral edit's cuts, most-replayed parts from a heatmap,
same-moment clips, YouTube result parsing, and the reference-video measures.  python engine/test_core.py"""
import os, sys, tempfile
os.environ["CLIPRIONE_DATA"] = tempfile.mkdtemp(prefix="cl-test-")  # never the real data folder
HERE = os.path.dirname(os.path.abspath(__file__))
# engine/secrets.py shadows Python's secrets module, which numpy.random needs: load numpy.random without engine/ first
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
import numpy as np, numpy.random  # noqa: E401
sys.modules.pop("secrets", None)
sys.path.insert(0, HERE)
import core, trends
from core import align, match, merge

rng = np.random.default_rng(1)
s = rng.normal(size=6000).astype(np.float32)
q = s[2300:2700] + 0.3 * rng.normal(size=400).astype(np.float32)  # a re-encoded, music-over copy of one shot
off, r = align(q, s)
assert off == 2300 and r > 0.8, (off, r)
off, r = align(rng.normal(size=400).astype(np.float32), s)  # a shot that is not in the source
assert r < 0.35, r
assert merge([(1.0, 2.0), (2.05, 3.0), (5.0, 6.0)]) == [(1.0, 3.0), (5.0, 6.0)]

# an edit of three shots (5-9 s, 14-19 s, 25-31 s of the source) with music over it: the cuts come back
edit = np.concatenate([s[500:900], s[1400:1900], s[2500:3100]])
edit = edit + 0.4 * rng.normal(size=len(edit)).astype(np.float32)
segs, how = match(edit, s)
want = [(5, 9), (14, 19), (25, 31)]
assert len(segs) == 3 and all(abs(a - x) < 0.3 and abs(b - y) < 0.3 for (a, b), (x, y) in zip(segs, want)), segs
assert match(rng.normal(size=1500).astype(np.float32), s)[0] is None  # an unrelated video is rejected

# most replayed: a 500 s video, 100 buckets, the start hot (everyone watches it), peaks at 200 s and 400 s
hm = [{"start_time": i * 5.0, "end_time": i * 5.0 + 5, "value": 0.2} for i in range(100)]
hm[0]["value"] = 1.0
for i in range(39, 43):
    hm[i]["value"] = 0.9
for i in range(79, 82):
    hm[i]["value"] = 0.7
chapters = [{"start_time": 0, "end_time": 300, "title": "Intro and run"}, {"start_time": 300, "end_time": 500, "title": "Boss"}]
parts = core.heat_parts(hm, 500, chapters, length=20, n=3)
assert 190 <= parts[0]["start"] <= 200 and parts[0]["end"] - parts[0]["start"] == 20, parts
assert 390 <= parts[1]["start"] <= 400 and parts[1]["chapter"] == "Boss" and parts[0]["chapter"] == "Intro and run", parts
assert all(p["start"] >= 15 for p in parts), parts  # the intro bump is not a most-replayed moment
assert all(a["end"] <= b["start"] or a["start"] >= b["end"] for a in parts for b in parts if a is not b)
assert core.heat_parts([], 100) == []
short = core.heat_parts([{"start_time": 0, "end_time": 10, "value": 1}], 10, length=30)
assert short and short[0]["start"] == 0 and short[0]["end"] == 10, short

# same moment: clips of one stream made within a clip's length of each other
cl = [{"id": "a", "streamer": "kai", "views": 900, "created": 1000, "seconds": 30},
      {"id": "b", "streamer": "kai", "views": 500, "created": 1020, "seconds": 25},
      {"id": "c", "streamer": "kai", "views": 400, "created": 5000, "seconds": 30},
      {"id": "d", "streamer": "speed", "views": 300, "created": 1010, "seconds": 30},
      {"id": "e", "streamer": "kai", "views": 200, "created": 9000, "seconds": 30}]
m = {c["id"]: c for c in core.mark_clips(cl, {"c"}, [{"streamer": "kai", "created": 9015, "seconds": 20}])}
assert m["b"]["same_moment"] == "a" and m["a"]["same_moment"] is None and m["d"]["same_moment"] is None
assert m["c"]["used"] and m["e"]["same_moment"] == "used", m
assert core.streamer_site("kick:xQc") == ("kick", "xqc") and core.streamer_site("https://www.twitch.tv/KaiCenat") == ("twitch", "kaicenat")
assert core.streamer_site("kick.com/adin") == ("kick", "adin") and core.streamer_site("speed") == ("twitch", "speed")

# YouTube results: view counts in their three spellings, ages, live streams left out
assert trends.views_of("1,869,395 views") == 1869395 and trends.views_of("15 thousand views") == 15000
assert trends.views_of("1.2M views") == 1200000 and trends.views_of("No views") == 0
assert abs(trends.age_of("15K views · 6h ago", now=100000) - (100000 - 6 * 3600)) < 1 and trends.age_of("no age") is None
page = {"contents": [
    {"videoRenderer": {"videoId": "aaaaaaaaaaa", "title": {"runs": [{"text": "Long one"}]},
                       "viewCountText": {"simpleText": "59,741 views"}, "lengthText": {"simpleText": "2:18"},
                       "ownerText": {"runs": [{"text": "Chan"}]}, "publishedTimeText": {"simpleText": "3 hours ago"}}},
    {"videoRenderer": {"videoId": "lllllllllll", "title": {"runs": [{"text": "Live"}]},
                       "viewCountText": {"runs": [{"text": "74,462"}, {"text": " watching"}]}}},
    {"x": [{"shortsLockupViewModel": {"accessibilityText": "GTA 6 vs 5, 15 thousand views, 6 hours ago - play Short",
                                       "onTap": {"innertubeCommand": {"reelWatchEndpoint": {"videoId": "sssssssssss"}}},
                                       "overlayMetadata": {"primaryText": {"content": "GTA 6 vs 5"},
                                                           "secondaryText": {"content": "15K views · 6h ago"}}}}]}]}
got = {v["id"]: v for v in trends.parse_results(page)}
assert set(got) == {"aaaaaaaaaaa", "sssssssssss"}, got
assert got["aaaaaaaaaaa"]["views"] == 59741 and got["aaaaaaaaaaa"]["seconds"] == 138 and got["sssssssssss"]["views"] == 15000

# one research pass with a fake YouTube: views per hour, history, niche totals; a later run without counts keeps them
fake = lambda q, sp, n: [{"id": "v1", "url": "u1", "title": "t", "views": 1000, "seconds": 20, "channel": "c"}] if sp == trends.TODAY_SHORTS else []
db = {}
trends.run(db, ["GTA"], [], log=lambda m: None, finder=fake, detailer=lambda u: {"ts": 0, "likes": 5, "reusable": True})
v = db["trends"]["videos"]["v1"]
assert v["reusable"] and v["vph"] > 0 and db["trends"]["niches"]["GTA"] == ["v1"] and db["trends"]["totals"]["GTA"][0][1] == 1000
trends.run(db, ["GTA"], [], log=lambda m: None, finder=lambda q, sp, n: [{**fake(q, sp, n)[0], "views": 0}] if sp == trends.TODAY_SHORTS else [],
           detailer=lambda u: {})
assert db["trends"]["videos"]["v1"]["history"][-1][1] == 1000, db["trends"]["videos"]["v1"]["history"]

# reference measures on a made-up video: red 2 s, green 1.5 s with a caption, blue 2.5 s; a click track at 120 BPM
from features.research import refs
import cv2, soundfile
tmp = tempfile.mkdtemp(prefix="cl-ref-")
vid, wav, mp4 = os.path.join(tmp, "v.avi"), os.path.join(tmp, "a.wav"), os.path.join(tmp, "ref.mp4")
w = cv2.VideoWriter(vid, cv2.VideoWriter_fourcc(*"MJPG"), 30, (360, 640))
for k in range(180):
    t = k / 30
    fr = np.zeros((640, 360, 3), np.uint8)
    fr[:] = (40, 40, 220) if t < 2 else (40, 200, 40) if t < 3.5 else (220, 60, 30)  # BGR
    fr[:, : 4 + k % 30] = fr[0, -1] // 2  # a little motion so the shots are not still pictures
    if 2 <= t < 3.5:
        cv2.putText(fr, "WAIT FOR IT", (20, 330), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 3)
    w.write(fr)
w.release()
sr = 16000
a = np.zeros(6 * sr, np.float32)
for b in np.arange(0, 6, 0.5):  # a click every 0.5 s = 120 BPM
    i = int(b * sr)
    a[i:i + 400] = 0.8 * np.sin(np.arange(400) * 2 * np.pi * 1000 / sr) * np.exp(-np.arange(400) / 80)
soundfile.write(wav, a, sr)
assert core.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-shortest", mp4]).returncode == 0
res = refs.measure(mp4, tmp)
assert len(res["cuts"]) == 2 and abs(res["cuts"][0] - 2.0) < 0.15 and abs(res["cuts"][1] - 3.5) < 0.15, res["cuts"]
assert [round(x) for x in res["shots"]] == [2, 2, 2] and abs(res["cut_rate"] - 20) < 1, res["shots"]  # 1.5 rounds to 2
assert res["tempo"]["bpm"] and abs(res["tempo"]["bpm"] - 120) < 3, res["tempo"]
hexes = [c["hex"] for c in res["colors"]]
assert any(int(h[1:3], 16) > 180 and int(h[3:5], 16) < 90 for h in hexes), hexes  # the red shot
assert res["text_seconds"] and all(2 <= t < 3.6 for t in res["text_seconds"]), res["text_seconds"]
assert res["text_frames"] and os.path.exists(res["text_frames"][0]["path"])
assert res["loudness"]["lufs"] is not None and len(res["loudness"]["curve"]) >= 11
assert 0 < res["brightness"]["avg"] < 1 and len(res["brightness"]["per_second"]) == 6
blank = np.full((640, 360), 90, np.uint8)
assert not refs.text_boxes(blank)
print("ok")
