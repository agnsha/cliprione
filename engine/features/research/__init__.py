"""Research: stream clips (top Twitch/Kick clips, a YouTube video's most replayed parts), clip reels rendered with the
reel kit on a viral edit's timing, auto clips (no AI), viral Shorts research per niche, reposts (Creative Commons or
campaign videos only), the next autopilot run's note and queue, reference videos measured on this PC."""
import os, re, shutil, time
import hub, core, trends
from . import refs

RESEARCH = {"niches": trends.DEFAULT_NICHES, "custom_niches": [], "auto_clips": False, "auto_shorts": False,
            "clips_per_day": 3}
NEXT = {"note": "", "clips": [], "ideas": [], "used": []}
URL_SITES = [("twitch", r"^https://(www\.|clips\.|m\.)?twitch\.tv/"), ("kick", r"^https://(www\.)?kick\.com/"),
             ("youtube", r"^https://(www\.|m\.)?(youtube\.com|youtu\.be)/")]
_tried = {}  # (workspace, what) -> last try: auto clips and research retry at most every so often, not every tick


# ---------- small helpers ----------

def _workspaces():
    return [w["id"] for w in hub.GLOBAL.get("workspaces", [{"id": "main"}]) if w.get("id")] or ["main"]


def settings(wid=None):
    return {**RESEARCH, **((hub.store(wid).get("settings") or {}).get("research") or {})}


def save_settings(patch, wid=None):
    def fn(s):
        s = dict(s or {})
        s["research"] = {**RESEARCH, **(s.get("research") or {}), **patch}
        return s
    return hub.store(wid).update("settings", fn)["research"]


def next_run(wid=None):
    return {**NEXT, **(hub.store(wid).get("next_run") or {})}


def accounts(wid=None):
    return hub.store(wid).get("accounts") or []


def account(ref, wid=None):
    """An account by id or handle; None when there is no such account."""
    r = str(ref or "").lstrip("@").lower()
    return next((a for a in accounts(wid) if r and r in (str(a.get("id", "")).lower(), str(a.get("handle", "")).lstrip("@").lower())), None)


def site_of(url):
    return next((s for s, rx in URL_SITES if re.match(rx, url or "")), None)


def num(v, name, lo, hi, default=None):
    if v in (None, ""):
        if default is None:
            raise hub.HttpError(400, f"{name} is missing")
        return default
    if isinstance(v, str) and ":" in v:  # "1:23" or "1:02:03"
        try:
            parts = [float(p) for p in v.split(":")]
        except ValueError:
            raise hub.HttpError(400, f"{name} should be seconds or m:ss, not {v!r}")
        v = sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise hub.HttpError(400, f"{name} should be a number, not {v!r}")
    if not lo <= v <= hi:
        raise hub.HttpError(400, f"{name} should be between {lo:g} and {hi:g}")
    return v


def disk_ok():
    free = shutil.disk_usage(hub.DATA).free / 1e9
    if free < 3:  # a reel needs ~0.5 GB while it renders; a full drive fails with confusing errors
        raise hub.HttpError(507, f"only {free:.1f} GB free on the data drive; free up 3 GB and try again")


def reels(wid=None):
    return hub.store(wid).get("reels") or []


def add_reel(reel, wid=None):
    hub.store(wid).update("reels", lambda rs: (rs or []) + [reel])


def update_reel(rid, wid=None, **kw):
    kw["updated"] = int(time.time())
    hub.store(wid).update("reels", lambda rs: [{**r, **kw} if r.get("id") == rid else r for r in (rs or [])])


def used_sources(wid=None):
    return [r["source"] for r in reels(wid) if (r.get("source") or {}).get("created")]


def mark_used(clip_id, wid=None):
    if clip_id:
        hub.store(wid).update("clips_used", lambda u: (u or []) + ([clip_id] if clip_id not in (u or []) else []))


# ---------- stream clips ----------

def list_clips(streamers, rng, site, wid=None, n=10):
    found, errors = [], []
    for s in streamers:
        st, login = core.streamer_site(s, site)
        if not re.fullmatch(r"[a-z0-9_-]{2,30}", login):
            errors.append(f"{s!r} is not a Twitch or Kick login")
            continue
        got, err = core.top_clips(login, rng, st, n)
        if err:
            errors.append(err)
        found += got
    return core.mark_clips(found, set(hub.store(wid).get("clips_used") or []), used_sources(wid)), errors


def save_clip(args, wid=None, words=True, log=None):
    """Download a clip (or part of a video), caption its speech, take 4 frames, guess the webcam box. Stored in "clips"."""
    url = str(args.get("url") or "").strip()
    site = site_of(url)
    if not site:
        raise hub.HttpError(400, "url should be an https link to a Twitch clip, a Kick clip or a YouTube video")
    start = num(args.get("start"), "start", 0, 86400, 0.0)
    seconds = args.get("seconds")
    seconds = num(seconds, "seconds", 3, 180) if seconds not in (None, "") else (30.0 if site == "youtube" else None)
    info, err = core.ytdlp_json("--skip-download", url)
    if not info:
        raise hub.HttpError(502, f"could not read that link: {err}")
    total = float(info.get("duration") or 0)
    if total and start >= total:
        raise hub.HttpError(400, f"start is past the end of the video ({total:.0f} s)")
    m = re.search(r"(?:twitch\.tv|kick\.com)/([A-Za-z0-9_]+)/clips?/", url)
    streamer = (args.get("streamer") or (m and m.group(1)) or info.get("uploader_id") or info.get("channel")
                or info.get("uploader") or "").strip().lower() if site != "youtube" else (args.get("streamer") or info.get("channel") or info.get("uploader") or "")
    cid = hub.new_id("clip")
    work = core.media_dir("clips", cid, wid=wid)
    raw = os.path.join(work, "download.mp4")
    end = min(total or 1e9, start + seconds) if seconds else (total or None)
    (log or (lambda m: None))(f"downloading {url}")
    try:
        if site == "youtube" or (total and total > 180):  # long videos: fetch only the part
            core.download(url, raw, section=(start, end or start + 30))
            start_in, end_in = 0.0, None
        else:
            core.download(url, raw)
            start_in, end_in = start, end
        src = os.path.join(work, "clip.mp4")
        have = core.duration(raw)
        if start_in > 0.05 or (end_in and end_in < have - 0.05):
            core.cut(raw, [(start_in, min(have, end_in or have))], src)
            os.remove(raw)
        else:
            os.replace(raw, src)
    except RuntimeError as e:
        shutil.rmtree(work, ignore_errors=True)
        raise hub.HttpError(502, str(e))
    rec = {"id": cid, "src_id": args.get("id"), "site": site, "url": url, "streamer": streamer,
           "title": info.get("title") or "", "views": info.get("view_count") or args.get("views") or 0,
           "created": info.get("timestamp") or args.get("created") or 0, "start": start, "seconds": round(core.duration(src), 2),
           "src": src, "saved": int(time.time())}
    if words:
        (log or (lambda m: None))("captioning the speech")
        rec["words"], rec["language"] = core.transcribe(src)
        rec["text"] = " ".join(w["w"] for w in rec["words"])
    rec["frames"] = core.frames(src, work)
    rec["cam"], rec["game"], rec["face"] = core.facecam(src)
    hub.store(wid).update("clips", lambda cs: ((cs or []) + [rec])[-200:])
    return rec


def new_clip_reel(clip, wid, acc=None, hook=None, cover_text="", auto=False):
    site = clip["site"]
    who = clip["streamer"] or "the streamer"
    cred = core.credit(site, who, clip["url"])
    hook = (hook or core.draft_hook(clip) or "").strip().upper()
    if acc is None:
        acc = next((a for a in accounts(wid) if who.lower() in [core.streamer_site(s)[1] for s in a.get("streamers") or []]),
                   (accounts(wid) or [None])[0])
    now = int(time.time())
    reel = {"id": hub.new_id("reel"), "account": acc and acc.get("id"), "style": "clipping", "preset": "clip",
            "title": clip["title"] or f"{who} clip", "hook": hook, "hook_style": None, "fields": {}, "beats": [],
            "caption": core.caption(hook, cred), "hashtags": [re.sub(r"\W", "", who.lower()), f"{site}clips" if site != "youtube" else "clips"],
            "cover_text": cover_text or "", "status": "rendering", "video": None, "square": None, "cover": None,
            "duration": None, "created": now, "updated": now,
            "source": {"kind": site, "url": clip["url"], "streamer": who, "channel": who if site == "youtube" else None,
                       "views": clip.get("views") or 0, "clip": clip.get("src_id") or clip["id"],
                       "created": clip.get("created") or 0, "seconds": clip.get("seconds"), "start": clip.get("start", 0)},
            "segments": [], "campaign": None, "credit": cred, "music": "none", "clip": clip["id"], "notes": ""}
    if auto:
        reel["auto"] = True
        if settings(wid)["auto_shorts"]:
            reel["auto_post"] = ["youtube"]  # GROW posts these as Shorts
    return reel


def build_clip_reel(wid, reel, clip, opts, log):
    """The saved clip -> cut on the viral edit's timing (when one is found) -> kit render -> cover."""
    rid = reel["id"]
    try:
        work = core.media_dir("clips", clip["id"], wid=wid)
        src = clip["src"]
        segs, how, ref = None, "timing not looked up", None
        if opts.get("timing", True):
            log(f"looking for a viral edit of {clip['streamer']}: {clip['title'][:50]}")
            segs, how, ref = core.viral_timing(clip, src, work, log)
        if not segs:
            cap = 45.0 if clip["site"] != "youtube" else 90.0
            segs = [[0.0, round(min(core.duration(src), cap), 2)]]
            how += ", so the clip as it is"
        cutf = core.cut(src, segs, os.path.join(work, rid + "_cut.mp4"))
        cam, game, face = opts.get("cam") or clip.get("cam"), opts.get("game") or clip.get("game"), clip.get("face")
        if not opts.get("cam") and "cam" not in clip:
            cam, game, face = core.facecam(cutf)
        if cam and not game:
            game = core.game_box(cutf)
        item = {"id": rid, "cut": cutf, "hook": reel["hook"], "cam": cam, "game": game, "face": face,
                "cover_text": reel.get("cover_text"), "out_dir": core.media_dir("reels", wid=wid)}
        fields = {"layout": "facecam" if cam else "full", "cam": cam, "game": game, "face": face, "cut": cutf}
        src_info = {**reel["source"], "ref": ref}
        if reel["hook"]:
            log(f"rendering {rid} with the kit")
            core.render(item)
            status = "rendered"
        else:
            item["cover"] = core.cover({**item, "hook": ""})
            status = "needs_hook"  # the clip's title says nothing: the user writes the hook, then it renders
        update_reel(rid, wid, status=status, video=item.get("video"), cover=item["cover"], fields=fields,
                    segments=segs, duration=round(sum(b - a for a, b in segs), 2), timing=how, source=src_info)
        hub.emit(f"Clip reel {'ready' if status == 'rendered' else 'needs a hook'}: {clip['streamer']} ({how})",
                 kind="reel", source="Research", reel=rid)
    except Exception as e:
        update_reel(rid, wid, status="draft", error=str(e)[:300])
        raise


def rerender(wid, rid, hook, cover_text, log):
    r = next((x for x in reels(wid) if x["id"] == rid), None)
    f = r["fields"]
    item = {"id": rid, "cut": f["cut"], "hook": hook, "cam": f.get("cam"), "game": f.get("game"), "face": f.get("face"),
            "cover_text": cover_text, "out_dir": core.media_dir("reels", wid=wid)}
    try:
        log(f"rendering {rid} with the new hook")
        core.render(item)
        update_reel(rid, wid, status="rendered", hook=hook, cover_text=cover_text, video=item["video"], cover=item["cover"],
                    caption=core.caption(hook, r.get("credit") or "", bool(r.get("campaign"))))
        hub.emit(f"Clip reel ready: {hook}", kind="reel", source="Research", reel=rid)
    except Exception as e:
        update_reel(rid, wid, status="needs_hook", error=str(e)[:300])
        raise


# ---------- auto clips (no AI) ----------

def _made_today(wid, acc_id):
    day = hub.today()
    return sum(1 for r in reels(wid) if r.get("auto") and r.get("account") == acc_id
               and time.strftime("%Y-%m-%d", time.localtime(r.get("created") or 0)) == day)


def auto_due(wid):
    st = settings(wid)
    if not st["auto_clips"]:
        return []
    return [a for a in accounts(wid) if a.get("streamers") and a.get("status") != "paused"
            and _made_today(wid, a.get("id")) < int(st["clips_per_day"])
            and time.time() - _tried.get((wid, "auto", a.get("id")), 0) > 2 * 3600]


def auto_clips(wid):
    lane = "research"
    log = lambda m: hub.job_log(m, lane)
    for acc in auto_due(wid):
        _tried[(wid, "auto", acc.get("id"))] = time.time()
        need = int(settings(wid)["clips_per_day"]) - _made_today(wid, acc.get("id"))
        clips, errors = list_clips(acc["streamers"], acc.get("clip_range") or "day", "twitch", wid)
        for e in errors:
            log(e)
        picks = [c for c in clips if not c["used"] and not c["same_moment"] and c["seconds"] >= 6][:need]
        log(f"auto clips for {acc.get('handle') or acc.get('id')}: {len(picks)} new of {need} wanted")
        for c in picks:
            try:
                disk_ok()
                mark_used(c["id"], wid)  # also when it fails: a broken clip is not retried every run
                clip = save_clip({**c, "start": 0, "seconds": None}, wid, words=False, log=log)
                reel = new_clip_reel(clip, wid, acc, auto=True)
                add_reel(reel, wid)
                build_clip_reel(wid, reel, clip, {}, log)
            except Exception as e:  # one bad clip never ends the run
                log(f"skipped {c['id']}: {e}")


# ---------- viral research ----------

def research(wid):
    st = settings(wid)
    log = lambda m: hub.job_log(m, "research")
    log("researching today's viral Shorts")
    snap = {"trends": hub.store(wid).get("trends") or {}}
    trends.run(snap, st["niches"], st["custom_niches"], log)  # slow: outside any lock
    hub.store(wid).set("trends", snap["trends"])  # only this job writes "trends"
    hub.emit(f"Viral research done: {sum(len(v) for v in snap['trends']['niches'].values())} Shorts in "
             f"{len(snap['trends']['niches'])} niches", kind="research", source="Research")


@hub.every(300, "research")
def tick():
    """Viral research when the app opens and every 3 h; auto clips when a workspace has them on."""
    if hub.JOBS.get("research", {}).get("name"):
        return
    now = time.time()
    for wid in _workspaces():
        last = (hub.store(wid).get("trends") or {}).get("last", 0)
        if now - last > 3 * 3600 and now - _tried.get((wid, "trends"), 0) > 1800:
            _tried[(wid, "trends")] = now
            hub.start_job("Viral research", research, wid, lane="research")
            return
    for wid in _workspaces():
        if auto_due(wid):
            hub.start_job("Auto clips", auto_clips, wid, lane="research")
            return


# ---------- reposts ----------

def campaign_of(ref, wid=None):
    r = str(ref or "").strip().lower()
    return next((c for c in hub.store(wid).get("campaigns") or [] if r and r in
                 (str(c.get("id", "")).lower(), str(c.get("name", "")).lower(), str(c.get("url", "")).lower())), None)


def start_repost(wid, url, hook=None, campaign=None, acc=None):
    """A Creative Commons video, or a campaign video you are paid to post, as a reel with its maker credited.
    campaign: a saved campaign {id, name, tags} or one the user typed on the page {name, tags}."""
    disk_ok()
    info, err = core.ytdlp_json("--skip-download", url)
    if not info:
        raise hub.HttpError(502, f"could not read that link: {err}")
    cc = "creative commons" in (info.get("license") or "").lower()
    if not (cc or campaign):
        raise hub.HttpError(403, "its maker has not allowed reuse: only Creative Commons videos and campaign videos "
                                 "you are paid to post are reposted")
    who = info.get("channel") or info.get("uploader") or "its maker"
    site = site_of(url) or "web"
    cred = (f"Video: {who} on YouTube ({url}), Creative Commons, reuse allowed" if cc and not campaign
            else f"Video: {who}" + (" on YouTube" if site == "youtube" else ""))
    hook = (hook or core.draft_hook({"title": info.get("title") or ""}) or "").strip().upper()
    acc = acc or (accounts(wid) or [None])[0]
    now = int(time.time())
    reel = {"id": hub.new_id("reel"), "account": acc and acc.get("id"), "style": "clipping", "preset": "clip",
            "title": info.get("title") or "", "hook": hook, "hook_style": None, "fields": {}, "beats": [],
            "caption": core.caption(hook, cred, bool(campaign)), "hashtags": list((campaign or {}).get("tags") or []),
            "cover_text": "", "status": "rendering", "video": None, "square": None, "cover": None, "duration": None,
            "created": now, "updated": now,
            "source": {"kind": "campaign" if campaign else "cc", "url": url, "streamer": None, "channel": who,
                       "views": info.get("view_count") or 0},
            "segments": [], "campaign": campaign and (campaign.get("id") or campaign.get("name")), "credit": cred,
            "music": "none", "notes": ""}

    def go():
        log = lambda m: hub.job_log(m, "render")
        try:
            work = core.media_dir("reposts", reel["id"], wid=wid)
            log(f"downloading {who}: {reel['title'][:50]}")
            total = float(info.get("duration") or 0)
            src = core.download(url, os.path.join(work, "source.mp4"), section=(0, 59) if total > 70 else None)
            segs = [[0.0, round(min(core.duration(src), 59.0), 2)]]
            clip = {"id": reel["id"], "site": "repost", "src": src, "streamer": who, "title": reel["title"]}
            build_clip_reel(wid, reel, clip, {"timing": False}, log)
        except Exception as e:
            update_reel(reel["id"], wid, status="draft", error=str(e)[:300])
            raise
    add_reel(reel, wid)
    if not hub.start_job("Repost reel", go, lane="render"):
        hub.store(wid).update("reels", lambda rs: [r for r in rs or [] if r["id"] != reel["id"]])
        raise hub.HttpError(409, "another render is running; try again when it is done")
    return reel


# ---------- tools ----------

@hub.tool("find_clips", "Top Twitch or Kick clips of an account's streamers (or one streamer) for the day or week, most "
          "viewed first, each marked used (a reel was made from it) and same_moment (another clip, or a used one, shows "
          "the same moment). With video = a YouTube link: that video's most replayed parts from its heatmap, with chapters.",
          {"handle": {"type": "string", "description": "account id or handle whose streamers to search"},
           "streamer": {"type": "string", "description": "one login, kick:login or a channel link"},
           "range": {"type": "string", "enum": ["day", "week"]}, "site": {"type": "string", "enum": ["twitch", "kick"]},
           "video": {"type": "string", "description": "a YouTube link: returns its most replayed parts instead"},
           "seconds": {"type": "number", "description": "length of each most replayed part, default 30"}})
def t_find_clips(a):
    if a.get("video"):
        url = str(a["video"]).strip()
        if site_of(url) != "youtube":
            raise hub.HttpError(400, "video should be a YouTube link")
        info, err = core.ytdlp_json("--skip-download", url)
        if not info:
            raise hub.HttpError(502, f"could not read that video: {err}")
        length = num(a.get("seconds"), "seconds", 5, 180, 30.0)
        parts = core.heat_parts(info.get("heatmap"), info.get("duration"), info.get("chapters"), length)
        return {"video": {"url": url, "title": info.get("title"), "channel": info.get("channel"),
                          "seconds": info.get("duration"), "views": info.get("view_count")},
                "parts": parts, "chapters": [{"start": c["start_time"], "end": c.get("end_time"), "title": c.get("title")}
                                             for c in info.get("chapters") or []],
                "note": "Save one with save_clip(url, start, seconds)." if parts else
                        "YouTube has no most-replayed data for this video (it shows it only once enough people watched); "
                        "pick a time and use save_clip(url, start, seconds)."}
    rng = a.get("range") or "day"
    site = a.get("site") or "twitch"
    if rng not in ("day", "week") or site not in ("twitch", "kick"):
        raise hub.HttpError(400, "range is day or week; site is twitch or kick")
    if a.get("streamer"):
        streamers = [str(a["streamer"])]
    else:
        acc = account(a.get("handle")) if a.get("handle") else (accounts()[0] if len(accounts()) == 1 else None)
        if not acc:
            handles = ", ".join(x.get("handle") or x.get("id") for x in accounts()) or "none yet"
            raise hub.HttpError(400, f"say which account (handle) or streamer; accounts: {handles}")
        streamers = acc.get("streamers") or []
        if not a.get("range"):
            rng = acc.get("clip_range") or "day"
        if not streamers:
            raise hub.HttpError(400, f"{acc.get('handle')} has no streamers yet; add them on the Accounts page")
    clips, errors = list_clips(streamers, rng, site)
    for c in clips:
        c["created"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(c["created"])) if c["created"] else None
        c.pop("thumb", None)
    return {"range": rng, "clips": clips, "errors": errors,
            "note": "save_clip(url) downloads one; make_clip_reel(clip) renders it. Skip used and same_moment clips."}


@hub.tool("save_clip", "Download a Twitch/Kick clip or part of a YouTube video, caption its speech (faster_whisper), "
          "and return 4 frames plus a suggested webcam box (cam) and gameplay box (game) as w:h:x:y. Look at the frames "
          "and pass corrected boxes to make_clip_reel if the guess is wrong.",
          {"url": {"type": "string"}, "start": {"type": "number", "description": "seconds into the video, default 0"},
           "seconds": {"type": "number", "description": "how long, 3-180; default the whole clip (30 for YouTube)"},
           "streamer": {"type": "string"}}, required=("url",), writes=True)
def t_save_clip(a):
    disk_ok()
    r = save_clip(a)
    return {"clip": r["id"], "streamer": r["streamer"], "title": r["title"], "seconds": r["seconds"],
            "language": r.get("language"), "text": r.get("text", "")[:1500], "words": len(r.get("words") or []),
            "frames": r["frames"], "cam": r["cam"], "game": r["game"], "face": r["face"],
            "note": "No webcam found: it renders full frame unless you pass cam and game." if not r["cam"] else
                    "Check the cam box on the frames, then make_clip_reel(clip)."}


@hub.tool("make_clip_reel", "Render a saved clip as a 9:16 clip reel with the reel kit (webcam on top, gameplay below, "
          "word captions, hook box) on the timing of a viral edit of the same moment when one is found. The streamer is "
          "credited in the caption. Without a hook and a title that says nothing, the reel waits as needs_hook. With "
          "reel (an existing clip reel id) and hook: render that reel again with the new hook. Runs in the background.",
          {"clip": {"type": "string", "description": "clip id from save_clip"}, "reel": {"type": "string"},
           "hook": {"type": "string", "description": "the on-screen opening line, 2-7 words"},
           "cover_text": {"type": "string"}, "cam": {"type": "string"}, "game": {"type": "string"},
           "account": {"type": "string"}, "timing": {"type": "boolean", "description": "look for a viral edit, default true"}},
          writes=True)
def t_make_clip_reel(a):
    wid = hub.workspace_id()
    disk_ok()
    for k in ("cam", "game"):
        if a.get(k) and not core.box_ok(a[k]):
            raise hub.HttpError(400, f"{k} should be width:height:x:y in source pixels, like 640:416:1280:0")
    hook = str(a.get("hook") or "").strip().upper()[:120]
    if a.get("reel"):
        r = next((x for x in reels(wid) if x["id"] == a["reel"]), None)
        if not r or r.get("preset") != "clip" or not os.path.exists((r.get("fields") or {}).get("cut") or ""):
            raise hub.HttpError(404, "no clip reel with that id and a cut file; make it from its clip instead")
        if not hook:
            raise hub.HttpError(400, "give the hook to render it with")
        cover_text = str(a.get("cover_text") or r.get("cover_text") or "")[:60]
        update_reel(r["id"], wid, status="rendering")
        if not hub.start_job("Render clip reel", rerender, wid, r["id"], hook, cover_text,
                             lambda m: hub.job_log(m, "render"), lane="render"):
            update_reel(r["id"], wid, status=r["status"])
            raise hub.HttpError(409, "another render is running; try again when it is done")
        return {"reel": r["id"], "started": True, "note": "get_reel shows it rendered in a minute or two"}
    clip = next((c for c in hub.store(wid).get("clips") or [] if c["id"] == a.get("clip")), None)
    if not clip or not os.path.exists(clip.get("src") or ""):
        raise hub.HttpError(404, "no saved clip with that id; run save_clip first")
    acc = account(a["account"]) if a.get("account") else None
    if a.get("account") and not acc:
        raise hub.HttpError(404, f"no account {a['account']}")
    reel = new_clip_reel(clip, wid, acc, hook or None, str(a.get("cover_text") or "")[:60])
    add_reel(reel, wid)
    mark_used(clip.get("src_id"), wid)
    opts = {k: a.get(k) for k in ("cam", "game")} | {"timing": a.get("timing", True) is not False}
    if not hub.start_job("Make clip reel", build_clip_reel, wid, reel, clip, opts,
                         lambda m: hub.job_log(m, "render"), lane="render"):
        hub.store(wid).update("reels", lambda rs: [r for r in rs or [] if r["id"] != reel["id"]])
        raise hub.HttpError(409, "another render is running; try again when it is done")
    return {"reel": reel["id"], "started": True, "hook": reel["hook"] or None,
            "note": "Rendering in the background; get_reel shows it. " +
                    ("" if reel["hook"] else "No hook: it will wait as needs_hook until you give one.")}


def _video_out(v):
    return {"id": v.get("id"), "title": v.get("title"), "channel": v.get("channel"), "url": v.get("url"),
            "views": v.get("views"), "per_hour": v.get("vph"), "seconds": v.get("seconds"), "likes": v.get("likes"),
            "uploaded": v.get("ts") and time.strftime("%Y-%m-%d %H:%M", time.localtime(v["ts"])),
            "reuse_allowed": bool(v.get("reusable")), "twitch": v.get("twitch")}


@hub.tool("get_trends", "Today's viral YouTube Shorts per niche from the last research run: views, views per hour, "
          "reuse allowed (Creative Commons), the streamer's Twitch when the description names one.",
          {"niche": {"type": "string"}, "limit": {"type": "integer", "description": "videos per niche, default 8"}})
def t_get_trends(a):
    tr = hub.store().get("trends") or {}
    lim = int(num(a.get("limit"), "limit", 1, 50, 8))
    names = [n for n in tr.get("niches", {}) if not a.get("niche") or n.lower() == str(a["niche"]).lower()]
    if a.get("niche") and not names:
        raise hub.HttpError(404, f"no niche {a['niche']}; niches: {', '.join(tr.get('niches', {})) or 'none yet'}")
    return {"last": tr.get("last") and time.strftime("%Y-%m-%d %H:%M", time.localtime(tr["last"])),
            "niches": {n: [_video_out({"id": i, **tr["videos"][i]}) for i in tr["niches"][n][:lim] if i in tr["videos"]]
                       for n in names},
            "note": "" if tr.get("last") else "No research yet: refresh_trends starts it."}


@hub.tool("refresh_trends", "Run the viral Shorts research now (it also runs when the app opens and every 3 hours).",
          writes=True)
def t_refresh_trends(a):
    if not hub.start_job("Viral research", research, hub.workspace_id(), lane="research"):
        return {"started": False, "note": f"research is busy with {hub.JOBS['research']['name']}; try again later"}
    return {"started": True, "note": "takes a minute or two; get_trends then has the results"}


@hub.tool("repost_video", "Make a reel from a video only when reuse is allowed: a Creative Commons YouTube video (by trends "
          "id or url), or a campaign video you are paid to post (campaign = a campaign saved on the Campaigns page). "
          "Anything else is refused. Its maker is credited in the caption.",
          {"id": {"type": "string", "description": "a video id from get_trends"}, "url": {"type": "string"},
           "campaign": {"type": "string", "description": "saved campaign id or name"}, "hook": {"type": "string"},
           "account": {"type": "string"}}, writes=True)
def t_repost_video(a):
    wid = hub.workspace_id()
    url = str(a.get("url") or "").strip()
    if a.get("id"):
        v = (hub.store(wid).get("trends") or {}).get("videos", {}).get(a["id"])
        if not v:
            raise hub.HttpError(404, "no trends video with that id; pass its url instead")
        url = v["url"]
    if not re.match(r"^https://", url):
        raise hub.HttpError(400, "give id (from get_trends) or an https url")
    camp = None
    if a.get("campaign"):
        camp = campaign_of(a["campaign"], wid)
        if not camp:
            raise hub.HttpError(404, f"no saved campaign {a['campaign']}; save it on the Campaigns page first")
    acc = account(a["account"]) if a.get("account") else None
    reel = start_repost(wid, url, a.get("hook"), camp, acc)
    return {"reel": reel["id"], "started": True, "credit": reel["credit"]}


def _clean_queue_clip(c):
    if not isinstance(c, dict):
        raise hub.HttpError(400, "each clip is {url, mode, start, seconds, note}")
    url = str(c.get("url") or "").strip()
    if site_of(url) != "youtube":
        raise hub.HttpError(400, "a next-run clip needs a YouTube link")
    mode = c.get("mode") or "replayed"
    if mode not in ("replayed", "time"):
        raise hub.HttpError(400, "mode is replayed (most replayed part) or time (a time you pick)")
    return {"url": url, "mode": mode, "start": num(c.get("start"), "start", 0, 86400, 0.0) if mode == "time" else None,
            "seconds": num(c.get("seconds"), "seconds", 5, 180, 30.0), "note": str(c.get("note") or "")[:500],
            "added": int(time.time())}


def _item(x):
    if isinstance(x, str):
        return {"text": x.strip()[:1000], "at": int(time.time())}
    if isinstance(x, dict):
        return {**{k: v for k, v in x.items() if isinstance(v, (str, int, float, bool, list, dict, type(None)))}, "at": x.get("at") or int(time.time())}
    raise hub.HttpError(400, "ideas and used items are text or objects")


@hub.tool("set_next_run", "Change the note and queue for the next autopilot run: note (replaces), clips / ideas / used "
          "(replace a list), add_clips (YouTube clips to make: {url, mode replayed|time, start, seconds, note}), "
          "add_ideas, add_used, remove {list, index}, use {list, index} (moves a clip or idea to used).",
          {"note": {"type": "string"}, "clips": {"type": "array"}, "ideas": {"type": "array"}, "used": {"type": "array"},
           "add_clips": {"type": "array"}, "add_ideas": {"type": "array"}, "add_used": {"type": "array"},
           "remove": {"type": "object"}, "use": {"type": "object"}}, writes=True)
def t_set_next_run(a):
    if not any(k in a for k in ("note", "clips", "ideas", "used", "add_clips", "add_ideas", "add_used", "remove", "use")):
        raise hub.HttpError(400, "nothing to change: give note, clips, ideas, used, add_*, remove or use")
    for k in ("clips", "ideas", "used", "add_clips", "add_ideas", "add_used"):
        if k in a and not isinstance(a[k], list):
            raise hub.HttpError(400, f"{k} should be a list")
    clips = [_clean_queue_clip(c) for c in a.get("clips", [])] if "clips" in a else None
    add = [_clean_queue_clip(c) for c in a.get("add_clips", [])]

    def pick(n, spec, name):
        spec = spec or {}
        lst, i = spec.get("list"), spec.get("index")
        if lst not in ("clips", "ideas", "used") or not isinstance(i, int) or not 0 <= i < len(n[lst]):
            raise hub.HttpError(400, f"{name} should be {{list: clips|ideas|used, index}} of an item that exists")
        return lst, i

    def fn(n):
        n = {**NEXT, **(n or {})}
        if "note" in a:
            n["note"] = str(a["note"] or "")[:4000]
        if clips is not None:
            n["clips"] = clips
        for k in ("ideas", "used"):
            if k in a:
                n[k] = [_item(x) for x in a[k]]
        n["clips"] = n["clips"] + add
        n["ideas"] = n["ideas"] + [_item(x) for x in a.get("add_ideas", [])]
        n["used"] = (n["used"] + [_item(x) for x in a.get("add_used", [])])[-200:]
        if "use" in a:
            lst, i = pick(n, a["use"], "use")
            n["used"] = (n["used"] + [{**_item(n[lst][i]), "kind": lst[:-1], "at": int(time.time())}])[-200:]
            n[lst] = n[lst][:i] + n[lst][i + 1:]
        if "remove" in a:
            lst, i = pick(n, a["remove"], "remove")
            n[lst] = n[lst][:i] + n[lst][i + 1:]
        return n
    out = hub.store().update("next_run", fn)
    return {"note": out["note"], "clips": len(out["clips"]), "ideas": len(out["ideas"]), "used": len(out["used"])}


@hub.tool("get_next_run", "The note and queue for the next autopilot run: note, clips to make, ideas, used.")
def t_get_next_run(a):
    return next_run()


def _ref_out(r, full=False):
    if full:
        return r
    return {k: r.get(k) for k in ("id", "title", "path", "url", "seconds", "cut_rate", "shot_avg", "notes", "added")} | {
        "cuts": len(r.get("cuts") or []), "tempo": (r.get("tempo") or {}).get("bpm"),
        "lufs": (r.get("loudness") or {}).get("lufs"), "brightness": (r.get("brightness") or {}).get("avg"),
        "text_share": r.get("text_share")}


@hub.tool("add_reference_video", "Add an \"edit like this\" reference video from a file path or a link and measure it on "
          "this PC (first 3 minutes): cuts and cut rate, shot lengths, brightness, dominant colours, loudness curve, "
          "tempo estimate, frames with text on screen.",
          {"path": {"type": "string"}, "url": {"type": "string"}, "title": {"type": "string"}}, writes=True)
def t_add_reference_video(a):
    wid = hub.workspace_id()
    path, url = str(a.get("path") or "").strip().strip('"'), str(a.get("url") or "").strip()
    if not path and not url:
        raise hub.HttpError(400, "give path (a video file on this PC) or url (a link to the video)")
    if path and not os.path.isfile(path):
        raise hub.HttpError(404, f"no file at {path}")
    if url and not re.match(r"^https://\S+$", url):
        raise hub.HttpError(400, "url should be an https link")
    rid = hub.new_id("ref")
    work = core.media_dir("refs", rid, wid=wid)
    title = str(a.get("title") or "")[:200]
    try:
        if url:
            disk_ok()
            info, err = core.ytdlp_json("--skip-download", url)
            if not info:
                raise hub.HttpError(502, f"could not read that link: {err}")
            title = title or info.get("title") or url
            total = float(info.get("duration") or 0)
            path = core.download(url, os.path.join(work, "video.mp4"), section=(0, 180) if total > 190 else None, height=720)
        m = refs.measure(path, work)
    except RuntimeError as e:
        shutil.rmtree(work, ignore_errors=True)
        raise hub.HttpError(422, f"could not measure it: {e}")
    rec = {"id": rid, "path": path, "url": url or None, "title": title or os.path.basename(path), **m, "notes": "",
           "added": int(time.time())}
    hub.store(wid).update("reference_videos", lambda rs: (rs or []) + [rec])
    return _ref_out(rec) | {"shots": m["shots"][:40], "colors": m["colors"], "text_frames": m["text_frames"]}


@hub.tool("import_reference_folder", "Add every video in a folder on this PC (mp4, mov, mkv, webm; up to 60) as reference "
          "videos and measure each one in the background. Files already added are skipped.",
          {"path": {"type": "string", "description": "a folder on this PC"}}, required=("path",), writes=True)
def t_import_reference_folder(a):
    folder = os.path.realpath(str(a.get("path") or "").strip().strip('"'))
    if not os.path.isdir(folder):
        raise hub.HttpError(404, f"no folder at {folder}")
    have = {os.path.realpath(r.get("path") or "") for r in hub.store().get("reference_videos") or []}
    files = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
    todo = [f for f in files if os.path.realpath(f) not in have][:60]
    if not todo:
        return {"added": 0, "note": "no new videos in that folder"}

    def work(log):
        for i, f in enumerate(todo, 1):
            log(f"measuring {i} of {len(todo)}: {os.path.basename(f)}")
            try:
                t_add_reference_video({"path": f})
            except Exception as e:  # one unreadable file never stops the rest
                log(f"skipped {os.path.basename(f)}: {e}")
        hub.emit(f"Measured {len(todo)} reference videos from {os.path.basename(folder)}", "ok", "Research")
    if not hub.start_job("Import reference videos", work, lambda m: hub.job_log(m, "research"), lane="research"):
        raise hub.HttpError(409, "research is busy; try again in a minute")
    return {"started": True, "videos": len(todo), "skipped": len(files) - len(todo)}


@hub.tool("list_reference_videos", "The reference videos with their main measures.")
def t_list_reference_videos(a):
    return [_ref_out(r) for r in hub.store().get("reference_videos") or []]


@hub.tool("get_reference_video", "Everything measured about one reference video.", {"id": {"type": "string"}}, required=("id",))
def t_get_reference_video(a):
    r = next((x for x in hub.store().get("reference_videos") or [] if x["id"] == a.get("id")), None)
    if not r:
        raise hub.HttpError(404, "no reference video with that id; list_reference_videos shows them")
    return r


@hub.tool("note_reference_video", "Add a note to a reference video (what to copy from it). replace=true replaces the notes.",
          {"id": {"type": "string"}, "note": {"type": "string"}, "replace": {"type": "boolean"}}, required=("id", "note"),
          writes=True)
def t_note_reference_video(a):
    note = str(a.get("note") or "").strip()[:2000]
    if not note and not a.get("replace"):
        raise hub.HttpError(400, "note is empty")
    hit = []

    def fn(rs):
        out = []
        for r in rs or []:
            if r["id"] == a.get("id"):
                r = {**r, "notes": note if a.get("replace") else "\n".join(x for x in (r.get("notes"), note) if x)}
                hit.append(r)
            out.append(r)
        return out
    hub.store().update("reference_videos", fn)
    if not hit:
        raise hub.HttpError(404, "no reference video with that id")
    return {"id": a["id"], "notes": hit[0]["notes"]}


# ---------- routes for the Trends and Next run pages ----------

@hub.route("GET", "/api/research/trends")
def r_trends(req):
    st = settings()
    tr = hub.store().get("trends") or {"videos": {}, "niches": {}, "totals": {}}
    job = hub.JOBS.get("research", {})
    return {"trends": tr, "builtin": list(trends.NICHES), "niches": st["niches"], "custom": st["custom_niches"],
            "busy": job.get("name"), "error": job.get("error"),
            "accounts": [{"id": x.get("id"), "handle": x.get("handle"), "streamers": x.get("streamers") or []} for x in accounts()],
            "campaigns": [{"id": c.get("id"), "name": c.get("name"), "tags": c.get("tags") or []}
                          for c in hub.store().get("campaigns") or []],
            "render_busy": hub.JOBS.get("render", {}).get("name")}


@hub.route("POST", "/api/research/niches")
def r_niches(req):
    names = req.body.get("niches")
    custom = req.body.get("custom")
    if not isinstance(names, list) or not isinstance(custom, list):
        raise hub.HttpError(400, "niches and custom should be lists")
    names = [n for n in names if n in trends.NICHES]
    custom = list(dict.fromkeys(str(c).strip().lower()[:40] for c in custom if str(c).strip()))[:12]
    if not names and not custom:
        raise hub.HttpError(400, "pick at least one niche")
    return save_settings({"niches": names, "custom_niches": custom})


@hub.route("POST", "/api/research/refresh")
def r_refresh(req):
    return hub.call_tool("refresh_trends", {}, "Cliprione")


@hub.route("POST", "/api/research/clip-streamer")
def r_clip_streamer(req):
    s = str(req.body.get("streamer") or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,25}", s):
        raise hub.HttpError(400, "that is not a Twitch login")
    acc = account(req.body.get("account")) if req.body.get("account") else (accounts()[0] if len(accounts()) == 1 else None)
    if not acc:
        raise hub.HttpError(400, "add an account on the Accounts page first" if not accounts() else "pick the account")
    hub.store().update("accounts", lambda xs: [{**x, "streamers": list(dict.fromkeys((x.get("streamers") or []) + [s]))}
                                               if x.get("id") == acc.get("id") else x for x in xs or []])
    hub.emit(f"{s} added to {acc.get('handle') or acc.get('id')}'s streamers", kind="research", source="Research")
    return {"ok": True, "account": acc.get("id")}


@hub.route("POST", "/api/research/campaign-video")
def r_campaign_video(req):
    """The page's campaign form: the user says they are paid to post this video."""
    url = str(req.body.get("url") or "").strip()
    if not re.match(r"^https://(www\.|m\.)?(youtube\.com|youtu\.be|tiktok\.com|instagram\.com)/", url):
        raise hub.HttpError(400, "paste a YouTube, TikTok or Instagram link")
    name = str(req.body.get("name") or "").strip()[:60]
    if not name:
        raise hub.HttpError(400, "name the campaign that pays for this video")
    camp = campaign_of(name) or {"name": name, "tags": [t.lstrip("#") for t in str(req.body.get("tags") or "").split()][:10]}
    reel = start_repost(hub.workspace_id(), url, req.body.get("hook"), camp)
    hub.emit(f"Making a campaign reel for {name}", kind="reel", source="Research", reel=reel["id"])
    return {"reel": reel["id"]}


@hub.route("GET", "/api/research/next-run")
def r_next_run(req):
    return {"next_run": next_run(), "settings": settings(), "autopilot": "run_autopilot_now" in hub.TOOLS,
            "accounts": [{"id": x.get("id"), "handle": x.get("handle"), "streamers": x.get("streamers") or [],
                          "made_today": _made_today(hub.workspace_id(), x.get("id"))} for x in accounts()]}


@hub.route("POST", "/api/research/settings")
def r_settings(req):
    b, patch = req.body, {}
    for k in ("auto_clips", "auto_shorts"):
        if k in b:
            patch[k] = bool(b[k])
    if "clips_per_day" in b:
        patch["clips_per_day"] = int(num(b["clips_per_day"], "clips_per_day", 1, 10))
    if not patch:
        raise hub.HttpError(400, "give auto_clips, auto_shorts or clips_per_day")
    out = save_settings(patch)
    hub.emit("Auto clips " + ("on" if out["auto_clips"] else "off") + (", posted as Shorts" if out["auto_shorts"] else ""),
             kind="settings", source="Research")
    return out
