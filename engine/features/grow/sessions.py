"""Engagement sessions (what was watched and done, per account and site) and references saved from them."""
import re, time
import hub
from .common import SITE_NAMES, find_account, now, site_arg

KINDS = ["warmup", "engage", "post", "research", "inbox"]


def creator_of(url):
    m = re.search(r"(?:instagram|threads)\.\w+/(?!reel/|p/|explore|direct|accounts)@?([\w.]+)", url or "") or \
        re.search(r"/@([\w.-]+)", url or "") or re.search(r"x\.com/(?!home|i/|search|explore|messages)(\w+)", url or "")
    return m.group(1) if m else ""


def touch(acc, site, url, title, action=None, watched=None):
    """Called by the browser tools: keeps one running session per account and site (a new one after 30 quiet minutes)."""
    t = now()

    def f(lst):
        lst = lst or []
        cur = next((s for s in reversed(lst) if s["account"] == acc["id"] and s["site"] == site), None)
        if not cur or t - cur.get("last", 0) > 1800:
            cur = {"id": hub.new_id("ses"), "account": acc["id"], "site": site, "auto": True,
                   "kind": "warmup" if acc.get("status") == "warming" else "engage", "started": t, "last": t,
                   "minutes": 0, "items": [], "counts": {}, "notes": ""}
            lst.append(cur)
        cur["minutes"] = round((t - cur["started"]) / 60, 1)
        cur["last"] = t
        if action:
            cur["counts"][action] = cur["counts"].get(action, 0) + 1
        if action or watched:
            item = cur["items"][-1] if cur["items"] and cur["items"][-1]["url"] == url else None
            if not item:
                item = {"url": url, "title": (title or "")[:120], "creator": creator_of(url), "actions": [], "note": ""}
                cur["items"].append(item)
                del cur["items"][:-200]
            item["actions"].append(action or f"watched {watched:g} s")
        return lst[-500:]
    hub.store().update("sessions", f)


@hub.tool("log_session", "Write up an engagement session: kind (warmup/engage/post/research/inbox), minutes, items "
          "[{url, actions, creator, title, note}] and notes. Adds to the running session of that account and site when "
          "there is one from the last hour.",
          {"handle": {"type": "string"}, "site": {"type": "string"}, "kind": {"type": "string", "enum": KINDS},
           "minutes": {"type": "number"}, "items": {"type": "array", "items": {"type": "object"}}, "notes": {"type": "string"}},
          required=["site"], writes=True)
def log_session(a):
    acc, site = find_account(a.get("handle")), site_arg(a.get("site"))
    kind = a.get("kind") or "engage"
    if kind not in KINDS:
        raise hub.HttpError(400, f"kind must be one of {', '.join(KINDS)}")
    items = []
    for it in a.get("items") or []:
        if not isinstance(it, dict):
            raise hub.HttpError(400, "items are objects like {url, actions: [...], creator, title, note}")
        acts = it.get("actions") or []
        items.append({"url": str(it.get("url", "")), "title": str(it.get("title", ""))[:120],
                      "creator": str(it.get("creator") or creator_of(it.get("url", ""))),
                      "actions": acts if isinstance(acts, list) else [str(acts)], "note": str(it.get("note", ""))[:400]})
    t, out = now(), {}

    def f(lst):
        lst = lst or []
        cur = next((s for s in reversed(lst) if s["account"] == acc["id"] and s["site"] == site and t - s.get("last", 0) < 3600), None)
        if not cur:
            cur = {"id": hub.new_id("ses"), "account": acc["id"], "site": site, "started": t - int(float(a.get("minutes") or 0) * 60),
                   "last": t, "minutes": 0, "items": [], "counts": {}, "notes": ""}
            lst.append(cur)
        cur["kind"], cur["auto"] = kind, False
        if a.get("minutes") is not None:
            cur["minutes"] = round(float(a["minutes"]), 1)
        cur["items"] += items
        if a.get("notes"):
            cur["notes"] = (cur.get("notes", "") + "\n" + str(a["notes"])).strip()[:2000]
        out.update(cur)
        return lst[-500:]
    hub.store().update("sessions", f)
    hub.emit(f"Session logged: {kind} on {SITE_NAMES[site]} for @{acc['handle']}, {len(out['items'])} items", kind="grow",
             source="Grow")
    return {"id": out["id"], "items": len(out["items"]), "minutes": out["minutes"], "counts": out.get("counts", {})}


def sessions_list(a):
    lst = hub.store().get("sessions", [])
    acc = find_account(a.get("handle"), required=False) if a.get("handle") else None
    if acc:
        lst = [s for s in lst if s["account"] == acc["id"]]
    if a.get("site"):
        lst = [s for s in lst if s["site"] == site_arg(a["site"])]
    if a.get("kind"):
        lst = [s for s in lst if s.get("kind") == a["kind"]]
    return list(reversed(lst))[: int(a.get("limit") or 30)]


@hub.tool("list_sessions", "Engagement sessions, newest first, with counts and items.",
          {"handle": {"type": "string"}, "site": {"type": "string"}, "kind": {"type": "string"}, "limit": {"type": "integer"}})
def list_sessions(a):
    return sessions_list(a)


@hub.tool("add_references", "Save references found while browsing: [{url, site, creator, title, note}] (posts worth copying "
          "the format of, hooks, creators to watch).", {"items": {"type": "array", "items": {"type": "object"}},
                                                       "handle": {"type": "string"}}, required=["items"], writes=True)
def add_references(a):
    items = a.get("items")
    if not isinstance(items, list) or not items:
        raise hub.HttpError(400, "items must be a list like [{url, site, creator, title, note}]")
    acc = find_account(a.get("handle"), required=False)
    new = []
    for it in items:
        if not isinstance(it, dict) or not str(it.get("url", "")).startswith("http"):
            raise hub.HttpError(400, "every reference needs a url starting with http")
        new.append({"id": hub.new_id("ref"), "url": it["url"], "site": str(it.get("site", "")), "account": acc["id"] if acc else "",
                    "creator": str(it.get("creator") or creator_of(it["url"])), "title": str(it.get("title", ""))[:160],
                    "note": str(it.get("note", ""))[:600], "at": now()})

    def f(lst):
        have = {r["url"] for r in lst or []}
        return ((lst or []) + [r for r in new if r["url"] not in have])[-2000:]
    hub.store().update("references", f)
    hub.emit(f"{len(new)} references saved", kind="grow", source="Grow")
    return f"Saved {len(new)} references."


def refs_list(a):
    q = str(a.get("query") or "").lower()
    lst = [r for r in hub.store().get("references", []) if not q or q in " ".join(str(v) for v in r.values()).lower()]
    return list(reversed(lst))[: int(a.get("limit") or 50)]


@hub.tool("list_references", "Saved references, newest first; query searches url, creator, title and note.",
          {"query": {"type": "string"}, "limit": {"type": "integer"}})
def list_references(a):
    return refs_list(a)


@hub.route("GET", "/api/grow/sessions")
def sessions_page(req):
    accs = {x["id"]: x["handle"] for x in hub.store().get("accounts", [])}
    lst = sessions_list({"limit": 200, "site": req.query.get("site") or None})
    for s in lst:
        s["handle"] = accs.get(s["account"], s["account"])
    week = [s for s in lst if s["started"] > time.time() - 7 * 86400]
    return {"sessions": lst, "references": refs_list({"limit": 300, "query": req.query.get("q", "")}),
            "week": {"sessions": len(week), "minutes": round(sum(s.get("minutes", 0) for s in week)),
                     "items": sum(len(s["items"]) for s in week),
                     "actions": sum(sum(s.get("counts", {}).values()) for s in week)}}


@hub.route("POST", "/api/grow/references")
def references_add(req):
    return add_references({"items": [req.body]})


@hub.route("POST", "/api/grow/references/{id}/delete")
def references_delete(req):
    hub.store().update("references", lambda l: [r for r in l or [] if r["id"] != req.params["id"]])
    return {"ok": True}
