"""Learn: what the AI works from. The training store (ratings, openings, topics, rules, the brief, the user's words,
learnings), the playbook docs, post scores and tests, today's ordered plan and the overview the AI reads first."""
import os, re, time
import hub
from . import logic
from .logic import HOOK_STYLES, PLATFORMS, SITE_NAMES

PLAYBOOK_DIR = os.path.join(hub.ROOT, "engine", "playbook")
TRAINING = {"ratings": {}, "openings": {}, "topics": [], "rules": [], "brief": {"text": "", "at": 0}, "feedback": [], "learnings": []}


# ---------- store ----------

def training():
    t = hub.store().get("training") or {}
    return {k: t.get(k, v if not isinstance(v, (dict, list)) else type(v)(v)) for k, v in TRAINING.items()}


def update_training(fn):
    def go(old):
        t = {**{k: (type(v)(v) if isinstance(v, (dict, list)) else v) for k, v in TRAINING.items()}, **(old or {})}
        fn(t)
        return t
    return hub.store().update("training", go)


def builtin_docs():
    docs = []
    for f in sorted(os.listdir(PLAYBOOK_DIR)) if os.path.isdir(PLAYBOOK_DIR) else []:
        if f.endswith(".md"):
            text = open(os.path.join(PLAYBOOK_DIR, f), encoding="utf-8").read()
            m = re.match(r"#\s+(.+)", text)
            docs.append({"id": "pb_" + f[:-3], "title": m.group(1).strip() if m else f[:-3], "text": text, "mine": False})
    return docs


def playbook():
    """Built-in docs come from engine/playbook/*.md (so app updates reach them); the user's own live in the store.
    The store key holds both, built-ins refreshed here, so a module reading it directly sees everything."""
    built = builtin_docs()
    mine = [d for d in hub.store().get("playbook") or [] if isinstance(d, dict) and d.get("mine")]
    docs = built + mine
    if (hub.store().get("playbook") or []) != docs:
        hub.store().set("playbook", docs)
    return docs


def reels():
    return [r for r in hub.store().get("reels") or [] if isinstance(r, dict) and r.get("id")]


def rows():
    s = hub.store()
    return logic.scored_posts(s.get("posts") or [], s.get("metrics") or {}, reels())


def text(args, key, lo=1, hi=2000, name=None):
    v = str(args.get(key) or "").strip()
    if len(v) < lo:
        raise hub.HttpError(400, f"{name or key} is empty: write what you want saved")
    if len(v) > hi:
        raise hub.HttpError(400, f"{name or key} is {len(v)} characters; keep it under {hi}")
    return v


def peek(name, args=None):
    """Read another feature's read-only tool without a feed line: page views should not fill the activity feed."""
    t = hub.TOOLS.get(name)
    if not t:
        return None
    try:
        return t["fn"](args or {})
    except Exception:
        return None


# ---------- votes, words, rules, learnings, brief ----------

@hub.tool("record_votes", "Record the user's votes: ratings {reel_id: {stars 1-5 (0 clears), note}}, "
          "openings {reel_id: up/down/none} (thumbs on a reel's opening), topics [{text, dir: more/less/none}].",
          {"ratings": {"type": "object"}, "openings": {"type": "object"}, "topics": {"type": "array"}}, writes=True)
def record_votes(args):
    ratings, openings, topics = args.get("ratings") or {}, args.get("openings") or {}, args.get("topics") or []
    if isinstance(ratings, list):
        ratings = {r.get("reel"): r for r in ratings if isinstance(r, dict)}
    if not (ratings or openings or topics):
        raise hub.HttpError(400, "nothing to record: pass ratings, openings or topics")
    known = {r["id"] for r in reels()} | {p.get("reel") for p in hub.store().get("posts") or [] if isinstance(p, dict)}
    for rid in list(ratings) + list(openings):
        if rid not in known:
            raise hub.HttpError(400, f"no reel {rid}: list_reels shows the ids")
    clean_r = {}
    for rid, v in ratings.items():
        v = v if isinstance(v, dict) else {"stars": v}
        try:
            stars = int(v.get("stars") or 0)
        except (TypeError, ValueError):
            raise hub.HttpError(400, f"stars for {rid} must be a whole number 1-5 (0 clears)")
        if not 0 <= stars <= 5:
            raise hub.HttpError(400, f"stars for {rid} must be 1-5 (0 clears)")
        clean_r[rid] = (stars, str(v.get("note") or "").strip()[:500], "note" in v)
    for rid, v in openings.items():
        if v not in ("up", "down", "none", None):
            raise hub.HttpError(400, f"opening vote for {rid} must be up, down or none")
    clean_t = []
    for t in topics:
        t = t if isinstance(t, dict) else {"text": t, "dir": "more"}
        tx = str(t.get("text") or "").strip()
        if not 2 <= len(tx) <= 80 or t.get("dir") not in ("more", "less", "none"):
            raise hub.HttpError(400, "each topic needs text (2-80 characters) and dir more, less or none")
        clean_t.append((tx, t["dir"]))

    def go(tr):
        for rid, (stars, note, has_note) in clean_r.items():
            old = tr["ratings"].get(rid) or {}
            if stars == 0 and not note:
                tr["ratings"].pop(rid, None)
            else:
                tr["ratings"][rid] = {"stars": stars or old.get("stars", 0), "note": note if has_note else old.get("note", ""), "at": int(time.time())}
        for rid, v in openings.items():
            if v in ("up", "down"):
                tr["openings"][rid] = v
            else:
                tr["openings"].pop(rid, None)
        for tx, dr in clean_t:
            tr["topics"] = [x for x in tr["topics"] if x.get("text", "").lower() != tx.lower()]
            if dr != "none":
                tr["topics"].append({"text": tx, "dir": dr, "at": int(time.time())})
    update_training(go)
    bits = [f"{len(clean_r)} rating(s)"] * bool(clean_r) + [f"{len(openings)} opening vote(s)"] * bool(openings) + [f"{len(clean_t)} topic(s)"] * bool(clean_t)
    return "Recorded " + ", ".join(bits) + "."


@hub.tool("save_feedback", "Save the user's own words about the reels or the work, as they said them (optional reel id). "
          "The AI turns them into rules; the words themselves stay as written.",
          {"text": {"type": "string"}, "reel": {"type": "string"}}, ["text"], writes=True)
def save_feedback(args):
    tx = text(args, "text", 2, 2000, "feedback")
    item = {"id": hub.new_id("fb"), "text": tx, "reel": args.get("reel") or None, "at": int(time.time())}
    update_training(lambda t: t.update(feedback=(t["feedback"] + [item])[-300:]))
    hub.emit("Feedback saved for the AI", "info", "Learn")
    return f"Saved the user's words ({item['id']})."


@hub.tool("save_playbook_note", "Save a working note. kind: rule (always do this), more (do more of), less (do less of), "
          "or doc (a playbook doc of the user's own; needs title). Pass id to edit an existing one.",
          {"text": {"type": "string"}, "kind": {"type": "string", "enum": ["rule", "more", "less", "doc"]},
           "title": {"type": "string"}, "id": {"type": "string"}}, ["text"], writes=True)
def save_playbook_note(args):
    kind = args.get("kind") or "rule"
    if kind not in ("rule", "more", "less", "doc"):
        raise hub.HttpError(400, "kind must be rule, more, less or doc")
    nid = args.get("id")
    if kind == "doc":
        body = text(args, "text", 2, 40000, "doc text")
        title = text(args, "title", 2, 120, "title")
        if nid and nid.startswith("pb_"):
            raise hub.HttpError(400, "built-in docs can't be edited; add your own doc instead")
        nid = nid or hub.new_id("doc")
        playbook()
        hub.store().update("playbook", lambda docs: [d for d in docs or [] if d.get("id") != nid] +
                           [{"id": nid, "title": title, "text": body, "mine": True, "at": int(time.time())}])
        return f"Saved your doc '{title}' ({nid})."
    tx = text(args, "text", 2, 600, "note")
    item = {"id": nid or hub.new_id("rule"), "text": tx, "kind": kind, "at": int(time.time())}

    def go(t):
        if nid and not any(r.get("id") == nid for r in t["rules"]):
            raise hub.HttpError(404, f"no note {nid}: get_playbook lists the notes")
        if not nid and any(r.get("text", "").lower() == tx.lower() for r in t["rules"]):
            raise hub.HttpError(400, "that note is already saved")
        t["rules"] = [r for r in t["rules"] if r.get("id") != item["id"]] + [item]
    update_training(go)
    return f"Saved {kind} note {item['id']}."


@hub.tool("delete_playbook_note", "Delete a rule / more / less note, or a playbook doc of the user's own, by id.",
          {"id": {"type": "string"}}, ["id"], writes=True)
def delete_playbook_note(args):
    nid = text(args, "id", 1, 80)
    if nid.startswith("pb_"):
        raise hub.HttpError(400, "built-in docs can't be deleted")
    if any(d.get("id") == nid for d in playbook()):
        hub.store().update("playbook", lambda docs: [d for d in docs if d.get("id") != nid])
        return f"Deleted doc {nid}."
    found = []
    update_training(lambda t: (found.extend(r for r in t["rules"] if r.get("id") == nid),
                               t.update(rules=[r for r in t["rules"] if r.get("id") != nid])))
    if not found:
        raise hub.HttpError(404, f"no note or doc {nid}")
    return f"Deleted note {nid}."


@hub.tool("add_learning", "Add something the numbers or the user taught (text, optional evidence and platform). "
          "Keep it one finding, with the numbers behind it.",
          {"text": {"type": "string"}, "evidence": {"type": "string"}, "platform": {"type": "string"}}, ["text"], writes=True)
def add_learning(args):
    tx = text(args, "text", 4, 600, "learning")
    site = args.get("platform") or None
    if site and site not in PLATFORMS:
        raise hub.HttpError(400, f"platform must be one of {', '.join(PLATFORMS)}")
    item = {"id": hub.new_id("ln"), "text": tx, "evidence": str(args.get("evidence") or "")[:600], "platform": site, "at": int(time.time())}

    def go(t):
        if any(x.get("text", "").lower() == tx.lower() for x in t["learnings"]):
            raise hub.HttpError(400, "that learning is already saved")
        t["learnings"] = (t["learnings"] + [item])[-200:]
    update_training(go)
    hub.emit(f"Learned: {tx[:120]}", "info", "Learn")
    return f"Added learning {item['id']}."


@hub.tool("delete_learning", "Delete a learning by id (when it turned out wrong or old).", {"id": {"type": "string"}}, ["id"], writes=True)
def delete_learning(args):
    nid = text(args, "id", 1, 80)
    gone = []
    update_training(lambda t: (gone.extend(x for x in t["learnings"] if x.get("id") == nid),
                               t.update(learnings=[x for x in t["learnings"] if x.get("id") != nid])))
    if not gone:
        raise hub.HttpError(404, f"no learning {nid}")
    return f"Deleted learning {nid}."


@hub.tool("save_brief", "Rewrite the brief: the short text at the top of every Learn page that says what you work from "
          "(what to make more and less of, the hook style next per platform, what the numbers say). Plain words.",
          {"text": {"type": "string"}}, ["text"], writes=True)
def save_brief(args):
    tx = text(args, "text", 20, 4000, "brief")
    update_training(lambda t: t.update(brief={"text": tx, "at": int(time.time())}))
    hub.emit("Brief updated", "info", "Learn")
    return "Brief saved."


@hub.tool("get_playbook", "The playbook: without id, the doc list and the user's rules / more / less notes; with id, one doc's full text; "
          "all=true returns every doc in full.", {"id": {"type": "string"}, "all": {"type": "boolean"}})
def get_playbook(args):
    docs = playbook()
    if args.get("id"):
        d = next((d for d in docs if d["id"] == args["id"]), None)
        if not d:
            raise hub.HttpError(404, f"no doc {args['id']}: get_playbook without id lists them")
        return d
    t = training()
    return {"docs": docs if args.get("all") else [{"id": d["id"], "title": d["title"], "mine": d["mine"], "words": len(d["text"].split())} for d in docs],
            "rules": t["rules"], "topics": t["topics"]}


# ---------- performance ----------

def performance(platform=None, account=None, days=60):
    now = time.time()
    rs = [r for r in rows() if (not platform or r["site"] == platform) and (not account or r["account"] == account)
          and (not r["at"] or now - r["at"] <= days * 86400)]
    t = training()
    sites = sorted({r["site"] for r in rs if r["site"]}, key=lambda s: PLATFORMS.index(s) if s in PLATFORMS else 99)
    if platform and platform not in sites:
        sites.append(platform)
    tests = {}
    for s in sites:
        on = [r for r in rs if r["site"] == s]
        tests[s] = {"posts": len(on), "scored": sum(r["score"] is not None for r in on),
                    "by_style": logic.group_by(on, "style"), "by_format": logic.group_by(on, "format"),
                    "by_length": logic.group_by(on, "length_band"), "by_hook_style": logic.group_by(on, "hook_style"),
                    "hook_test": logic.hook_test(on), "signals": logic.signals(on, s)}
    since = (t["brief"] or {}).get("at") or 0
    newer = {
        "ratings": {k: v for k, v in t["ratings"].items() if (v or {}).get("at", 0) > since},
        "openings": t["openings"] if not since else {},  # votes carry no time: only before the first brief
        "feedback": [x for x in t["feedback"] if x.get("at", 0) > since],
        "rules": [x for x in t["rules"] if x.get("at", 0) > since],
        "topics": [x for x in t["topics"] if x.get("at", 0) > since],
        "learnings": [x for x in t["learnings"] if x.get("at", 0) > since],
        "posts_read": [{"post": r["post"], "site": r["site"], "title": r["title"], "score": r["score"]} for r in rs if (r["read_at"] or 0) > since],
    }
    scored = [r for r in rs if r["score"] is not None]
    return {
        "how_scored": "0-100 per post from its latest read: " + ", ".join(f"{p['label']} {p['weight']}" for p in logic.SCORE_PARTS.values())
                      + ". Parts not measured are left out and the rest scale up. About 70% stayed is the line between a post that "
                        "breaks out and one that stops at the first test.",
        "brief": t["brief"], "newer_than_brief": newer,
        "summary": {"posts": len(rs), "scored": len(scored), "avg_score": round(sum(r["score"] for r in scored) / len(scored)) if scored else None,
                    "best": max(scored, key=lambda r: r["score"], default=None), "worst": min(scored, key=lambda r: r["score"], default=None)},
        "tests": tests,
        "next_hook_style": {s: tests[s]["hook_test"]["next"] for s in tests},
        "disagreements": logic.disagreements(rs, t["ratings"], t["openings"]),
        "learnings": t["learnings"][-30:],
        "posts": rs[:60],
    }


@hub.tool("get_performance", "How the posted reels did: a 0-100 score per post (hold, skips, shares, follows, saves, comments, likes per reach), "
          "tests by style, format, length band and hook style per platform with the hook style to use next there, "
          "the brief plus everything newer, learnings, and ratings that disagree with the numbers.",
          {"platform": {"type": "string"}, "account": {"type": "string"}, "days": {"type": "number"}})
def get_performance(args):
    site = args.get("platform") or None
    if site and site not in PLATFORMS:
        raise hub.HttpError(400, f"platform must be one of {', '.join(PLATFORMS)}")
    try:
        days = max(1, min(365, int(args.get("days") or 60)))
    except (TypeError, ValueError):
        raise hub.HttpError(400, "days must be a number of days, like 30")
    return performance(site, args.get("account") or None, days)


# ---------- today ----------

def _warmup(accts):
    """GROW's warm-up plan per account and platform -> {(account, site): {ceilings, left, phase, day}}.
    Without GROW (or when it refuses one), get_today falls back to the account's limits minus today's counts."""
    out = {}
    if "get_warmup_plan" not in hub.TOOLS:
        return out
    for a in accts:
        for site, pc in (a.get("platforms") or {}).items():
            if not (pc or {}).get("on") or site not in PLATFORMS or a.get("status") == "paused":
                continue
            try:
                p = hub.call_tool("get_warmup_plan", {"handle": a.get("handle"), "site": site}, source="Learn", quiet=True)
            except Exception:
                continue
            rows_ = [r for r in p.get("ceilings") or [] if isinstance(r, dict) and r.get("kind")]
            out[(a["id"], site)] = {"ceilings": {r["kind"]: r.get("limit") or 0 for r in rows_},
                                    "left": {r["kind"]: max(0, (r.get("limit") or 0) - (r.get("used") or 0)) for r in rows_},
                                    "phase": p.get("phase_label") or p.get("phase"), "day": p.get("day")}
    return out


def today(account=None):
    s = hub.store()
    accts = [a for a in s.get("accounts") or [] if isinstance(a, dict) and (not account or a.get("id") == account)]
    if account and not accts:
        raise hub.HttpError(404, f"no account {account}: list_accounts shows the ids")
    auto = (hub.GLOBAL.get("ai") or {}).get("autopilot") or {}
    all_rows = rows()
    perf_tests = {site: logic.hook_test([r for r in all_rows if r["site"] == site])["next"] for site in PLATFORMS}
    d = {"accounts": accts, "counts_today": (s.get("counts") or {}).get(hub.today()) or {}, "posts": s.get("posts") or [],
         "metrics": s.get("metrics") or {}, "reels": reels(), "sessions": s.get("sessions") or [], "approvals": s.get("approvals") or [],
         "settings": s.get("settings") or {}, "tier": auto.get("tier"), "times": auto.get("times") if auto.get("on") else None,
         "warmup": _warmup(accts), "hook_next": perf_tests}
    return logic.plan_today(d)


@hub.tool("get_today", "What is left today for every account and platform (posts done vs target, what is left of each limit, "
          "inbox not checked, reels ready to post, metrics due) and THIS RUN goals sized to the usage tier, "
          "as steps in the order to work them.", {"account": {"type": "string"}})
def get_today(args):
    out = today(args.get("account") or None)
    if not out["accounts"]:
        out["steps"] = [{"order": 1, "stage": "blocker", "kind": "needs_user",
                         "do": "No accounts yet: ask the user to add one on the Accounts page (save_account).", "tool": "save_account"}]
    return out


# ---------- overview ----------

def _doc(name):
    p = os.path.join(PLAYBOOK_DIR, name)
    return open(p, encoding="utf-8").read().strip() if os.path.exists(p) else ""


def overview():
    s, t = hub.store(), training()
    brand = s.get("brand") or {}
    st = s.get("styles") or {}
    on = [k for k, v in (st.get("enabled") or {}).items() if v]
    td = today()
    L = [_doc("00-working-rules.md"), "", "# This workspace", ""]
    if brand:
        L += [f"Brand: {brand.get('name') or 'not named'}.", f"About: {brand.get('about') or 'not written yet'}.",
              f"Topics: {', '.join(brand.get('topics') or []) or 'none set'}.", f"Voice: {brand.get('voice') or 'not set'}.",
              f"Never: {brand.get('never') or 'nothing listed'}."]
        if brand.get("links"):
            L.append("Links (only when asked to share one): " + ", ".join(map(str, brand["links"])))
    else:
        L.append("No brand profile yet: ask the user to fill Settings > Brand before writing captions.")
    L += ["", f"Styles on: {', '.join(on) if on else 'none switched on (Styles page)'}; mix {st.get('mix') or 'balanced'}."]
    L += ["", "## The brief", (t["brief"] or {}).get("text") or "No brief yet. Write one with save_brief after reading get_performance."]
    if t["rules"]:
        L += ["", "## The user's rules (binding)"] + [f"- [{r['kind']}] {r['text']}" for r in t["rules"]]
    if t["topics"]:
        L += ["", "## Topics", "More of: " + (", ".join(x["text"] for x in t["topics"] if x["dir"] == "more") or "none"),
              "Less of: " + (", ".join(x["text"] for x in t["topics"] if x["dir"] == "less") or "none")]
    if t["feedback"]:
        L += ["", "## The user's latest words"] + [f"- \"{x['text']}\"" for x in t["feedback"][-8:]]
    if t["learnings"]:
        L += ["", "## Learnings"] + [f"- {x['text']}" + (f" ({x['evidence']})" if x.get("evidence") else "") for x in t["learnings"][-15:]]
    L += ["", "## Accounts and today", f"Usage tier {td['tier']}: {td['per_run']['platforms']} platforms per account per run, "
          f"{td['per_run']['minutes']} min each; {td['runs_left']} run(s) left today including this one."]
    if not td["accounts"]:
        L.append("No accounts yet.")
    for a in td["accounts"]:
        L.append(f"- @{a['handle']} ({a['status']}): " + ("; ".join(
            f"{p['name']} {p['posts']['done']}/{p['posts']['target']} posts" + ("" if p["signed_in"] else ", SIGNED OUT")
            + (f", {len(p['ready'])} ready" if p["ready"] else "") + (f", {len(p['metrics_due'])} reads due" if p["metrics_due"] else "")
            for p in a["platforms"]) or "no platforms on"))
    L += ["", "Work order for this run:"] + [f"{x['order']}. {x['do']}" for x in td["steps"][:25]]
    sess = sorted([x for x in s.get("sessions") or [] if isinstance(x, dict)], key=lambda x: -logic.ts(x.get("started")))[:6]
    if sess:
        L += ["", "## Recent sessions"] + [f"- {time.strftime('%b %d %H:%M', time.localtime(logic.ts(x.get('started'))))} "
                                           f"{x.get('kind')} on {SITE_NAMES.get(x.get('site'), x.get('site'))} for {x.get('account')}, "
                                           f"{x.get('minutes') or 0} min, {len(x.get('items') or [])} items" + (f": {x['notes']}" if x.get("notes") else "") for x in sess]
    L += ["", "## Playbook", "Read these with get_playbook(id) when the task needs them:"] + [f"- {d['id']}: {d['title']}" for d in playbook()]
    return "\n".join(L).strip() + "\n"


@hub.tool("get_overview", "Read this first, in every conversation: the working rules, the brand, the styles on, the brief and the user's rules, "
          "accounts and today's state with the work order, recent sessions, and the playbook index.")
def get_overview(args):
    return overview()


# ---------- routes for the Learn pages ----------

def posted_reels():
    s = hub.store()
    posts = [p for p in s.get("posts") or [] if isinstance(p, dict)]
    by_reel = {}
    for r in rows():
        if r["reel"]:
            by_reel.setdefault(r["reel"], []).append(r)
    out = []
    for r in reels():
        ps = by_reel.get(r["id"]) or []
        if r.get("status") != "posted" and not ps:
            continue
        scores = [p["score"] for p in ps if p["score"] is not None]
        out.append({"id": r["id"], "title": r.get("title") or r.get("hook") or r["id"], "hook": r.get("hook"), "hook_style": r.get("hook_style"),
                    "style": r.get("style"), "cover": r.get("cover"), "duration": logic.reel_length(r),
                    "sites": sorted({p["site"] for p in ps if p["site"]}), "score": max(scores) if scores else None,
                    "posted_at": max([p["at"] for p in ps] or [logic.ts(r.get("updated"))])})
    out.sort(key=lambda x: -x["posted_at"])
    return out


@hub.route("GET", "/api/learn/state")
def r_state(req):
    perf = performance()
    return {"training": training(), "reels": posted_reels(), "assistant": "ask_assistant" in hub.TOOLS,
            "disagreements": perf["disagreements"], "next_hook_style": perf["next_hook_style"]}


@hub.route("GET", "/api/learn/hooks")
def r_hooks(req):
    t, pr = training(), posted_reels()
    all_reels = {r["id"]: r for r in reels()}
    perf = performance()
    styles = []
    for k, (name, desc) in HOOK_STYLES.items():
        mine = [r for r in all_reels.values() if r.get("hook_style") == k]
        stars = [t["ratings"][r["id"]]["stars"] for r in mine if r["id"] in t["ratings"] and t["ratings"][r["id"]].get("stars")]
        scores = [x["score"] for x in perf["posts"] if x["hook_style"] == k and x["score"] is not None]
        styles.append({"id": k, "name": name, "desc": desc, "reels": len(mine), "rated": len(stars),
                       "avg_stars": round(sum(stars) / len(stars), 1) if stars else None,
                       "up": sum(t["openings"].get(r["id"]) == "up" for r in mine), "down": sum(t["openings"].get(r["id"]) == "down" for r in mine),
                       "avg_score": round(sum(scores) / len(scores)) if scores else None, "posts": len(scores)})
    openings = [{"id": r["id"], "hook": r.get("hook"), "hook_style": r.get("hook_style"), "title": r.get("title"), "cover": r.get("cover"),
                 "vote": t["openings"].get(r["id"]), "posted": any(p["id"] == r["id"] for p in pr)}
                for r in sorted(all_reels.values(), key=lambda r: -logic.ts(r.get("created"))) if r.get("hook")]
    return {"styles": styles, "tests": {s: v["hook_test"] for s, v in perf["tests"].items()}, "openings": openings[:120],
            "names": SITE_NAMES}


@hub.route("GET", "/api/learn/playbook")
def r_playbook(req):
    return {"docs": playbook()}


@hub.route("GET", "/api/learn/references")
def r_refs(req):
    vids = [v for v in hub.store().get("reference_videos") or [] if isinstance(v, dict)]
    saved = peek("list_references", {})
    if isinstance(saved, dict):
        saved = saved.get("references") or saved.get("items") or []
    return {"videos": sorted(vids, key=lambda v: -logic.ts(v.get("added") or v.get("at"))), "saved": saved if isinstance(saved, list) else [],
            "tools": {n: n in hub.TOOLS for n in ("add_reference_video", "list_reference_videos", "note_reference_video", "list_references")}}


BRIEF_PROMPT = ("Rewrite the Learn brief for this workspace. First call get_overview and get_performance. Then call save_brief with "
                "under 180 plain words: what to make more of and less of (with the numbers behind it), the hook style to use next on each "
                "platform and why, where the user's ratings disagree with the numbers, and the user's newest rules. No headings, no emoji.")


@hub.route("POST", "/api/learn/update-brief")
def r_update_brief(req):
    how = ("Open AI > Connect and connect an AI app (Claude Code, Codex, Cursor...), or set a chat model on AI > Chat, "
           "then press Update brief again.")
    if "ask_assistant" not in hub.TOOLS:
        return {"started": False, "how": "No AI is connected yet. " + how}
    try:
        out = hub.call_tool("ask_assistant", {"message": BRIEF_PROMPT}, source="Learn")
    except hub.HttpError as e:
        if e.code != 409:
            raise
        return {"started": False, "how": f"{e} {how}" if "no AI" in str(e) else str(e)}
    return {"started": True, "result": out, "brief": training()["brief"]}


try:
    playbook()  # keep the store key current for modules that read it directly
except Exception:
    pass
