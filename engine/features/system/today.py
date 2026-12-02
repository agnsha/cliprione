"""The Today dashboard in one call: posts vs targets, followers, reels, what needs the user, the day timeline,
autopilot and the plan. Every part is optional: a missing key or tool gives an empty part, never an error."""
import time

import hub
from .common import SITE_NAMES, day_start, is_today, ts
from . import status

ACTIONS = ("likes", "follows", "saves", "comments", "messages", "minutes")
IN_WORKS = ("draft", "needs_hook", "rendering", "rendered")
RESEARCH_TOOLS = {"find_clips", "save_clip", "refresh_trends", "get_trends", "propose_reels", "repost_video"}
STOPPED = {"stopped", "failed", "error", "timeout", "cancelled"}


def _peek(name, args=None):
    """Another feature's status tool; quiet so the dashboard's polling never floods the feed."""
    if name not in hub.TOOLS:
        return None, None
    try:
        return hub.call_tool(name, args or {}, "Today", quiet=True), None
    except Exception as e:  # another module's bug shows as a note on Today, never breaks it
        return None, str(e)


def _next_time(times, now):
    """The next "HH:MM" from a list, today or tomorrow."""
    best = None
    for hm in times or []:
        try:
            h, m = map(int, str(hm).split(":"))
        except ValueError:
            continue
        t = day_start(now) + h * 3600 + m * 60
        t = t if t > now else t + 86400
        best = t if best is None else min(best, t)
    return best


def _autopilot(now):
    out, err = _peek("autopilot_status")
    ap = (hub.GLOBAL.get("ai") or {}).get("autopilot") or {}
    times = ap.get("times") or []
    if isinstance(out, dict):
        on = bool(out.get("on", ap.get("on")))
        nxt = ts(out.get("next_run_at") or out.get("next_run") or out.get("next_at"))
        return {"source": "tool", "on": on, "app": out.get("app_name") or out.get("app") or ap.get("app"),
                "next_at": nxt or (_next_time(times, now) if on else None), "exact": out.get("next_run_exact"),
                "running": out.get("running") or None, "runs_today": out.get("runs_today"), "times": times,
                "needs_you": [x for x in out.get("needs_you") or [] if x], "last": out.get("last_report"), "error": None}
    return {"source": "settings" if ap else None, "on": bool(ap.get("on")), "app": ap.get("app"), "running": None,
            "next_at": _next_time(times, now) if ap.get("on") else None, "times": times, "needs_you": [], "last": None,
            "runs_today": None, "error": err}


def _reports():
    """This workspace's autopilot reports (with multi-run each run belongs to one workspace)."""
    wid = hub.workspace_id()
    return [r for r in ((hub.GLOBAL.get("ai") or {}).get("autopilot") or {}).get("reports") or []
            if isinstance(r, dict) and r.get("workspace", wid) == wid]


def _run_label(r):
    posted = r.get("posted") if isinstance(r.get("posted"), list) else []
    bits = [f"Autopilot run ({r.get('kind') or 'main'})", str(r.get("status") or "").replace("ok", "done")]
    if posted:
        bits.append(f"{len(posted)} posted")
    if r.get("needs_you"):
        bits.append(f"{len(r['needs_you'])} need you")
    return " · ".join(b for b in bits if b)


def _spans(events, gap=900):
    """Feed events close together (15 min) become one span on the timeline."""
    spans = []
    for e in sorted(events, key=lambda e: e["at"]):
        if spans and e["at"] - spans[-1]["end"] <= gap:
            spans[-1]["end"] = e["at"]
            spans[-1]["count"] += 1
            spans[-1]["last"] = e.get("text", "")
        else:
            spans.append({"at": e["at"], "end": e["at"], "count": 1, "label": e.get("text", ""), "last": e.get("text", "")})
    return spans


def summary(req=None):
    now = time.time()
    t0 = day_start(now)
    st = hub.store()
    accounts = [a for a in st.get("accounts", []) if isinstance(a, dict)]
    posts = [p for p in st.get("posts", []) if isinstance(p, dict)]
    reels = [r for r in st.get("reels", []) if isinstance(r, dict)]
    counts = (st.get("counts") or {}).get(hub.today(), {})
    activity = [e for e in st.get("activity", []) if isinstance(e, dict) and isinstance(e.get("at"), (int, float))]
    approvals = [a for a in st.get("approvals", []) if isinstance(a, dict) and a.get("status") == "waiting"]
    posts_today = [p for p in posts if is_today(p.get("at"))]
    handle = {a.get("id"): a.get("handle") or a.get("id") for a in accounts}

    # ---- per account and platform ----
    grow, _ = _peek("list_accounts")  # Grow's view knows the recommended ceilings when the user set no limit
    post_caps = {(a.get("id"), p.get("site")): p.get("posts_limit") for a in (grow or {}).get("accounts") or []
                 if isinstance(a, dict) for p in a.get("sites") or [] if isinstance(p, dict)} if isinstance(grow, dict) else {}
    rows = []
    for a in accounts:
        for site, p in (a.get("platforms") or {}).items():
            if not isinstance(p, dict) or not p.get("on"):
                continue
            lim = ((a.get("limits") or {}).get(site) or {})
            c = (counts.get(a.get("id")) or {}).get(site) or {}
            done = sum(1 for x in posts_today if x.get("account") == a.get("id") and x.get("site") == site)
            rows.append({"account": a.get("id"), "handle": p.get("handle") or p.get("channel") or a.get("handle"), "site": site,
                         "status": a.get("status"), "signed_in": p.get("signed_in"),
                         "posts": {"done": max(done, int(c.get("posts") or 0)),
                                   "limit": lim["posts"] if lim.get("posts") is not None else post_caps.get((a.get("id"), site))},
                         "actions": [{"key": k, "done": int(c.get(k) or 0), "limit": lim.get(k)} for k in ACTIONS
                                     if lim.get(k) or c.get(k)]})
    target = sum(int(r["posts"]["limit"] or 0) for r in rows)
    by_site = {}
    for p in posts_today:
        by_site[p.get("site") or "other"] = by_site.get(p.get("site") or "other", 0) + 1

    # ---- followers ----
    series = {}
    for s in st.get("account_stats", []):
        t, f = ts(s.get("at")) if isinstance(s, dict) else None, s.get("followers") if isinstance(s, dict) else None
        if t is None or not isinstance(f, (int, float)):
            continue
        key = (s.get("account"), s.get("site"))
        series.setdefault(key, []).append([int(t), f])
    lines, total, week_ago = [], 0, 0
    for (acc, site), pts in series.items():
        pts.sort()
        total += pts[-1][1]
        before = [p for p in pts if p[0] <= now - 7 * 86400]
        week_ago += (before[-1] if before else pts[0])[1]
        lines.append({"name": f"{handle.get(acc, acc) or 'account'} · {site}", "points": pts[-90:], "latest": pts[-1][1]})
    lines.sort(key=lambda l: -l["latest"])

    # ---- reels ----
    posted_reels = [r for r in reels if r.get("status") == "posted"]
    latest = sorted(reels, key=lambda r: ts(r.get("updated")) or ts(r.get("created")) or 0, reverse=True)[:8]

    # ---- the day timeline ----
    today_ev = [e for e in activity if e["at"] >= t0]
    marks = [{"kind": "post", "at": ts(p["at"]), "label": f"Posted to {SITE_NAMES.get(p.get('site'), p.get('site') or 'a platform')}"
              + (f" as {handle.get(p.get('account'))}" if p.get("account") in handle else ""), "url": p.get("url")}
             for p in posts_today]
    for r in _reports():
        a = ts(r.get("started") or r.get("at"))
        if a is None or a < t0:
            continue
        e = ts(r.get("ended") or r.get("finished")) or (a + 60 * float(r.get("minutes") or 0)) or a
        marks.append({"kind": "run", "at": a, "end": max(a, e), "status": r.get("status"), "report": r.get("id"),
                      "label": r.get("summary") or _run_label(r)})
    ran = [m for m in marks if m["kind"] == "run"]
    if not ran:  # no reports yet: the autopilot's own lines in the feed stand in for them
        for sp in _spans([e for e in today_ev if str(e.get("source", "")).lower() == "autopilot"]):
            marks.append({"kind": "run", "at": sp["at"], "end": sp["end"], "label": f"Autopilot: {sp['label'][:80]}"})
    research = [e for e in today_ev if e.get("lane") == "research" or e.get("tool") in RESEARCH_TOOLS
                or str(e.get("source", "")).lower() in ("research", "trends")]
    for sp in _spans(research):
        marks.append({"kind": "research", "at": sp["at"], "end": sp["end"],
                      "label": sp["label"][:90] + (f" (+{sp['count'] - 1} more)" if sp["count"] > 1 else "")})
    for e in today_ev:
        if e.get("kind") == "error":
            marks.append({"kind": "error", "at": e["at"], "label": e.get("text", "")[:140], "source": e.get("source")})
    ap = _autopilot(now)
    if ap["running"] and isinstance(ap["running"], dict) and ap["running"].get("started"):
        marks.append({"kind": "run", "at": ap["running"]["started"], "end": now, "live": True, "label": "Autopilot run going now"})
    if ap["on"]:
        for hm in ap["times"]:
            t = _next_time([hm], t0 - 1)
            if t and now < t < t0 + 86400:
                marks.append({"kind": "plan", "at": t, "label": f"Autopilot planned at {hm}"})

    # ---- what needs the user ----
    needs = []
    if approvals:
        needs.append({"kind": "approval", "text": f"{len(approvals)} waiting for your OK before they go out",
                      "detail": approvals[0].get("text", "")[:120], "pages": ["approvals", "accounts", "inbox"]})
    for r in rows:
        if r["signed_in"] is False:
            needs.append({"kind": "signin", "text": f"{SITE_NAMES.get(r['site'], r['site'])} {('@' + r['handle']) if r['handle'] else ''} is signed out",
                          "detail": "Sign in again in Cliprione's browser for this account.", "pages": ["accounts"]})
    for e in today_ev:
        if e.get("tool") == "post_failed" or (e.get("kind") == "error" and "post" in str(e.get("tool", ""))):
            needs.append({"kind": "post", "text": "A post failed", "detail": e.get("text", "")[:140], "at": e["at"], "pages": ["accounts", "results"]})
    for r in _reports():
        if str(r.get("status", "")).lower() in STOPPED and is_today(r.get("started") or r.get("at")):
            needs.append({"kind": "run", "text": f"An autopilot run {r['status']}", "detail": str(r.get("summary") or r.get("error") or r.get("stopped") or "")[:140],
                          "at": ts(r.get("started") or r.get("at")), "pages": ["autopilot"]})
    for x in ap["needs_you"][:5]:
        needs.append({"kind": "ai", "text": str(x.get("text") or x.get("do") or x) if isinstance(x, dict) else str(x),
                      "detail": "From the last autopilot run", "pages": ["autopilot"]})
    hooks = [r for r in reels if r.get("status") == "needs_hook"]
    if hooks:
        needs.append({"kind": "hook", "text": f"{len(hooks)} reel{'s' if len(hooks) > 1 else ''} need{'' if len(hooks) > 1 else 's'} a hook",
                      "detail": hooks[0].get("title") or "", "pages": ["studio"], "params": {"id": hooks[0].get("id")}})
    free = status.disk_free_gb()
    if free < 3:
        needs.append({"kind": "disk", "text": f"Only {free:.1f} GB free", "detail": "Renders and downloads fail below 3 GB.", "pages": ["help"]})

    plan, plan_err = _peek("get_today")
    ws = next((w for w in hub.GLOBAL.get("workspaces", []) if w.get("id") == hub.workspace_id()), {"name": hub.workspace_id()})
    brand = st.get("brand") or {}
    return {
        "now": int(now), "day_start": int(t0), "tz_offset": time.localtime(now).tm_gmtoff, "workspace": ws.get("name"), "brand": brand.get("name") or "",
        "accounts": [{"id": a.get("id"), "handle": a.get("handle"), "status": a.get("status")} for a in accounts],
        "posts": {"done": len(posts_today), "target": target or None, "by_site": by_site},
        "rows": rows,
        "followers": {"total": total if series else None, "week": (total - week_ago) if series else None, "series": lines[:4]},
        "reels": {"total": len(reels), "posted": len(posted_reels), "in_works": sum(1 for r in reels if r.get("status") in IN_WORKS),
                  "posted_today": len({p.get("reel") for p in posts_today if p.get("reel")}),
                  "latest": [{k: r.get(k) for k in ("id", "title", "hook", "status", "cover", "video", "style", "preset", "duration")}
                             | {"updated": ts(r.get("updated")) or ts(r.get("created"))} for r in latest]},
        "approvals": len(approvals), "needs": needs,
        "errors": [e for e in activity if e.get("kind") == "error" and e["at"] > now - 86400][-5:][::-1],
        "feed": activity[-40:][::-1],
        "timeline": sorted((m for m in marks if m.get("at")), key=lambda m: m["at"]),
        "autopilot": ap,
        "plan": plan if plan is not None else None, "plan_error": plan_err, "has_plan_tool": "get_today" in hub.TOOLS,
    }


def run_autopilot(req):
    """Run now: hands over to the AI module's own run tool (whichever name it registered)."""
    for name in ("run_autopilot", "autopilot_run", "run_autopilot_now", "autopilot_run_now"):
        if name in hub.TOOLS:
            return {"tool": name, "result": hub.call_tool(name, {}, "Today")}
    raise hub.HttpError(404, "Autopilot is not set up in this build yet. Open AI > Autopilot.")


hub.route("GET", "/api/today")(summary)
hub.route("POST", "/api/today/run-autopilot")(run_autopilot)
