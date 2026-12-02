"""Learn's arithmetic, kept free of the hub so the self-check can run it on made-up data:
the 0-100 post score, the tests by style / format / length / hook style, the hook-style rotation,
ratings that disagree with the numbers, and the ordered plan for today."""
import math, time
from datetime import datetime

PLATFORMS = ["instagram", "youtube", "tiktok", "x", "facebook", "threads", "pinterest"]
SITE_NAMES = {"instagram": "Instagram", "youtube": "YouTube Shorts", "tiktok": "TikTok", "x": "X",
              "facebook": "Facebook", "threads": "Threads", "pinterest": "Pinterest"}

HOOK_STYLES = {
    "outcome": ("Outcome", "Open on the result, then show how it happened."),
    "pain": ("Pain", "Name a frustration the viewer already has."),
    "mistake": ("Mistake", "Point at something people get wrong."),
    "gap": ("Gap", "Open a question the viewer needs closed."),
    "callout": ("Callout", "Speak to one kind of viewer or situation by name."),
    "myth": ("Myth", "State what everyone believes, then break it."),
    "test": ("Test", "Try something on camera: can you do X?"),
    "number": ("Number", "Lead with one specific number or count."),
}
HOOK_ORDER = list(HOOK_STYLES)

# Each part of the score: weight, and the level that earns full marks. Rates are per person reached.
# hold and stayed are scored between a floor (0) and a good level (1); the stayed line comes from the
# user's own Shorts: ~70 % stayed broke out (9-28k views), ~55 % stopped at the ~1k test.
SCORE_PARTS = {
    "hold":     {"weight": 25, "floor": 0.30, "good": 0.90, "label": "hold (avg watch / length)"},
    "stayed":   {"weight": 20, "floor": 0.45, "good": 0.80, "label": "stayed (1 - skips)"},
    "shares":   {"weight": 15, "good": 0.010, "label": "shares per reach"},
    "follows":  {"weight": 15, "good": 0.004, "label": "follows per reach"},
    "saves":    {"weight": 10, "good": 0.010, "label": "saves per reach"},
    "comments": {"weight": 8,  "good": 0.005, "label": "comments per reach"},
    "likes":    {"weight": 7,  "good": 0.050, "label": "likes per reach"},
}
TEST_MIN = 3          # scored posts per hook style on a platform before the test can end
LENGTH_BANDS = [(0, 15, "under 15 s"), (15, 25, "15-25 s"), (25, 40, "25-40 s"), (40, 60, "40-60 s"), (60, 1e9, "60 s+")]

# usage tier -> runs a day, platforms per account per run, minutes per platform per run
TIERS = {"low": {"runs": 1, "platforms": 2, "minutes": 10}, "medium": {"runs": 2, "platforms": 3, "minutes": 15},
         "high": {"runs": 3, "platforms": 5, "minutes": 20}, "max": {"runs": 4, "platforms": 7, "minutes": 30}}
ENGAGE_KEYS = ["likes", "comments", "follows", "saves", "messages", "reposts", "unfollows"]


# ---------- small readers (other modules write these shapes; be forgiving) ----------

def ts(v):
    """unix seconds from an int/float or an ISO-ish string; 0 when unknown."""
    if isinstance(v, (int, float)):
        return float(v / 1000 if v > 1e12 else v)
    if isinstance(v, str) and v:
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0.0
    return 0.0


def frac(v):
    """0.79 or 79 or "79%" -> 0.79; None when missing."""
    if v in (None, ""):
        return None
    try:
        x = float(str(v).strip().rstrip("%"))
    except ValueError:
        return None
    return x / 100 if x > 1.0 else x


def seconds(v):
    """24, "24", "0:24" -> 24.0; None when missing."""
    if v in (None, ""):
        return None
    if isinstance(v, str) and ":" in v:
        try:
            m, s = v.rsplit(":", 1)
            return int(m or 0) * 60 + float(s)
        except ValueError:
            return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def reel_length(reel):
    d = seconds((reel or {}).get("duration"))
    if d:
        return d
    s = sum(num(b.get("seconds")) for b in (reel or {}).get("beats") or [])
    return s or None


def latest_read(reads):
    reads = [r for r in reads or [] if isinstance(r, dict)]
    return max(reads, key=lambda r: ts(r.get("at"))) if reads else None


def length_band(sec):
    if not sec:
        return None
    return next(lbl for a, b, lbl in LENGTH_BANDS if a <= sec < b)


# ---------- the score ----------

def score_read(read, length):
    """0-100 from one metrics read. Parts that were not measured are left out and the weights of the rest
    scale up, so an Instagram post (no skip rate) is not punished for it. None when nothing reached anyone."""
    if not read:
        return None, {}
    reach = num(read.get("reach")) or num(read.get("views"))
    parts = {}
    avg = seconds(read.get("avg_watch"))
    if avg is not None and length:
        parts["hold"] = min(avg / length, 1.2)
    stayed = frac(read.get("stayed"))
    if stayed is not None:
        parts["stayed"] = stayed
    if reach > 0:
        for k in ("shares", "follows", "saves", "comments", "likes"):
            if read.get(k) is not None:
                parts[k] = num(read.get(k)) / reach
    if not parts or (reach <= 0 and "stayed" not in parts and "hold" not in parts):
        return None, {}
    total = wsum = 0.0
    detail = {}
    for k, v in parts.items():
        p = SCORE_PARTS[k]
        if "floor" in p:
            s = (v - p["floor"]) / (p["good"] - p["floor"])
        else:
            s = v / p["good"]
        s = max(0.0, min(1.0, s))
        detail[k] = {"value": round(v, 4), "points": round(s * p["weight"], 1), "of": p["weight"]}
        total += s * p["weight"]
        wsum += p["weight"]
    return round(100 * total / wsum), detail


def scored_posts(posts, metrics, reels, now=None):
    """Every post joined with its reel and latest read, with a score. Newest first."""
    reels_by = {r.get("id"): r for r in reels or [] if isinstance(r, dict)}
    out = []
    for p in posts or []:
        if not isinstance(p, dict):
            continue
        reel = reels_by.get(p.get("reel")) or {}
        read = latest_read((metrics or {}).get(p.get("id")))
        length = reel_length(reel)
        score, detail = score_read(read, length)
        out.append({
            "post": p.get("id"), "reel": p.get("reel"), "site": p.get("site"), "account": p.get("account"),
            "at": ts(p.get("at")), "url": p.get("url"), "trial": bool(p.get("trial")), "kind": p.get("kind"),
            "title": reel.get("title") or (p.get("caption") or "")[:60], "hook": reel.get("hook"),
            "hook_style": reel.get("hook_style"), "style": reel.get("style"),
            "format": reel.get("preset") or p.get("kind"), "length": length, "length_band": length_band(length),
            "score": score, "parts": detail, "read_at": ts(read.get("at")) if read else None,
            "views": num(read.get("views")) if read else None, "stayed": frac(read.get("stayed")) if read else None,
        })
    out.sort(key=lambda x: -x["at"])
    return out


def group_by(rows, key):
    """Average score per value of key, scored rows only, best first."""
    g = {}
    for r in rows:
        v = r.get(key)
        if v and r["score"] is not None:
            g.setdefault(v, []).append(r["score"])
    res = [{"value": v, "posts": len(s), "avg": round(sum(s) / len(s)), "best": max(s)} for v, s in g.items()]
    return sorted(res, key=lambda x: (-x["avg"], -x["posts"]))


# ---------- hook-style test, one per platform ----------

def hook_test(rows_on_site):
    """The hook-style test on one platform. While any style has fewer than TEST_MIN scored posts the test runs:
    next = the least-tried style that is not the one used last (never twice in a row). After that, the best wins."""
    rows = sorted([r for r in rows_on_site if r.get("hook_style") in HOOK_STYLES], key=lambda r: r["at"])
    tried = {s: 0 for s in HOOK_ORDER}
    scored = {s: [] for s in HOOK_ORDER}
    for r in rows:
        tried[r["hook_style"]] += 1
        if r["score"] is not None:
            scored[r["hook_style"]].append(r["score"])
    last = rows[-1]["hook_style"] if rows else None
    ranking = sorted([{"style": s, "posts": tried[s], "scored": len(scored[s]),
                       "avg": round(sum(scored[s]) / len(scored[s])) if scored[s] else None} for s in HOOK_ORDER],
                     key=lambda x: (x["avg"] is None, -(x["avg"] or 0)))
    running = any(len(scored[s]) < TEST_MIN for s in HOOK_ORDER)
    if running:
        pool = [s for s in HOOK_ORDER if s != last]
        nxt = min(pool, key=lambda s: (tried[s], HOOK_ORDER.index(s)))
        why = (f"test running: {sum(1 for s in HOOK_ORDER if len(scored[s]) >= TEST_MIN)} of 8 styles have "
               f"{TEST_MIN}+ scored posts; {nxt} is the least tried" + (f" and is not {last}, used last" if last else ""))
    else:
        nxt = ranking[0]["style"]
        why = f"test done: {nxt} scores best ({ranking[0]['avg']}); runner-up {ranking[1]['style']} ({ranking[1]['avg']})"
    return {"running": running, "last": last, "next": nxt, "why": why, "ranking": ranking}


def disagreements(rows, ratings, openings):
    """Where the user's stars or thumbs say the opposite of what viewers did."""
    best = {}
    for r in rows:
        if r["reel"] and r["score"] is not None:
            best[r["reel"]] = max(best.get(r["reel"], -1), r["score"])
    stayed = {}
    for r in rows:
        if r["reel"] and r["stayed"] is not None:
            stayed[r["reel"]] = max(stayed.get(r["reel"], 0), r["stayed"])
    titles = {r["reel"]: r["title"] for r in rows if r["reel"]}
    out = []
    for reel, rt in (ratings or {}).items():
        stars, score = (rt or {}).get("stars"), best.get(reel)
        if not stars or score is None:
            continue
        if stars >= 4 and score < 40:
            out.append({"reel": reel, "title": titles.get(reel), "said": f"{stars} stars", "numbers": f"score {score}",
                        "text": f"You rated it {stars} stars but viewers did not hold it (score {score}). Trust the numbers for what to repeat."})
        elif stars <= 2 and score >= 60:
            out.append({"reel": reel, "title": titles.get(reel), "said": f"{stars} stars", "numbers": f"score {score}",
                        "text": f"You rated it {stars} stars but it scored {score}. Viewers liked something here: look before dropping the idea."})
    for reel, vote in (openings or {}).items():
        s = stayed.get(reel)
        if s is None:
            continue
        if vote == "up" and s < 0.6:
            out.append({"reel": reel, "title": titles.get(reel), "said": "opening liked", "numbers": f"{round(s * 100)}% stayed",
                        "text": f"You liked the opening but only {round(s * 100)}% stayed past it."})
        elif vote == "down" and s >= 0.7:
            out.append({"reel": reel, "title": titles.get(reel), "said": "opening disliked", "numbers": f"{round(s * 100)}% stayed",
                        "text": f"You disliked the opening yet {round(s * 100)}% stayed: it works on viewers."})
    return out


def signals(rows, site):
    """Plain findings for one platform from groups with at least two scored posts each."""
    out = []
    for key, name in (("hook_style", "hook style"), ("style", "style"), ("format", "format"), ("length_band", "length")):
        g = [x for x in group_by(rows, key) if x["posts"] >= 2]
        if len(g) >= 2 and g[0]["avg"] - g[-1]["avg"] >= 15:
            out.append(f"{SITE_NAMES.get(site, site)}: {name} '{g[0]['value']}' averages {g[0]['avg']} over "
                       f"{g[0]['posts']} posts; '{g[-1]['value']}' only {g[-1]['avg']} over {g[-1]['posts']}.")
    return out


# ---------- today ----------

def runs_left(tier, times, now):
    """This run plus the autopilot runs still to come today."""
    t = time.localtime(now)
    hm = t.tm_hour * 60 + t.tm_min
    later = 0
    for s in times or []:
        try:
            h, m = str(s).split(":")
            later += (int(h) * 60 + int(m)) > hm
        except ValueError:
            continue
    if times:
        return 1 + later
    return max(1, TIERS[tier]["runs"] - (t.tm_hour * TIERS[tier]["runs"]) // 24)


def plan_today(d, now=None):
    """d: {accounts, counts_today, posts, metrics, reels, sessions, approvals, settings, tier, times,
           warmup: {(account, site): {ceilings, left, phase, day}}, hook_next: {site: style}}
    Returns {tier, runs_left, steps, accounts}. Steps are in the order the AI should work them."""
    now = now or time.time()
    tier = d.get("tier") if d.get("tier") in TIERS else "medium"
    T = TIERS[tier]
    rl = runs_left(tier, d.get("times"), now)
    day0 = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    posts = [p for p in d.get("posts") or [] if isinstance(p, dict)]
    metrics, reels = d.get("metrics") or {}, [r for r in d.get("reels") or [] if isinstance(r, dict)]
    gaps = (d.get("settings") or {}).get("gap_minutes") or {}
    blockers, reads, inbox, posting, engage, make = [], [], [], [], [], []

    waiting = [a for a in d.get("approvals") or [] if isinstance(a, dict) and a.get("status") == "waiting"]
    if waiting:
        blockers.append({"do": f"{len(waiting)} post or reply waits for the user's approval: tell them, do not redo it.",
                         "tool": None, "kind": "needs_user"})

    accounts_out = []
    for acc in d.get("accounts") or []:
        aid, status = acc.get("id"), acc.get("status") or "active"
        handle = acc.get("handle") or aid
        a_out = {"id": aid, "handle": handle, "status": status, "platforms": []}
        accounts_out.append(a_out)
        if status == "paused":
            blockers.append({"do": f"@{handle} is paused: skip it.", "account": aid, "kind": "skip"})
            continue
        acc_posts = [p for p in posts if p.get("account") == aid]
        rows_for_need = []
        for site in PLATFORMS:
            pc = ((acc.get("platforms") or {}).get(site)) or {}
            if not pc.get("on"):
                continue
            used = ((d.get("counts_today") or {}).get(aid) or {}).get(site) or {}
            wp = (d.get("warmup") or {}).get((aid, site)) or {}
            limits = {**(((acc.get("limits") or {}).get(site)) or {}), **(wp.get("ceilings") or {})}
            site_posts = [p for p in acc_posts if p.get("site") == site]
            done_today = max(int(num(used.get("posts"))), sum(1 for p in site_posts if ts(p.get("at")) >= day0))
            target = int(num(limits.get("posts"))) if limits.get("posts") is not None else 1
            if status == "watch":
                target = 0
            left = {}
            for k in ENGAGE_KEYS + ["minutes"]:
                if k in (wp.get("left") or {}):
                    left[k] = max(0, int(num(wp["left"][k])))
                elif limits.get(k) is not None:
                    left[k] = max(0, int(num(limits[k])) - int(num(used.get(k))))
            if status == "watch":
                left = {"minutes": left.get("minutes", T["minutes"])}
            signed = pc.get("signed_in") is not False
            checked = any(s.get("account") == aid and s.get("site") == site and s.get("kind") == "inbox"
                          and ts(s.get("started")) >= day0 for s in d.get("sessions") or [] if isinstance(s, dict))
            posted_reels = {p.get("reel") for p in site_posts}
            ready = [r["id"] for r in sorted(reels, key=lambda r: ts(r.get("created")))
                     if r.get("account") in (aid, None, "") and r.get("status") in ("rendered", "posted")
                     and r.get("video") and r["id"] not in posted_reels]
            want = (d.get("hook_next") or {}).get(site)  # reels already in the platform's next hook style go first
            hs = {r["id"]: r.get("hook_style") for r in reels}
            ready.sort(key=lambda rid: hs.get(rid) != want)
            due = [p["id"] for p in site_posts if now - ts(p.get("at")) >= 86400 and now - ts(p.get("at")) <= 14 * 86400
                   and not any(ts(m.get("at")) - ts(p.get("at")) >= 22 * 3600 for m in metrics.get(p.get("id")) or [])]
            last_at = max([ts(p.get("at")) for p in site_posts] or [0])
            next_ok = last_at + 60 * num(gaps.get(site, 120))
            behind = max(0, target - done_today)
            share = lambda n: math.ceil(n / rl) if n else 0
            this_run = {k: share(v) for k, v in left.items() if k != "minutes"}
            this_run["minutes"] = min(T["minutes"], left.get("minutes", T["minutes"]))
            this_run["posts"] = min(behind, share(behind) or (1 if behind else 0), len(ready))
            p_out = {"site": site, "name": SITE_NAMES[site], "handle": pc.get("handle") or pc.get("channel") or handle,
                     "signed_in": signed, "posts": {"done": done_today, "target": target}, "left": left,
                     "inbox_checked": checked, "ready": ready, "metrics_due": due, "next_post_at": next_ok if next_ok > now else None,
                     "phase": wp.get("phase") or status, "day": wp.get("day"), "this_run": this_run, "in_this_run": False}
            a_out["platforms"].append(p_out)
            if not signed:
                blockers.append({"do": f"{SITE_NAMES[site]} for @{handle} is signed out: tell the user, skip it this run.",
                                 "account": aid, "site": site, "kind": "signed_out"})
                continue
            rows_for_need.append((behind * 10 + sum(this_run.values()) / 100 + (0 if checked else 1), p_out))
        # the platforms furthest behind get this run; the rest wait for the next one
        rows_for_need.sort(key=lambda x: -x[0])
        for _, p in rows_for_need[:T["platforms"]]:
            p["in_this_run"] = True
        chosen = [p for _, p in rows_for_need[:T["platforms"]]]
        for p in [p for _, p in rows_for_need]:
            if p["metrics_due"]:
                reads.append({"do": f"Read the numbers of {len(p['metrics_due'])} {p['name']} post(s) of @{handle} that are 24 h+ old "
                                    "(views, reach, likes, comments, shares, saves, follows, avg watch, stayed).",
                              "account": aid, "site": p["site"], "posts": p["metrics_due"], "tool": "record_reel_metrics"})
        for p in chosen:
            if not p["inbox_checked"] and status != "watch":
                inbox.append({"do": f"Check the {p['name']} inbox of @{handle} and answer what needs an answer.",
                              "account": aid, "site": p["site"], "tool": "log_session"})
            tr = p["this_run"]
            if tr["posts"]:
                hs = (d.get("hook_next") or {}).get(p["site"])
                wait = f" Not before {time.strftime('%H:%M', time.localtime(p['next_post_at']))} (gap)." if p["next_post_at"] else ""
                posting.append({"do": f"Post {tr['posts']} reel(s) to {p['name']} for @{handle} "
                                      f"({p['posts']['done']}/{p['posts']['target']} today)." + (f" Next hook style there: {hs}." if hs else "") + wait,
                                "account": aid, "site": p["site"], "reels": p["ready"][:tr["posts"]], "hook_style": hs,
                                "tool": "mark_posted", "_behind": p["posts"]["target"] - p["posts"]["done"]})
            goals = {k: v for k, v in tr.items() if k not in ("posts",) and v}
            if goals:
                words = ", ".join(f"{v} {k}" for k, v in goals.items() if k != "minutes")
                engage.append({"do": f"{p['name']} for @{handle}: {goals.get('minutes', 0)} min" + (f", up to {words}" if words else " of watching only")
                                     + " this run. Every comment specific to what you watched.",
                               "account": aid, "site": p["site"], "goals": goals, "tool": "log_session"})
        ready_any = len({r for p in a_out["platforms"] for r in p["ready"]})
        need = max([p["posts"]["target"] for p in a_out["platforms"]] or [0])
        if ready_any < need:
            make.append({"do": f"Make {need - ready_any} reel(s) for @{handle}: fewer are ready than tomorrow's posts need.",
                         "account": aid, "tool": "create_reel"})
    posting.sort(key=lambda s: -s.pop("_behind"))
    wrap = [{"do": "Log every session and post, add a learning for anything the numbers showed, then rewrite the brief if it changed.",
             "tool": "log_session"}]
    steps = []
    for stage, group in (("blocker", blockers), ("metrics", reads), ("inbox", inbox), ("post", posting),
                         ("engage", engage), ("make", make), ("wrap_up", wrap)):
        for s in group:
            steps.append({"order": len(steps) + 1, "stage": stage, "kind": "", **s})
    return {"tier": tier, "runs_left": rl, "per_run": T, "steps": steps, "accounts": accounts_out}
