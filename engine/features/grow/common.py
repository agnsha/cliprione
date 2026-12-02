"""Shared bits of Grow: the sites, accounts lookup, settings, day counts, ceilings by warm-up phase."""
import datetime, time
import hub

SITES = ["instagram", "youtube", "tiktok", "x", "facebook", "threads", "pinterest"]
SITE_NAMES = {"instagram": "Instagram", "youtube": "YouTube", "tiktok": "TikTok", "x": "X", "facebook": "Facebook",
              "threads": "Threads", "pinterest": "Pinterest"}
KINDS = ["likes", "saves", "follows", "comments", "messages", "posts", "minutes", "unfollows", "reposts"]
STATUSES = ["warming", "active", "paused", "watch"]
SETTINGS = {"ask_before_posting": False, "per_thread": 2, "auto_post": False,
            "gap_minutes": {"instagram": 120, "youtube": 120, "tiktok": 120, "x": 90, "facebook": 120, "threads": 120,
                            "pinterest": 60}}

# A full-strength day for an account past warm-up. Moderate on purpose: these platforms flag bursts, not totals.
BASE = {
    "instagram": dict(likes=60, saves=15, follows=20, comments=15, messages=10, posts=3, minutes=60, unfollows=20, reposts=3),
    "youtube": dict(likes=50, saves=10, follows=20, comments=15, messages=0, posts=3, minutes=60, unfollows=10, reposts=0),
    "tiktok": dict(likes=80, saves=20, follows=25, comments=15, messages=10, posts=3, minutes=60, unfollows=20, reposts=5),
    "x": dict(likes=80, saves=20, follows=25, comments=25, messages=10, posts=8, minutes=45, unfollows=25, reposts=10),
    "facebook": dict(likes=40, saves=10, follows=15, comments=10, messages=5, posts=2, minutes=30, unfollows=10, reposts=3),
    "threads": dict(likes=60, saves=10, follows=20, comments=20, messages=5, posts=5, minutes=30, unfollows=15, reposts=5),
    "pinterest": dict(likes=30, saves=30, follows=15, comments=5, messages=0, posts=10, minutes=30, unfollows=10, reposts=0),
}

# (first day, last day, phase id, label, share of BASE per kind; posts as a fixed number)
PHASES = [
    (1, 3, "settle", "Days 1-3: look around", dict(minutes=.5, likes=.2, saves=.2), 0),
    (4, 7, "light", "Days 4-7: light engagement", dict(minutes=.6, likes=.35, saves=.35, follows=.2, comments=.2), 1),
    (8, 14, "ramp", "Week 2: ramp up", dict(all=.5), 1),
    (15, 21, "ramp2", "Week 3: ramp up", dict(all=.75), 2),
]


def settings():
    s = {**SETTINGS, **(hub.store().get("settings") or {})}
    s["gap_minutes"] = {**SETTINGS["gap_minutes"], **(s.get("gap_minutes") or {})}
    return s


def accounts():
    return hub.store().get("accounts", [])


def find_account(handle=None, required=True):
    """By id or handle (with or without @). With one account, handle may be left out."""
    accs = accounts()
    if not handle:
        if len(accs) == 1:
            return accs[0]
        if required:
            raise hub.HttpError(400, "name the account: handle is required when there is more than one account"
                                if accs else "no accounts yet: add one on the Accounts page or with save_account")
        return None
    h = str(handle).lstrip("@").lower()
    for a in accs:
        names = {a["id"].lower(), a.get("handle", "").lstrip("@").lower()}
        names |= {str(p.get("handle") or "").lstrip("@").lower() for p in (a.get("platforms") or {}).values()} - {""}
        if h in names:
            return a
    if required:
        raise hub.HttpError(404, f"no account '{handle}': list_accounts shows the handles")
    return None


def site_arg(site):
    s = str(site or "").lower().strip()
    s = {"twitter": "x", "yt": "youtube", "ig": "instagram", "fb": "facebook", "youtube shorts": "youtube"}.get(s, s)
    if s not in SITES:
        raise hub.HttpError(400, f"name the site: one of {', '.join(SITES)}")
    return s


def day_of(acc, on=None):
    try:
        start = datetime.date.fromisoformat(acc.get("started") or "")
    except ValueError:
        return 1
    return max(1, ((on or datetime.date.today()) - start).days + 1)


def phase(acc):
    """(phase id, label) for today."""
    st = acc.get("status", "warming")
    if st == "paused":
        return "paused", "Paused: nothing today"
    if st == "watch":
        return "watch", "Watch only: no likes, follows, comments or posts"
    if st == "active":
        return "active", "Active"
    d = day_of(acc)
    for a, b, pid, label, _, _ in PHASES:
        if a <= d <= b:
            return pid, label
    return "full", "Warm-up done: full day (switch to Active)"


def soft_caps(acc, site):
    """Recommended ceilings for today by phase. Paused gets none; watch-only gets minutes only."""
    base, pid = BASE[site], phase(acc)[0]
    if pid == "paused":
        return {k: 0 for k in KINDS}
    if pid == "watch":
        return {k: (base["minutes"] if k == "minutes" else 0) for k in KINDS}
    row = next((p for p in PHASES if p[2] == pid), None)
    if not row:
        return dict(base)
    share, posts = row[4], row[5]
    out = {}
    for k in KINDS:
        f = share.get(k, share.get("all", 0))
        out[k] = 0 if not f or not base[k] else max(1, int(base[k] * f))
    out["posts"] = min(posts, base["posts"])
    return out


def ceilings(acc, site):
    """{kind: {limit, soft, user}}: the user's number wins; without one, the soft cap is the limit.
    Status is the user's choice too: paused and watch-only allow nothing that leaves a mark."""
    soft, user = soft_caps(acc, site), ((acc.get("limits") or {}).get(site) or {})
    pid = phase(acc)[0]
    out = {}
    for k in KINDS:
        u = user.get(k)
        lim = int(u) if isinstance(u, (int, float)) or (isinstance(u, str) and u.isdigit()) else soft[k]
        if pid == "paused" or (pid == "watch" and k != "minutes"):
            lim = 0
        out[k] = {"limit": lim, "soft": soft[k], "user": u not in (None, "")}
    return out


def counts_today(acc_id, site, day=None):
    c = (hub.store().get("counts") or {}).get(day or hub.today(), {}).get(acc_id, {}).get(site, {})
    return {k: c.get(k, 0) for k in KINDS} | {"refused": c.get("refused", []), "given_back": c.get("given_back", 0)}


def bump(acc_id, site, kind, n=1):
    def f(c):
        c = c or {}
        day = hub.today()
        for old in sorted(c)[:-60]:  # keep two months of history
            c.pop(old)
        s = c.setdefault(day, {}).setdefault(acc_id, {}).setdefault(site, {})
        s[kind] = round(max(0, s.get(kind, 0) + n), 2)
        return c
    hub.store().update("counts", f)


def mark_refused(acc_id, site, kind):
    def f(c):
        c = c or {}
        s = c.setdefault(hub.today(), {}).setdefault(acc_id, {}).setdefault(site, {})
        s["refused"] = sorted(set(s.get("refused", [])) | {kind})
        return c
    hub.store().update("counts", f)


def allow(acc, site, kind, n=1):
    """Check one more `kind` today. Returns a warning string ('' when fine); raises the final refusal."""
    name = f"@{acc['handle']} on {SITE_NAMES[site]}"
    used = counts_today(acc["id"], site)
    if kind in used["refused"]:
        raise hub.HttpError(429, f"Refused: {kind} for {name} were already refused today. That is final for today: "
                                 f"do not try again or work around it.")
    c = ceilings(acc, site)[kind]
    if used[kind] + n > c["limit"]:
        mark_refused(acc["id"], site, kind)
        why = {"paused": "the account is paused", "watch": "the account is watch-only"}.get(phase(acc)[0],
                                                                                           f"today's number is {c['limit']}")
        raise hub.HttpError(429, f"Refused: {kind} for {name}: {why} and {used[kind]:g} are used. This is final for "
                                 f"today: do not try again or work around it. Move on to other work.")
    if c["user"] and used[kind] + n > c["soft"]:
        return (f"Warning: this is above the recommended soft cap of {c['soft']} {kind} a day for this account's phase "
                f"({phase(acc)[1]}). The user's number is {c['limit']}, so it went ahead.")
    return ""


def now():
    return int(time.time())


def next_slot(acc_id, site):
    """Unix time the next post on this site may go out (settings.gap_minutes after the last one); 0 when free now."""
    last = max((p.get("at", 0) for p in hub.store().get("posts", []) if p.get("account") == acc_id and p.get("site") == site),
               default=0)
    t = last + int(settings()["gap_minutes"].get(site, 120)) * 60
    return t if t > now() else 0


def gap_check(acc, site):
    t = next_slot(acc["id"], site)
    if t:
        raise hub.HttpError(429, f"Not yet: posts on {SITE_NAMES[site]} for @{acc['handle']} keep a gap of "
                                 f"{settings()['gap_minutes'].get(site)} minutes; the next slot is at "
                                 f"{time.strftime('%H:%M', time.localtime(t))}. Do other work until then.")
