"""Posting: the full flows (post_reel, post_text), the attach tools for posting step by step, the post log (store
"posts") and auto posting of reels marked auto_post."""
import os, time
import hub
from . import browser, flows, guard, sessions
from .common import (SITE_NAMES, SITES, bump, ceilings, counts_today, find_account, gap_check, next_slot, now, phase,
                     settings, site_arg)

VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")


def reel_of(rid):
    r = next((x for x in hub.store().get("reels", []) if x.get("id") == rid), None)
    if not r:
        raise hub.HttpError(404, f"no reel {rid}: list_reels shows the ids")
    return r


def files_arg(a, want):
    """Files to upload from a reel (its video, square for X, slides) or from paths given."""
    files = a.get("files") or ([a["file"]] if a.get("file") else [])
    if isinstance(files, str):
        files = [files]
    reel = reel_of(a["reel"]) if a.get("reel") else None
    if not files and reel:
        if want == "video":
            v = reel.get("square") if a.get("site") == "x" and reel.get("square") else reel.get("video")
            files = [v] if v else []
            if not files:
                raise hub.HttpError(400, f"reel {reel['id']} is not rendered yet: render_reel first")
        elif want == "slides":
            files = reel.get("slides") or []
        elif want == "image":
            files = [reel.get("image") or reel.get("cover")] if reel.get("image") or reel.get("cover") else []
    for f in files:
        if not os.path.isfile(str(f)):
            raise hub.HttpError(400, f"file not found: {f}")
        ext = os.path.splitext(f)[1].lower()
        if want == "video" and ext not in VIDEO_EXT or want in ("image", "slides") and ext not in IMAGE_EXT:
            raise hub.HttpError(400, f"{os.path.basename(f)} is not a {want} file")
    if want != "text" and not files:
        raise hub.HttpError(400, f"give a reel or files for the {want}")
    return [os.path.abspath(f) for f in files], reel


def caption_of(a, reel):
    cap = a.get("caption")
    if cap is None and reel:
        tags = " ".join("#" + t.lstrip("#") for t in reel.get("hashtags") or [])
        cap = ((reel.get("caption") or reel.get("title") or "") + ("\n\n" + tags if tags else "")).strip()
        if reel.get("credit") and reel["credit"].lower() not in cap.lower():
            cap = f"{cap}\n\n{reel['credit']}".strip()
    return str(cap or "")


def record(acc, site, url, caption, kind, reel=None, trial=False, at=None, count=True):
    """Put a post in the log; the day's posts count follows the log (never counted twice)."""
    p = {"id": hub.new_id("post"), "reel": reel or "", "account": acc["id"], "site": site, "url": url or "",
         "at": int(at or now()), "caption": caption, "trial": bool(trial), "kind": kind}
    if url and any(x.get("url") == url for x in hub.store().get("posts", [])):
        raise hub.HttpError(409, f"{url} is already in the post log")
    hub.store().update("posts", lambda l: (l or []) + [p])
    if count and time.strftime("%Y-%m-%d", time.localtime(p["at"])) == hub.today():
        logged = sum(1 for x in hub.store().get("posts", []) if x["account"] == acc["id"] and x["site"] == site
                     and time.strftime("%Y-%m-%d", time.localtime(x["at"])) == hub.today())
        if logged > counts_today(acc["id"], site)["posts"]:
            bump(acc["id"], site, "posts", logged - counts_today(acc["id"], site)["posts"])
    if reel:
        def f(lst):
            for r in lst or []:
                if r.get("id") == reel:
                    r["status"] = "posted"
                    r.setdefault("posted", []).append({"site": site, "url": url or "", "at": p["at"], "post": p["id"]})
                    r["updated"] = now()
            return lst
        hub.store().update("reels", f)
    sessions.touch(acc, site, url or "", "posted", action="post")
    hub.emit(f"Posted on {SITE_NAMES[site]} for @{acc['handle']}" + (f": {url}" if url else ""), kind="post", source="Grow",
             post=p["id"])
    return p


def precheck(acc, site, kind):
    """Why a post can't go now, without refusing anything (dry runs, auto posting)."""
    p = (acc.get("platforms") or {}).get(site) or {}
    if not p.get("on"):
        return f"{SITE_NAMES[site]} is off for @{acc['handle']}"
    if kind not in flows.CAN[site]:
        return f"{SITE_NAMES[site]} takes {', '.join(sorted(flows.CAN[site]))} posts, not {kind}"
    used, lim = counts_today(acc["id"], site), ceilings(acc, site)["posts"]["limit"]
    if "posts" in used["refused"] or used["posts"] >= lim:
        return f"posts today {used['posts']:g}/{lim}" + (" (" + phase(acc)[1] + ")" if lim == 0 else "")
    t = next_slot(acc["id"], site)
    if t:
        return f"gap: next slot at {time.strftime('%H:%M', time.localtime(t))}"
    return ""


def publish(a, kind):
    site, acc = site_arg(a.get("site")), find_account(a.get("handle"))
    files, reel = files_arg({**a, "site": site}, kind)
    caption = caption_of(a, reel)
    if kind == "text" and not caption:
        raise hub.HttpError(400, "text posts need text")
    caption = guard.check_text(caption or ".", "caption", acc["id"], site, allow_links=bool(a.get("allow_links"))) if caption else ""
    plat = (acc.get("platforms") or {}).get(site) or {}
    job = {"kind": kind, "files": files, "caption": caption, "title": a.get("title") or (reel or {}).get("title", ""),
           "link": a.get("link", ""), "board": a.get("board") or plat.get("board", ""), "trial": bool(a.get("trial")),
           "cover": a.get("cover") or (reel or {}).get("cover"), "dry_run": bool(a.get("dry_run")),
           "me": plat.get("handle") or acc["handle"]}
    if job["link"]:
        guard.check_text(job["link"], "caption", acc["id"], site, allow_links=True)
    if job["dry_run"]:
        why = precheck(acc, site, kind)
        if kind not in flows.CAN[site]:
            raise hub.HttpError(400, why)
        notes = [f"Real post would be blocked now: {why}." if why else "Real post could go now (gap and day's number OK)."]
        if settings()["ask_before_posting"]:
            notes.append("Ask before posting is on: a real post waits for the user's approval first.")
    else:
        if not plat.get("on"):
            raise hub.HttpError(400, f"{SITE_NAMES[site]} is off for @{acc['handle']}: switch it on in the account first")
        if kind not in flows.CAN[site]:
            raise hub.HttpError(400, precheck(acc, site, kind))
        action = {"tool": "post_reel" if kind == "video" else "post_text",
                  "args": {k: v for k, v in a.items() if k not in ("approval", "dry_run")}}
        warn, _ = guard.gate("post", site, acc, caption[:300], "", a.get("approval"), action)
        notes = [warn] if warn else []

    def go(w):
        t = browser.tab(w, acc, site, open_=True)
        t.page.bring_to_front()
        t.prev = None
        try:
            url = flows.run(t.page, site, job)
        except flows.DryRun as e:
            d = os.path.join(hub.DATA, "browsers", "shots")
            os.makedirs(d, exist_ok=True)
            shot = os.path.join(d, f"dryrun-{site}-{time.strftime('%Y%m%d-%H%M%S')}.png")
            try:
                t.page.screenshot(path=shot)
            except Exception:
                shot = ""
            return {"dry_run": True, "stopped": str(e), "screenshot": shot}
        except flows.Step as e:
            raise hub.HttpError(502, f"Posting to {SITE_NAMES[site]} stopped: {e}")
        return {"url": url}
    out = browser.worker(acc).call(go, timeout=1800)
    if out.get("dry_run"):
        return {**out, "notes": notes}
    p = record(acc, site, out["url"], caption, kind, reel and reel["id"], job["trial"])
    msg = f"Posted on {SITE_NAMES[site]}: {out['url']}" if out["url"] else \
        f"Posted on {SITE_NAMES[site]}, but the new post's link was not found: open the profile and log it with mark_posted's url."
    return {"post": p["id"], "url": out["url"], "message": msg, "notes": notes}


POST_PARAMS = {"site": {"type": "string", "enum": SITES}, "handle": {"type": "string"}, "reel": {"type": "string"},
               "file": {"type": "string"}, "caption": {"type": "string"}, "title": {"type": "string"},
               "trial": {"type": "boolean", "description": "Instagram Trial Reel"}, "cover": {"type": "string"},
               "board": {"type": "string", "description": "Pinterest board"}, "link": {"type": "string"},
               "allow_links": {"type": "boolean"}, "dry_run": {"type": "boolean"}, "approval": {"type": "string"}}


@hub.tool("post_reel", "Post a rendered reel (or a video file) on a platform through its uploader, start to finish: "
          "Instagram Reels / Trial Reels with cover, YouTube Shorts in Studio (not made for kids, waits for checks), TikTok "
          "Studio, X, Facebook Page Reels (Business Suite), Threads, Pinterest (title, link, board). Keeps the gap between "
          "posts and the day's number, confirms the post and logs it. dry_run=true stops right before the final click.",
          POST_PARAMS, required=["site"], writes=True)
def post_reel(a):
    return publish(a, "video")


@hub.tool("post_text", "Post text, an image or slides (images) through the platform's composer: X, Threads, Instagram "
          "(image or carousel), TikTok photo mode (slides), Pinterest image Pin. dry_run=true stops before the final click.",
          {**POST_PARAMS, "files": {"type": "array", "items": {"type": "string"}}}, required=["site"], writes=True)
def post_text(a):
    files = a.get("files") or ([a["file"]] if a.get("file") else [])
    kind = "slides" if len(files) > 1 else "image" if files else "text"
    if a.get("reel") and not files:
        kind = "slides" if reel_of(a["reel"]).get("slides") else "image"
    return publish(a, kind)


def attach(a, kind):
    site, acc = site_arg(a.get("site")), find_account(a.get("handle"))
    files, _ = files_arg({**a, "site": site}, kind)
    if kind not in flows.CAN[site]:
        raise hub.HttpError(400, f"{SITE_NAMES[site]} takes {', '.join(sorted(flows.CAN[site]))} posts, not {kind}")
    why = precheck(acc, site, kind)

    def go(w):
        t = browser.tab(w, acc, site, open_=True)
        t.page.bring_to_front()
        try:
            flows.OPEN[site](t.page, files, kind)
        except flows.Step as e:
            raise hub.HttpError(502, str(e))
        browser.settle(t.page, 1500)
        t.prev = None
        return browser.snap(t, full=True)
    snap = browser.worker(acc).call(go, timeout=300)
    head = f"Attached {len(files)} file(s) in the {SITE_NAMES[site]} uploader. Remaining steps: {flows.REMAINING[site]}"
    if why:
        head += f"\nNote: the final click would be refused right now ({why})."
    return head + "\nAfter it is live: mark_posted with the post's url.\n" + snap


ATTACH = {"site": {"type": "string", "enum": SITES}, "handle": {"type": "string"}, "reel": {"type": "string"},
          "file": {"type": "string"}}


@hub.tool("browser_attach_reel", "Open the platform's uploader in the account's window and put a rendered reel (or video "
          "file) in it; says the remaining steps, which you do with browser_click/browser_type.", ATTACH, required=["site"])
def browser_attach_reel(a):
    return attach(a, "video")


@hub.tool("browser_attach_image", "Open the uploader or composer and put one image in it; says the remaining steps.",
          ATTACH, required=["site"])
def browser_attach_image(a):
    return attach(a, "image")


@hub.tool("browser_attach_slides", "Open the uploader and put several images (a carousel / photo post) in it, from files "
          "or a reel's rendered slides; says the remaining steps.",
          {**ATTACH, "files": {"type": "array", "items": {"type": "string"}}}, required=["site"])
def browser_attach_slides(a):
    return attach(a, "slides")


# ---------- the post log ----------

@hub.tool("mark_posted", "Log a hub reel you posted step by step (after it is live): reel, site, url of the post.",
          {"reel": {"type": "string"}, "site": {"type": "string"}, "handle": {"type": "string"}, "url": {"type": "string"},
           "caption": {"type": "string"}, "trial": {"type": "boolean"}, "kind": {"type": "string"}},
          required=["site", "url"], writes=True)
def mark_posted(a):
    site, acc = site_arg(a.get("site")), find_account(a.get("handle"))
    url = str(a.get("url") or "")
    if not browser.on_site(site, url):
        raise hub.HttpError(400, f"url must be the post's link on {SITE_NAMES[site]}")
    reel = reel_of(a["reel"]) if a.get("reel") else None
    p = record(acc, site, url, a.get("caption") if a.get("caption") is not None else caption_of({}, reel),
               a.get("kind") or "video", reel and reel["id"], a.get("trial"))
    return f"Logged {p['id']}: {url}"


@hub.tool("log_posts", "Log posts made outside Cliprione: [{site, handle, url, caption, at (unix or YYYY-MM-DD HH:MM), "
          "kind: video/slides/text/image}].", {"posts": {"type": "array", "items": {"type": "object"}}},
          required=["posts"], writes=True)
def log_posts(a):
    out = []
    for x in a.get("posts") or []:
        if not isinstance(x, dict):
            raise hub.HttpError(400, "each post is an object like {site, handle, url}")
        site, acc = site_arg(x.get("site")), find_account(x.get("handle"))
        at = x.get("at")
        if isinstance(at, str):
            try:
                at = time.mktime(time.strptime(at[:16], "%Y-%m-%d %H:%M" if len(at) > 10 else "%Y-%m-%d"))
            except ValueError:
                raise hub.HttpError(400, f"at '{at}' must be like 2026-12-01 14:30")
        if x.get("url") and not browser.on_site(site, x["url"]):
            raise hub.HttpError(400, f"{x['url']} is not on {SITE_NAMES[site]}")
        if x.get("kind", "video") not in ("video", "slides", "text", "image"):
            raise hub.HttpError(400, "kind is video, slides, text or image")
        out.append(record(acc, site, x.get("url", ""), str(x.get("caption", "")), x.get("kind", "video"),
                          x.get("reel") or None, x.get("trial"), at)["id"])
    return f"Logged {len(out)} posts."


@hub.tool("post_failed", "A post that was counted did not go out: gives the day's slot back (at most twice a day per site).",
          {"site": {"type": "string"}, "handle": {"type": "string"}, "reason": {"type": "string"}},
          required=["site", "reason"], writes=True)
def post_failed(a):
    site, acc = site_arg(a.get("site")), find_account(a.get("handle"))
    used = counts_today(acc["id"], site)
    if used["given_back"] >= 2:
        raise hub.HttpError(429, f"Two slots were already given back on {SITE_NAMES[site]} today; this one stays used. "
                                 "Tell the user what keeps failing.")
    if used["posts"] < 1:
        raise hub.HttpError(400, "no post is counted today on that site, so there is nothing to give back")
    bump(acc["id"], site, "posts", -1)
    bump(acc["id"], site, "given_back", 1)

    def unrefuse(c):
        s = c.get(hub.today(), {}).get(acc["id"], {}).get(site, {})
        s["refused"] = [k for k in s.get("refused", []) if k != "posts"]
        return c
    hub.store().update("counts", unrefuse)
    hub.emit(f"Post failed on {SITE_NAMES[site]} for @{acc['handle']}: {str(a.get('reason'))[:120]}", kind="error",
             source="Grow")
    return f"Slot given back ({used['given_back'] + 1} of 2 today on {SITE_NAMES[site]})."


def find_posts(a):
    q = str(a.get("query") or "").lower()
    lst = hub.store().get("posts", [])
    if a.get("handle"):
        acc = find_account(a["handle"])
        lst = [p for p in lst if p["account"] == acc["id"]]
    if a.get("site"):
        lst = [p for p in lst if p["site"] == site_arg(a["site"])]
    if a.get("reel"):
        lst = [p for p in lst if p.get("reel") == a["reel"]]
    if q:
        lst = [p for p in lst if q in f"{p.get('caption', '')} {p.get('url', '')} {p.get('reel', '')}".lower()]
    return sorted(lst, key=lambda p: -p["at"])[: int(a.get("limit") or 50)]


@hub.tool("list_posts", "The post log, newest first; query searches caption, url and reel.",
          {"query": {"type": "string"}, "site": {"type": "string"}, "handle": {"type": "string"}, "reel": {"type": "string"},
           "limit": {"type": "integer"}})
def list_posts(a):
    return find_posts(a)


@hub.tool("delete_post", "Remove a post from the log (and, with on_platform, open it so it can be deleted there). Always "
          "waits for the user's approval first.", {"post": {"type": "string"}, "on_platform": {"type": "boolean"},
                                                   "approval": {"type": "string"}}, required=["post"], writes=True)
def delete_post(a):
    p = next((x for x in hub.store().get("posts", []) if x["id"] == a.get("post")), None)
    if not p:
        raise hub.HttpError(404, f"no post {a.get('post')}: list_posts shows the ids")
    acc = find_account(p["account"])
    guard.gate("delete", p["site"], acc, p.get("url", ""), p.get("url", ""), a.get("approval"),
               {"tool": "delete_post", "args": {"post": p["id"], "on_platform": bool(a.get("on_platform"))}})
    hub.store().update("posts", lambda l: [x for x in l or [] if x["id"] != p["id"]])
    hub.store().update("metrics", lambda m: {k: v for k, v in (m or {}).items() if k != p["id"]})
    hub.emit(f"Post {p['id']} removed from the log", kind="grow", source="Grow")
    if a.get("on_platform") and p.get("url"):
        return browser.browser_open({"site": p["site"], "handle": acc["id"], "url": p["url"]}) + \
            "\nThe post is open. Deleting it on the platform is a delete click, which asks the user once more."
    return f"Removed {p['id']} from the post log."


# ---------- auto posting ----------

@hub.every(300, "auto post")
def auto_post():
    """Reels marked auto_post (by Research or the autopilot) go out through the same flows, one at a time."""
    if not settings().get("auto_post") or hub.JOBS.get("browser", {}).get("name"):
        return
    posts, waiting = hub.store().get("posts", []), hub.store().get("approvals", [])
    for r in hub.store().get("reels", []):
        if not r.get("auto_post") or r.get("status") not in ("rendered", "posted") or not r.get("video"):
            continue
        acc = find_account(r.get("account"), required=False) if r.get("account") else None
        if not acc:
            continue
        want = r["auto_post"] if isinstance(r["auto_post"], list) else \
            [s for s in SITES if ((acc.get("platforms") or {}).get(s) or {}).get("on") and "video" in flows.CAN[s]]
        for site in want:
            if site not in SITES or any(p.get("reel") == r["id"] and p["site"] == site for p in posts) or \
                    (r.get("auto_failed") or {}).get(site, 0) >= 2 or \
                    any(x["status"] == "waiting" and x["site"] == site and (x.get("action") or {}).get("args", {}).get("reel") == r["id"]
                        for x in waiting) or precheck(acc, site, "video"):
                continue
            args = {"site": site, "handle": acc["id"], "reel": r["id"]}

            def go(args=args, rid=r["id"], site=site):
                try:
                    hub.call_tool("post_reel", args, source="Auto post")
                except hub.HttpError as e:
                    if e.code not in (409, 429):  # waiting for approval or a limit is not a failure
                        hub.store().update("reels", lambda l: [x | {"auto_failed": {**(x.get("auto_failed") or {}),
                                                                                    site: (x.get("auto_failed") or {}).get(site, 0) + 1}}
                                                               if x.get("id") == rid else x for x in l or []])
            hub.start_job(f"Auto post {r['id']} to {SITE_NAMES[site]}", go, lane="browser")
            return
