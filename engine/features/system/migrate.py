"""Moves the old app's data/db.json (settings, queue, posts, trends, used) into workspace "main".
Order keeps it safe: back up first, write the workspace, check it, and only then remove the old file. Running twice merges
by id, so a crash halfway loses nothing. Every old record is also kept whole under "old"."""
import hashlib, json, os, re, shutil, time

import hub
from .common import SITES, ts

OLD = os.path.join(hub.DATA, "db.json")
STATUS = {"ready": "rendered", "needs_hook": "needs_hook", "posted": "posted", "skipped": "draft"}
KEEP_SETTINGS = ("streamers", "range", "per_day", "research_time", "daily_research", "tags", "platforms", "caps",
                 "niches", "custom_niches")


def reel_id(old_id):
    return "reel_" + re.sub(r"[^A-Za-z0-9_]", "", str(old_id))[:40]


def to_reel(it, posted_ids):
    oid = it.get("id") or hashlib.sha1(json.dumps(it, sort_keys=True).encode()).hexdigest()[:10]
    url = it.get("url") or ""
    kind = "twitch" if "twitch.tv" in url or str(oid).startswith("tw_") else "campaign" if it.get("campaign") else \
        "cc" if str(oid).startswith("yt_") else "youtube"
    segs = [[float(a), float(b)] for a, b in it.get("segments") or [] if b > a]
    status = "posted" if oid in posted_ids else STATUS.get(it.get("status"), "draft")
    if status == "rendered" and not it.get("video"):
        status = "draft"
    created = int(ts(it.get("created")) or time.time())
    return {
        "id": reel_id(oid), "account": None, "style": "clipping", "preset": "clip",
        "title": it.get("title") or it.get("hook") or "", "hook": it.get("hook") or "", "hook_style": None,
        "fields": {k: it[k] for k in ("src", "cut", "cam", "game", "face", "timing", "ref") if it.get(k) is not None},
        "beats": [], "caption": "", "hashtags": [], "cover_text": it.get("cover_text") or "",
        "status": status, "video": it.get("video"), "square": None, "cover": it.get("cover"),
        "duration": round(sum(b - a for a, b in segs), 2) if segs else it.get("seconds"),
        "created": created, "updated": created,
        "source": {"kind": kind, "url": url, "streamer": it.get("streamer") or "",
                   "channel": it.get("streamer") if kind != "twitch" else None, "views": it.get("views") or 0,
                   "clip_id": oid, "title": it.get("title") or ""},
        "segments": segs, "campaign": it.get("campaign"), "credit": it.get("credit"),
        "music": "none", "trial": False,
        "notes": "Moved from the old Cliprione" + (" (it was skipped there)" if it.get("status") == "skipped" else ""),
        "old": it,
    }


def to_post(p):
    at = int(ts(p.get("at")) or time.time())
    pid = "post_" + hashlib.sha1(f"{p.get('item')}|{p.get('site')}|{p.get('at')}|{p.get('url')}".encode()).hexdigest()[:10]
    return {"id": pid, "reel": reel_id(p["item"]) if p.get("item") else None, "account": None, "site": p.get("site"),
            "url": p.get("url"), "at": at, "caption": "", "trial": False, "kind": "video",
            "title": p.get("title"), "streamer": p.get("streamer"), "old": p}


def _merge(new, key="id"):
    def fn(cur):
        cur = list(cur or [])
        have = {x.get(key) for x in cur}
        return [x for x in new if x[key] not in have] + cur
    return fn


def migrate(path=OLD, wid="main"):
    """Returns what was moved, or None when there is no old file."""
    if not os.path.isfile(path):
        return None
    try:
        old = json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        hub.emit(f"The old data file {path} could not be read ({e}); it was left as it is", "error", "Cliprione")
        return {"error": str(e)}
    if not isinstance(old, dict) or not any(k in old for k in ("settings", "queue", "posts", "used", "trends")):
        return None  # not the old app's file
    backup = path + ".bak"
    if os.path.exists(backup):
        backup = f"{path}.{time.strftime('%Y%m%d-%H%M%S')}.bak"
    shutil.copy2(path, backup)

    queue, posts = old.get("queue") or [], old.get("posts") or []
    posted_ids = {p.get("item") for p in posts}
    reels = [to_reel(it, posted_ids) for it in queue if isinstance(it, dict)]
    new_posts = [to_post(p) for p in posts if isinstance(p, dict)]
    s = hub.store(wid)
    s.update("reels", _merge(reels), [])
    s.update("posts", _merge(new_posts), [])
    s.update("clips_used", lambda cur: list(dict.fromkeys((cur or []) + list(old.get("used") or []))), [])
    if old.get("trends"):
        s.update("trends", lambda cur: old["trends"] if not cur or (old["trends"].get("last", 0) > (cur or {}).get("last", 0)) else cur)

    st = old.get("settings") or {}

    def settings(cur):
        cur = dict(cur or {})
        if isinstance(st.get("auto_post"), bool):
            cur.setdefault("auto_post", st["auto_post"])
        if isinstance(st.get("gap_minutes"), (int, float)):
            gap = int(st["gap_minutes"])
            cur["gap_minutes"] = {**{site: gap for site in SITES if site in (st.get("platforms") or {"instagram": 1, "youtube": 1})},
                                  **(cur.get("gap_minutes") or {})}
        cur["old_app"] = {**{k: st[k] for k in KEEP_SETTINGS if k in st}, "last_research": old.get("last_research")}
        return cur
    s.update("settings", settings)

    def brand(cur):
        cur = dict(cur or {})
        if not cur.get("topics") and st.get("tags"):
            cur["topics"] = [t.lstrip("#") for t in st["tags"]]
        if not cur.get("about") and st.get("streamers"):
            cur["about"] = "Stream clips of " + ", ".join(st["streamers"]) + ". Every clip names its streamer."
        return cur
    s.update("brand", brand)

    have = {r["id"] for r in s.get("reels", [])}, {p["id"] for p in s.get("posts", [])}
    lost = [r["id"] for r in reels if r["id"] not in have[0]] + [p["id"] for p in new_posts if p["id"] not in have[1]]
    if lost:  # the workspace did not take everything: keep the old file where it is
        hub.emit(f"Moving the old data stopped: {len(lost)} records did not save. The old file is untouched.", "error", "Cliprione")
        return {"error": "not all records saved", "lost": lost}
    os.remove(path)
    rec = {"at": int(time.time()), "from": path, "backup": backup, "workspace": wid,
           "counts": {"reels": len(reels), "posts": len(new_posts), "clips_used": len(old.get("used") or []),
                      "trends": bool(old.get("trends")), "settings": bool(st)}}
    hub.GLOBAL.update("migrations", lambda m: (m or []) + [rec])
    hub.emit(f"Moved the old app's data into workspace {wid}: {len(reels)} reels, {len(new_posts)} posts. Backup: {backup}", "ok", "Cliprione")
    return rec


hub.route("GET", "/api/system/migration")(lambda req: hub.GLOBAL.get("migrations", []))
