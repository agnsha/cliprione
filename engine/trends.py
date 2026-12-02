"""Viral research: today's most viewed Shorts per niche on YouTube, views per hour, and their growth across runs.
Search results come from YouTube's own results page (yt-dlp's search no longer carries view counts);
upload time, likes and licence come from yt-dlp, once per video."""
import json, re, time
from concurrent.futures import ThreadPoolExecutor
import requests
import core

NICHES = {
    "GTA": ["gta 6"], "Gaming": ["gaming", "gameplay"], "Streamers": ["kai cenat", "ishowspeed", "twitch clips"],
    "Minecraft": ["minecraft"], "Fortnite": ["fortnite"], "Football": ["football"], "Basketball": ["nba"],
    "Comedy": ["funny"], "Music": ["music"], "Movies": ["movie scene"], "Anime": ["anime"], "Cars": ["cars"],
    "Tech": ["tech"], "Money": ["money", "business"], "Fitness": ["gym"], "Food": ["food"], "Animals": ["animals"],
    "News": ["news"], "Podcasts": ["podcast clip"], "Beauty": ["makeup"],
}
DEFAULT_NICHES = ["GTA", "Gaming", "Streamers", "Comedy", "Football", "Money"]
# YouTube search filters (base64 protobuf, as its filter menu writes them). Its new menu no longer sorts Shorts
# by views, so we take the day's Shorts and sort them ourselves.
TODAY_SHORTS = "EgQIAhAJ"           # uploaded today, type Shorts
WEEK_SHORTS = "EgQIAxAJ"            # this week, type Shorts: early in the day "today" can come back empty
WEEK_SHORT_REUSE = "EgYIAxgBMAE="   # this week, under 4 min, Creative Commons
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def views_of(text):
    """'1,869,395 views', '15 thousand views', '1.2M views', 'No views' -> int."""
    t = (text or "").lower().replace(",", "")
    m = re.search(r"([\d.]+)\s*(thousand|million|billion|k|m|b)?\b", t)
    if not m:
        return 0
    mult = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9}.get(m.group(2) or "", 1)
    return int(float(m.group(1)) * mult)


def age_of(text, now=None):
    """'6h ago', '6 hours ago', '2d ago' -> approximate upload unix time, or None."""
    m = re.search(r"(\d+)\s*(s|sec|second|m|min|minute|h|hour|d|day|w|week)s?\b\s*ago", (text or "").lower())
    if not m:
        return None
    unit = {"s": 1, "sec": 1, "second": 1, "m": 60, "min": 60, "minute": 60, "h": 3600, "hour": 3600,
            "d": 86400, "day": 86400, "w": 604800, "week": 604800}[m.group(2)]
    return int((now or time.time()) - int(m.group(1)) * unit)


def _walk(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("videoRenderer", "shortsLockupViewModel"):
                out.append((k, v))
            else:
                _walk(v, out)
    elif isinstance(o, list):
        for x in o:
            _walk(x, out)


def _secs(t):
    if not t:
        return 0
    s = 0
    for p in t.split(":"):
        s = s * 60 + int(p)
    return s


def parse_results(data):
    """ytInitialData of a results page -> [{id, url, title, views, seconds, channel, ts?}]."""
    found, out = [], {}
    _walk(data, found)
    for kind, v in found:
        if kind == "videoRenderer":
            vid = v.get("videoId")
            if not vid or not v.get("viewCountText") or "watching" in json.dumps(v.get("viewCountText")):
                continue  # live streams: no view count yet
            vc = v["viewCountText"]
            rec = {"id": vid, "title": "".join(r.get("text", "") for r in v.get("title", {}).get("runs", [])),
                   "views": views_of(vc.get("simpleText") or "".join(r.get("text", "") for r in vc.get("runs", []))),
                   "seconds": _secs((v.get("lengthText") or {}).get("simpleText")),
                   "channel": "".join(r.get("text", "") for r in (v.get("ownerText") or {}).get("runs", [])),
                   "ts": age_of((v.get("publishedTimeText") or {}).get("simpleText"))}
        else:
            ep = (v.get("onTap") or {}).get("innertubeCommand", {}).get("reelWatchEndpoint", {})
            vid = ep.get("videoId")
            meta = v.get("overlayMetadata") or {}
            title = (meta.get("primaryText") or {}).get("content") or ""
            second = (meta.get("secondaryText") or {}).get("content") or ""
            acc = v.get("accessibilityText") or ""
            if not vid:
                continue
            m = re.search(r"([\d.,]+\s*(?:thousand|million|billion)?)\s+views", acc)
            rec = {"id": vid, "title": title, "views": views_of(second if "view" in second else (m and m.group(1))),
                   "seconds": 0, "channel": "", "ts": age_of(second) or age_of(acc)}
        rec["url"] = f"https://www.youtube.com/watch?v={vid}"
        if rec["views"] >= out.get(vid, {}).get("views", -1):
            out[vid] = {k: x for k, x in rec.items() if x is not None}
    return list(out.values())


def search(query, sp, n):
    try:
        r = requests.get("https://www.youtube.com/results", params={"search_query": query, "sp": sp}, headers=UA,
                         cookies={"SOCS": "CAI"}, timeout=30)  # SOCS: decline the EU consent page
        m = re.search(r"var ytInitialData = (\{.*?\});</script>", r.text)
        got = parse_results(json.loads(m.group(1))) if m else []
    except (requests.RequestException, ValueError):
        got = []
    if not got:  # the page changed shape: yt-dlp still lists ids and titles, views come from details()
        d, _ = core.ytdlp_json("--flat-playlist", "--playlist-end", str(n),
                               f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}&sp={requests.utils.quote(sp)}")
        got = [{"id": e["id"], "url": e["url"], "title": e.get("title") or "", "views": e.get("view_count") or 0,
                "seconds": e.get("duration") or 0, "channel": e.get("channel") or ""}
               for e in ((d or {}).get("entries") or []) if e.get("id")]
    return sorted(got, key=lambda v: -v["views"])[:n]


def details(url):
    d, _ = core.ytdlp_json("--skip-download", url)
    if not d:
        return {}
    desc = d.get("description") or ""
    tw = re.search(r"twitch\.tv/([A-Za-z0-9_]{3,25})", desc)
    return {"ts": d.get("timestamp"), "likes": d.get("like_count") or 0, "comments": d.get("comment_count") or 0,
            "subs": d.get("channel_follower_count") or 0, "channel": d.get("channel") or "",
            "seconds": d.get("duration") or 0, "views": d.get("view_count") or 0,
            "reusable": "creative commons" in (d.get("license") or "").lower(), "twitch": tw and tw.group(1).lower()}


def run(db, names, custom, log=print, top=8, finder=search, detailer=details):
    """One research pass over the chosen niches; updates db["trends"] in place."""
    tr = db.setdefault("trends", {"videos": {}, "niches": {}, "totals": {}})
    for k in ("videos", "niches", "totals"):
        tr.setdefault(k, {})
    niches = {n: NICHES[n] for n in names if n in NICHES} | {k: [k] for k in custom}
    now = time.time()
    found = {}
    for name, queries in niches.items():
        got = {}
        for q in queries:
            for v in (finder(q, TODAY_SHORTS, 20) or finder(q, WEEK_SHORTS, 20)) + finder(q, WEEK_SHORT_REUSE, 6):
                if v["views"] >= got.get(v["id"], {}).get("views", -1):
                    got[v["id"]] = v
        found[name] = sorted(got.values(), key=lambda v: -v["views"])[:top]
        log(f"{name}: {len(got)} videos")
    vids = {v["id"]: v for vs in found.values() for v in vs}
    need = [v for v in vids.values() if "likes" not in tr["videos"].get(v["id"], {})]
    with ThreadPoolExecutor(4) as ex:  # upload time, likes, licence: one page each, only for videos new to us
        for v, d in zip(need, ex.map(lambda v: detailer(v["url"]), need)):
            v.update({k: x for k, x in d.items() if x or k not in v})
    for vid, v in vids.items():
        old = tr["videos"].get(vid, {})
        rec = {**old, **{k: x for k, x in v.items() if x or k not in old}}
        rec["views"] = max(v.get("views") or 0, old.get("views") or 0)  # a search without a count never drops the line to 0
        rec["history"] = (old.get("history", []) + [[int(now), rec["views"]]])[-60:]
        rec["seen"] = int(now)
        age_h = max(0.5, (now - (rec.get("ts") or now - 86400)) / 3600)
        rec["vph"] = int(rec["views"] / age_h)
        tr["videos"][vid] = rec
    for name, vs in found.items():
        tr["niches"][name] = sorted((v["id"] for v in vs), key=lambda i: -tr["videos"][i]["vph"])
        tr["totals"].setdefault(name, []).append([int(now), sum(tr["videos"][i]["views"] for i in tr["niches"][name])])
        tr["totals"][name] = tr["totals"][name][-60:]
    week = now - 7 * 86400
    tr["videos"] = {k: v for k, v in tr["videos"].items() if v.get("seen", 0) > week}
    tr["niches"] = {k: [i for i in ids if i in tr["videos"]] for k, ids in tr["niches"].items() if k in niches}
    tr["last"] = int(now)
    return tr
