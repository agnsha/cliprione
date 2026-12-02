"""Warm-up plans: phase and day, today's ceilings against what is used, phase tasks, profile setup checks."""
import datetime
import hub
from .accounts import SETUP, summary
from .common import KINDS, SITE_NAMES, SITES, accounts, ceilings, counts_today, day_of, find_account, phase, site_arg

TASKS = {
    "settle": ["Finish the profile first: photo, name, bio. No link yet.",
               "Search 3 terms from the niche and watch videos to the end; skip what is off-niche.",
               "Like only what you watched through. No follows, comments or posts yet."],
    "light": ["Watch the niche for most of the time budget, liking what you finished.",
              "Follow a few creators in the niche (ones you would clip).",
              "Leave 1-3 real comments that are about the video you watched.",
              "First post on day 5-7, once the profile is complete."],
    "ramp": ["One post a day, inside the gap between posts.", "Reply to comments on your own posts first.",
             "Engage 10-15 minutes before and after posting."],
    "ramp2": ["Up to two posts a day, inside the gap.", "Reply to every comment on your posts.",
              "Keep following and commenting in the niche at the ceilings shown."],
    "full": ["Warm-up is done: switch the account to Active on the Accounts page."],
    "active": ["Post on schedule within the gap.", "Engage before and after each post.", "Answer comments and DMs."],
    "watch": ["Only watch: no likes, follows, comments or posts. Minutes still count."],
    "paused": ["Paused: nothing today. Switch the status on the Accounts page to resume."],
}
SITE_TASKS = {
    "youtube": "On YouTube, Follow means Subscribe; Shorts feed watching counts most.",
    "pinterest": "On Pinterest, make 3 boards in the niche and save Pins into them before posting.",
    "x": "On X, reply to bigger accounts in the niche instead of posting cold.",
    "tiktok": "On TikTok, the For You feed learns from what you watch to the end: finish niche videos.",
    "instagram": "On Instagram, watch Reels in the niche; Trial Reels are for testing once posting starts.",
    "facebook": "On Facebook, post Reels from the Page in Business Suite, not the personal profile.",
    "threads": "On Threads, reply in conversations of the niche before posting your own.",
}
SETUP_NAMES = {"photo": "Profile photo", "bio": "Bio says what you post", "link": "Link in profile", "first_post": "First post"}


def heat(acc_id, site, days=28):
    c = hub.store().get("counts") or {}
    today = datetime.date.today()
    raw = []
    for i in range(days - 1, -1, -1):
        d = (today - datetime.timedelta(days=i)).isoformat()
        s = c.get(d, {}).get(acc_id, {}).get(site, {})
        score = sum(s.get(k, 0) for k in ("likes", "saves", "follows", "comments", "messages", "unfollows", "reposts")) + \
            5 * s.get("posts", 0) + s.get("minutes", 0) / 2
        raw.append((d, score, s))
    top = max([r[1] for r in raw] + [1])
    return [{"date": d, "v": round(min(1, sc / top), 3), "today": i == days - 1,
             "title": f"{d}: " + (", ".join(f"{s[k]:g} {k}" for k in KINDS if s.get(k)) or "nothing")}
            for i, (d, sc, s) in enumerate(raw)]


def plan(acc, site):
    pid, label = phase(acc)
    lim, used = ceilings(acc, site), counts_today(acc["id"], site)
    rows = [{"kind": k, "used": used[k], "limit": lim[k]["limit"], "soft": lim[k]["soft"], "user": lim[k]["user"],
             "over_soft": lim[k]["user"] and lim[k]["limit"] > lim[k]["soft"], "refused": k in used["refused"]} for k in KINDS]
    s = next((x for x in summary(acc)["sites"] if x["site"] == site), None) or {"setup": {}, "signed_in": None}
    tasks = TASKS[pid] + ([SITE_TASKS[site]] if pid not in ("paused", "watch") else [])
    setup = [{"id": k, "name": SETUP_NAMES[k], "done": bool(s["setup"].get(k))} for k in SETUP]
    budget = lim["minutes"]["limit"]
    left = {r["kind"]: max(0, r["limit"] - r["used"]) for r in rows}
    prompt = (f"Warm up @{acc['handle']} on {SITE_NAMES[site]} today: {label}, day {day_of(acc)}. "
              f"Time budget {budget} minutes ({used['minutes']:.0f} used). Left today: "
              + ", ".join(f"{left[k]:g} {k}" for k in KINDS if k != "minutes" and lim[k]["limit"]) +
              ". Use only the browser_* tools with site=\"" + site + f"\" and handle=\"{acc['handle']}\": browser_open, "
              "browser_snapshot, browser_wait to watch (3 s or more is logged), browser_click and browser_type. "
              "A refusal is final for the day. Tasks: " + " ".join(tasks) +
              (" Profile still needs: " + ", ".join(x["name"].lower() for x in setup if not x["done"]) + "." if any(not x["done"] for x in setup) else "") +
              " At the end call log_session with what you watched and did.")
    return {"handle": acc["handle"], "account": acc["id"], "site": site, "name": SITE_NAMES[site], "status": acc.get("status"),
            "phase": pid, "phase_label": label, "day": day_of(acc), "minutes": {"used": round(used["minutes"], 1), "budget": budget},
            "ceilings": rows, "tasks": tasks, "setup": setup, "signed_in": s.get("signed_in"), "prompt": prompt}


@hub.tool("get_warmup_plan", "Today's warm-up plan for an account on a site: phase and day, time budget, today's ceilings "
          "against what is used, phase tasks, profile setup checks, and a ready prompt.",
          {"handle": {"type": "string"}, "site": {"type": "string"}}, required=["site"])
def get_warmup_plan(a):
    return plan(find_account(a.get("handle")), site_arg(a.get("site")))


@hub.route("GET", "/api/grow/warmup")
def warmup_page(req):
    out = []
    for acc in accounts():
        for site in SITES:
            if ((acc.get("platforms") or {}).get(site) or {}).get("on"):
                out.append({**plan(acc, site), "heat": heat(acc["id"], site)})
    return {"plans": out}


@hub.route("POST", "/api/grow/setup")
def setup_toggle(req):
    """Tick a profile setup check: {account, site, check, done}."""
    from .accounts import save
    if req.body.get("check") not in SETUP:
        raise hub.HttpError(400, f"check is one of {', '.join(SETUP)}")
    acc, site = find_account(req.body.get("account")), site_arg(req.body.get("site"))
    save({"id": acc["id"], "platforms": {site: {"setup": {req.body["check"]: bool(req.body.get("done"))}}}})
    return {"ok": True}
