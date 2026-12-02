"""Accounts (store "accounts"), their stats, the signed-in check, the approvals queue and the Accounts page data."""
import datetime, time
import hub
from . import browser
from .common import (KINDS, SETTINGS, SITE_NAMES, SITES, STATUSES, accounts, ceilings, counts_today, day_of, find_account,
                     now, phase, settings, site_arg)

SETUP = ["photo", "bio", "link", "first_post"]


def clean_platforms(p, old):
    out = {s: dict((old or {}).get(s) or {"on": False}) for s in SITES}
    for s, v in (p or {}).items():
        s = site_arg(s)
        if isinstance(v, bool):
            v = {"on": v}
        if not isinstance(v, dict):
            raise hub.HttpError(400, f"platforms.{s} must be like {{on: true, handle: 'name'}}")
        for k in ("on", "handle", "channel", "board", "page"):
            if k in v:
                out[s][k] = bool(v[k]) if k == "on" else str(v[k] or "").strip().lstrip("@" if k == "handle" else "")
        if isinstance(v.get("setup"), dict):
            out[s]["setup"] = {k: bool(v["setup"].get(k)) for k in SETUP if k in v["setup"]} | \
                {k: x for k, x in (out[s].get("setup") or {}).items() if k not in v["setup"]}
    return out


def clean_limits(lim, old):
    out = {s: dict(x) for s, x in (old or {}).items()}
    for s, row in (lim or {}).items():
        s = site_arg(s)
        if not isinstance(row, dict):
            raise hub.HttpError(400, f"limits.{s} must be like {{likes: 30, follows: 10}}")
        for k, v in row.items():
            if k not in KINDS:
                raise hub.HttpError(400, f"limits.{s}.{k}: the kinds are {', '.join(KINDS)}")
            if v in (None, ""):
                out.setdefault(s, {}).pop(k, None)
                continue
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise hub.HttpError(400, f"limits.{s}.{k} must be a whole number (or empty for the recommended one)")
            if v < 0 or v > 5000:
                raise hub.HttpError(400, f"limits.{s}.{k} must be between 0 and 5000")
            out.setdefault(s, {})[k] = v
    return out


def save(a):
    handle = str(a.get("handle") or "").strip().lstrip("@")
    cur = find_account(a.get("id") or handle, required=False) if (a.get("id") or handle) else None
    if a.get("id") and not cur:
        raise hub.HttpError(404, f"no account {a['id']}")
    if not cur and not handle:
        raise hub.HttpError(400, "handle is required for a new account")
    acc = dict(cur or {"id": hub.new_id("acc"), "status": "warming", "started": hub.today(), "styles": [], "streamers": [],
                       "clip_range": "day", "platforms": {}, "limits": {}, "niche": "", "browser_profile": "", "proxy": ""})
    if handle:
        acc["handle"] = handle
    if "status" in a:
        if a["status"] not in STATUSES:
            raise hub.HttpError(400, f"status must be one of {', '.join(STATUSES)}")
        acc["status"] = a["status"]
    if a.get("started"):
        try:
            datetime.date.fromisoformat(a["started"])
        except ValueError:
            raise hub.HttpError(400, "started must be a date like 2026-12-01")
        acc["started"] = a["started"]
    for k in ("niche", "browser_profile", "proxy"):
        if k in a:
            acc[k] = str(a[k] or "").strip()
    for k in ("styles", "streamers"):
        if k in a:
            v = a[k]
            v = [x.strip() for x in v.split(",")] if isinstance(v, str) else v
            if not isinstance(v, list):
                raise hub.HttpError(400, f"{k} must be a list")
            acc[k] = [str(x).strip().lower() if k == "streamers" else str(x).strip() for x in v if str(x).strip()]
    if "clip_range" in a:
        if a["clip_range"] not in ("day", "week"):
            raise hub.HttpError(400, "clip_range must be day or week")
        acc["clip_range"] = a["clip_range"]
    acc["platforms"] = clean_platforms(a.get("platforms"), acc.get("platforms"))
    acc["limits"] = clean_limits(a.get("limits"), acc.get("limits"))
    if not acc.get("browser_profile"):
        acc["browser_profile"] = hub.slug(acc["handle"])
    other = next((x for x in accounts() if x["id"] != acc["id"] and x["handle"].lower() == acc["handle"].lower()), None)
    if other:
        raise hub.HttpError(409, f"@{acc['handle']} already exists: edit that account instead")
    hub.store().update("accounts", lambda l: [acc if x["id"] == acc["id"] else x for x in l or []] +
                       ([] if any(x["id"] == acc["id"] for x in l or []) else [acc]))
    hub.emit(f"Account @{acc['handle']} {'saved' if cur else 'added'}", kind="grow", source="Grow")
    return acc


def latest_stats():
    out = {}
    for s in hub.store().get("account_stats", []):
        out[(s["account"], s["site"])] = s
    return out


def summary(acc, stats=None):
    stats = stats if stats is not None else latest_stats()
    posts = hub.store().get("posts", [])
    sess = [s for s in hub.store().get("sessions", []) if s["account"] == acc["id"] and s["started"] > time.time() - 7 * 86400]
    plats = []
    for site in SITES:
        p = (acc.get("platforms") or {}).get(site) or {}
        if not p.get("on"):
            continue
        c, lim = counts_today(acc["id"], site), ceilings(acc, site)
        setup = dict(p.get("setup") or {})
        setup["first_post"] = setup.get("first_post") or any(x["account"] == acc["id"] and x["site"] == site for x in posts)
        st = stats.get((acc["id"], site)) or {}
        plats.append({"site": site, "name": SITE_NAMES[site], "handle": p.get("handle") or acc["handle"],
                      "channel": p.get("channel", ""), "board": p.get("board", ""), "signed_in": p.get("signed_in"),
                      "checked": p.get("checked"), "posts_today": c["posts"], "posts_limit": lim["posts"]["limit"],
                      "followers": st.get("followers"), "setup": {k: bool(setup.get(k)) for k in SETUP}})
    pid, label = phase(acc)
    return {**acc, "day": day_of(acc), "phase": pid, "phase_label": label, "sites": plats, "sessions_week": len(sess)}


@hub.tool("list_accounts", "The accounts in this workspace: status, warm-up day and phase, platforms with sign-in state, "
          "posts today, followers, setup checks, sessions this week, and approvals waiting.")
def list_accounts(a):
    stats = latest_stats()
    waiting = [x for x in hub.store().get("approvals", []) if x["status"] == "waiting"]
    return {"accounts": [summary(x, stats) for x in accounts()], "approvals_waiting": len(waiting),
            "ask_before_posting": settings()["ask_before_posting"]}


@hub.tool("save_account", "Add or change an account: handle, status (warming/active/paused/watch), started (YYYY-MM-DD), niche, "
          "browser_profile, proxy, styles, streamers, clip_range (day/week), platforms {site: {on, handle, channel, board, "
          "setup: {photo, bio, link, first_post}}}, limits {site: {likes, saves, follows, comments, messages, posts, minutes, "
          "unfollows, reposts}} (empty = recommended). Pass id to edit.",
          {"id": {"type": "string"}, "handle": {"type": "string"}, "status": {"type": "string", "enum": STATUSES},
           "started": {"type": "string"}, "niche": {"type": "string"}, "browser_profile": {"type": "string"},
           "proxy": {"type": "string"}, "styles": {"type": "array", "items": {"type": "string"}},
           "streamers": {"type": "array", "items": {"type": "string"}}, "clip_range": {"type": "string"},
           "platforms": {"type": "object"}, "limits": {"type": "object"}}, writes=True)
def save_account(a):
    return summary(save(a))


@hub.tool("record_account_stats", "Record an account's numbers on a site as read from its profile: followers, following, posts.",
          {"handle": {"type": "string"}, "site": {"type": "string"}, "followers": {"type": "integer"},
           "following": {"type": "integer"}, "posts": {"type": "integer"}}, required=["site", "followers"], writes=True)
def record_account_stats(a):
    acc, site = find_account(a.get("handle")), site_arg(a.get("site"))
    rec = {"account": acc["id"], "site": site, "at": now()}
    for k in ("followers", "following", "posts"):
        if a.get(k) is not None:
            try:
                rec[k] = int(a[k])
            except (TypeError, ValueError):
                raise hub.HttpError(400, f"{k} must be a whole number")
    hub.store().update("account_stats", lambda l: ((l or []) + [rec])[-5000:])
    return f"Recorded @{acc['handle']} on {SITE_NAMES[site]}: {rec.get('followers')} followers."


@hub.tool("check_sign_in", "Open each platform of the account in its own Chrome window and read whether it is signed in "
          "(nothing is clicked). Signed-out platforms need the user to sign in there.",
          {"handle": {"type": "string"}, "site": {"type": "string"}})
def check_sign_in(a):
    acc = find_account(a.get("handle"))
    sites = [site_arg(a["site"])] if a.get("site") else [s for s in SITES if ((acc.get("platforms") or {}).get(s) or {}).get("on")]
    if not sites:
        raise hub.HttpError(400, f"@{acc['handle']} has no platforms switched on: edit the account first")
    res = browser.check_signed_in(acc, sites)

    def f(lst):
        for x in lst or []:
            if x["id"] == acc["id"]:
                for s, v in res.items():
                    x.setdefault("platforms", {}).setdefault(s, {"on": True}).update(signed_in=v, checked=now())
        return lst
    hub.store().update("accounts", f)
    out = {s: {True: "signed in", False: "signed out", None: "could not tell"}[v] for s, v in res.items()}
    lost = [SITE_NAMES[s] for s, v in res.items() if v is False]
    if lost:
        hub.emit(f"@{acc['handle']} is signed out of {', '.join(lost)}: sign in there in the Cliprione Chrome window",
                 kind="warn", source="Grow")
    return out


# ---------- approvals ----------

@hub.tool("list_approvals", "Actions waiting for the user's approval, and recent decisions (approved ones are done by "
          "repeating the action; posts and deletes run by themselves once approved).", {"status": {"type": "string"}})
def list_approvals(a):
    lst = hub.store().get("approvals", [])
    if a.get("status"):
        lst = [x for x in lst if x["status"] == a["status"]]
    return list(reversed(lst))[:50]


def decide(aid, yes):
    hit = {}

    def f(lst):
        for x in lst or []:
            if x["id"] == aid:
                if x["status"] != "waiting":
                    raise hub.HttpError(409, f"this was already {x['status']}")
                x["status"], x["decided"] = ("approved" if yes else "declined"), now()
                hit.update(x)
        return lst
    hub.store().update("approvals", f)
    if not hit:
        raise hub.HttpError(404, "no such approval: refresh the page")
    hub.emit(f"You {hit['status']} the {hit['kind']} on {SITE_NAMES.get(hit['site'], hit['site'])} for @{hit.get('handle', '')}",
             kind="approval", source="Grow")
    act = hit.get("action")
    if yes and act:
        args = {**act["args"], "approval": aid}
        if not hub.start_job(f"{act['tool']} after approval", lambda: hub.call_tool(act["tool"], args, source="Grow"),
                             lane="browser"):
            # another browser job is running: hand the ticket back so the AI or the next run can do it
            return {**hit, "note": "Approved. The browser is busy; it runs when the action is repeated."}
    return hit


@hub.route("POST", "/api/grow/approvals/{id}")
def approval_route(req):
    return decide(req.params["id"], bool(req.body.get("approve")))


# ---------- page data ----------

@hub.route("GET", "/api/grow/accounts")
def accounts_page(req):
    s = settings()
    proxies = hub.GLOBAL.get("proxies", [])
    return {"accounts": list_accounts({})["accounts"], "approvals": [x for x in reversed(hub.store().get("approvals", []))
                                                                   if x["status"] == "waiting"],
            "settings": {"ask_before_posting": s["ask_before_posting"], "per_thread": s["per_thread"]},
            "proxies": [{"id": p.get("id"), "name": p.get("name")} for p in proxies],
            "recommended": {site: {k: v for k, v in ceilings({"status": "active"}, site).items()} for site in SITES},
            "sites": [{"id": x, "name": SITE_NAMES[x]} for x in SITES]}


@hub.route("POST", "/api/grow/accounts")
def accounts_save(req):
    return summary(save(req.body))


@hub.route("POST", "/api/grow/accounts/{id}/delete")
def accounts_delete(req):
    acc = find_account(req.params["id"])
    hub.store().update("accounts", lambda l: [x for x in l or [] if x["id"] != acc["id"]])
    hub.emit(f"Account @{acc['handle']} removed (its posts and numbers stay in the log)", kind="grow", source="Grow")
    return {"ok": True}


@hub.route("POST", "/api/grow/accounts/{id}/check")
def accounts_check(req):
    return check_sign_in({"handle": req.params["id"], "site": req.body.get("site")})


@hub.route("POST", "/api/grow/accounts/{id}/forget-channel")
def forget_channel(req):
    acc = find_account(req.params["id"])
    save({"id": acc["id"], "platforms": {"youtube": {"channel": ""}}})
    return {"ok": True}


@hub.route("POST", "/api/grow/settings")
def grow_settings(req):
    """The two posting rules the Accounts page shows; the rest of settings belongs to Settings."""
    patch = {}
    if "ask_before_posting" in req.body:
        patch["ask_before_posting"] = bool(req.body["ask_before_posting"])
    if "per_thread" in req.body:
        try:
            n = int(req.body["per_thread"])
        except (TypeError, ValueError):
            raise hub.HttpError(400, "replies per thread must be a whole number")
        if not 1 <= n <= 20:
            raise hub.HttpError(400, "replies per thread must be between 1 and 20")
        patch["per_thread"] = n
    hub.store().update("settings", lambda s: {**SETTINGS, **(s or {}), **patch})
    hub.emit("Posting rules changed: " + ", ".join(f"{k} {v}" for k, v in patch.items()), kind="grow", source="Grow")
    return settings()
