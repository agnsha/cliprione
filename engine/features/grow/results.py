"""Results: metrics per post (store "metrics"), follows per 1,000 views, stayed %, account stats over time."""
import hub
from .common import SITE_NAMES, find_account, now, site_arg

FIELDS = ["views", "reach", "likes", "comments", "shares", "saves", "follows", "avg_watch", "stayed"]


def post_for(a):
    posts = hub.store().get("posts", [])
    if a.get("post"):
        p = next((x for x in posts if x["id"] == a["post"]), None)
        if not p:
            raise hub.HttpError(404, f"no post {a['post']}: list_posts shows the ids")
        return p
    if a.get("url"):
        p = next((x for x in posts if x.get("url") and x["url"].rstrip("/") == str(a["url"]).rstrip("/")), None)
        if p:
            return p
    if a.get("reel") and a.get("site"):
        site = site_arg(a["site"])
        p = next((x for x in sorted(posts, key=lambda x: -x["at"]) if x.get("reel") == a["reel"] and x["site"] == site), None)
        if p:
            return p
    raise hub.HttpError(404, "name the post: post id, its url, or reel and site (list_posts shows them)")


def derived(m):
    v = m.get("views") or 0
    st = m.get("stayed")
    return {"follows_per_1k": round(1000 * (m.get("follows") or 0) / v, 2) if v else None,
            "stayed_pct": None if st is None else round(st * 100 if st <= 1 else st, 1)}


@hub.tool("record_reel_metrics", "Record a post's numbers as read from the platform's insights: views, reach, likes, comments, "
          "shares, saves, follows, avg_watch (seconds), stayed (share who kept watching past the start, 0-1 or %). Name the "
          "post by id, url, or reel + site.",
          {"post": {"type": "string"}, "url": {"type": "string"}, "reel": {"type": "string"}, "site": {"type": "string"},
           **{f: {"type": "number"} for f in FIELDS}}, writes=True)
def record_reel_metrics(a):
    p = post_for(a)
    m = {"at": now()}
    for f in FIELDS:
        if a.get(f) is not None:
            try:
                m[f] = float(a[f]) if f in ("avg_watch", "stayed") else int(a[f])
            except (TypeError, ValueError):
                raise hub.HttpError(400, f"{f} must be a number")
            if m[f] < 0:
                raise hub.HttpError(400, f"{f} cannot be negative")
    if len(m) == 1:
        raise hub.HttpError(400, "give at least one number, like views")
    if m.get("stayed", 0) > 100:
        raise hub.HttpError(400, "stayed is a share: 0-1 or 0-100 %")
    hub.store().update("metrics", lambda d: {**(d or {}), p["id"]: ((d or {}).get(p["id"], []) + [m])[-60:]})
    d = derived(m)
    return f"Recorded {p['id']} on {SITE_NAMES[p['site']]}: " + ", ".join(f"{k} {m[k]:g}" for k in FIELDS if k in m) + \
        (f"; {d['follows_per_1k']} follows per 1,000 views" if d["follows_per_1k"] is not None else "")


def table(a):
    metrics = hub.store().get("metrics") or {}
    accs = {x["id"]: x["handle"] for x in hub.store().get("accounts", [])}
    reels = {r["id"]: r.get("title", "") for r in hub.store().get("reels", [])}
    posts = hub.store().get("posts", [])
    if a.get("handle"):
        acc = find_account(a["handle"])
        posts = [p for p in posts if p["account"] == acc["id"]]
    if a.get("site"):
        posts = [p for p in posts if p["site"] == site_arg(a["site"])]
    if a.get("reel"):
        posts = [p for p in posts if p.get("reel") == a["reel"]]
    out = []
    for p in sorted(posts, key=lambda p: -p["at"]):
        hist = metrics.get(p["id"], [])
        last = hist[-1] if hist else {}
        out.append({**p, "handle": accs.get(p["account"], p["account"]), "title": reels.get(p.get("reel"), ""),
                    "metrics": last, "history": len(hist), **derived(last)})
    return out


@hub.tool("get_post_metrics", "Latest numbers per post with follows per 1,000 views and stayed %, newest first. Filter by "
          "post, handle, site or reel.", {"post": {"type": "string"}, "handle": {"type": "string"}, "site": {"type": "string"},
                                          "reel": {"type": "string"}, "limit": {"type": "integer"}})
def get_post_metrics(a):
    rows = table(a)
    if a.get("post"):
        rows = [r for r in rows if r["id"] == a["post"]]
        if rows:
            rows[0]["all"] = (hub.store().get("metrics") or {}).get(a["post"], [])
    return rows[: int(a.get("limit") or 30)]


def stats_series():
    accs = {x["id"]: x["handle"] for x in hub.store().get("accounts", [])}
    series = {}
    for s in hub.store().get("account_stats", []):
        if s.get("followers") is None:
            continue
        k = (s["account"], s["site"])
        series.setdefault(k, {"name": f"@{accs.get(s['account'], s['account'])} {SITE_NAMES.get(s['site'], s['site'])}",
                              "account": s["account"], "site": s["site"], "points": []})["points"].append([s["at"], s["followers"]])
    return sorted(series.values(), key=lambda x: -x["points"][-1][1])


@hub.route("GET", "/api/grow/results")
def results_page(req):
    rows = table({"site": req.query.get("site") or None})
    q = (req.query.get("q") or "").lower()
    if q:
        rows = [r for r in rows if q in f"{r.get('caption', '')} {r.get('title', '')} {r.get('url', '')} {r['handle']}".lower()]
    measured = [r for r in rows if r["metrics"].get("views")]
    views = sum(r["metrics"]["views"] for r in measured)
    follows = sum(r["metrics"].get("follows", 0) for r in measured)
    stayed = [r["stayed_pct"] for r in measured if r["stayed_pct"] is not None]
    by = sorted(measured, key=lambda r: -r["metrics"]["views"])
    return {"posts": rows, "series": stats_series(),
            "totals": {"posts": len(rows), "measured": len(measured), "views": views, "follows": follows,
                       "follows_per_1k": round(1000 * follows / views, 2) if views else None,
                       "stayed": round(sum(stayed) / len(stayed), 1) if stayed else None},
            "best": by[0]["id"] if by else None, "worst": by[-1]["id"] if len(by) > 1 else None}


@hub.route("POST", "/api/grow/metrics")
def metrics_route(req):
    return {"message": record_reel_metrics(req.body)}


@hub.route("POST", "/api/grow/stats")
def stats_route(req):
    from .accounts import record_account_stats
    return {"message": record_account_stats(req.body)}
