"""Inbox: DM lists read through the account's browser (store "inbox"), and keyword DMs (store "keyword_dms")."""
import os, re
import hub
from . import browser
from .common import SITE_NAMES, SITES, find_account, now, site_arg

DM_URL = {"instagram": "https://www.instagram.com/direct/inbox/", "x": "https://x.com/messages",
          "tiktok": "https://www.tiktok.com/messages", "facebook": "https://business.facebook.com/latest/inbox/all",
          "threads": "https://www.threads.com/activity", "pinterest": "https://www.pinterest.com/messages/",
          "youtube": "https://studio.youtube.com/channel/UC/comments/inbox"}
THREAD_HREF = {"instagram": "/direct/t/", "x": "/messages/", "tiktok": "/messages", "facebook": "/inbox",
               "threads": "/post/", "pinterest": "/messages/", "youtube": "/comments"}

THREADS_JS = """(part) => [...document.querySelectorAll('a[href], [role=listitem], [role=row], [role=button]')]
  .filter(e => { const r = e.getBoundingClientRect(); return r.width > 120 && r.height > 30 && r.height < 160 &&
                 (e.querySelector('img') || (e.getAttribute('href') || '').includes(part)); })
  .map(e => ({lines: (e.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean).slice(0, 4),
              href: e.getAttribute('href') || '', bold: [...e.querySelectorAll('span, div')].some(s => +getComputedStyle(s).fontWeight >= 600 && s.innerText && s.innerText.length > 3 && s.innerText.length < 200)}))
  .filter(t => t.lines.length >= 2).slice(0, 40)"""


@hub.tool("read_inbox", "Open the account's DMs on a site (comments inbox on YouTube) and read the threads: who, last "
          "line, unread. Saves the list for the Inbox page. Reading sends nothing.",
          {"site": {"type": "string", "enum": SITES}, "handle": {"type": "string"}}, required=["site"])
def read_inbox(a):
    site, acc = site_arg(a.get("site")), find_account(a.get("handle"))
    url = (os.environ.get("CLIPRIONE_INBOX_URL") if browser.TEST else None) or DM_URL[site]
    if site == "youtube":
        ch = ((acc.get("platforms") or {}).get("youtube") or {}).get("channel", "")
        url = f"https://studio.youtube.com/channel/{ch}/comments/inbox" if ch.startswith("UC") else "https://studio.youtube.com/"

    def go(w, acc, site):
        t = browser.tab(w, acc, site, open_=True)
        browser.spend_minutes(t, acc, site)
        t.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        browser.settle(t.page, 3000)
        raw = t.page.evaluate(THREADS_JS, THREAD_HREF[site])
        seen, threads = set(), []
        for r in raw:
            key = (r["lines"][0], r["lines"][1])
            if key in seen:
                continue
            seen.add(key)
            href = r["href"]
            if href.startswith("/"):
                href = re.match(r"https?://[^/]+", t.page.url).group(0) + href
            threads.append({"name": r["lines"][0][:80], "preview": r["lines"][1][:200], "url": href, "unread": r["bold"]})
        t.prev = None
        return {"threads": threads, "snapshot": browser.snap(t, full=True)}
    out = browser.run(site, acc["id"], go, timeout=120)
    rec = {"at": now(), "threads": out["threads"]}
    hub.store().update("inbox", lambda d: {**(d or {}), f"{acc['id']}:{site}": rec})
    unread = sum(1 for x in out["threads"] if x["unread"])
    hub.emit(f"Read {SITE_NAMES[site]} inbox for @{acc['handle']}: {len(out['threads'])} threads, {unread} unread",
             kind="grow", source="Grow")
    lines = [f"{len(out['threads'])} threads ({unread} look unread):"] + \
        [f"- {x['name']}: {x['preview']}" + (" (unread)" if x["unread"] else "") + (f" -> {x['url']}" if x["url"] else "")
         for x in out["threads"]]
    return "\n".join(lines) + "\n\nScreen:\n" + out["snapshot"]


def kw_match(entry, text):
    return re.search(r"(?<!\w)" + re.escape(entry["keyword"].lower()) + r"(?!\w)", (text or "").lower())


@hub.tool("keyword_dm", "Should this commenter get the keyword DM? Give the comment and the user; answers yes with the link "
          "and what to say, or no and why. sent=true records that the DM went out.",
          {"site": {"type": "string"}, "handle": {"type": "string"}, "user": {"type": "string"},
           "comment": {"type": "string"}, "sent": {"type": "boolean"}}, required=["site", "user"], writes=True)
def keyword_dm(a):
    site, acc = site_arg(a.get("site")), find_account(a.get("handle"))
    user = str(a.get("user") or "").strip().lstrip("@").lower()
    if not user:
        raise hub.HttpError(400, "user is the commenter's handle")
    entries = [k for k in hub.store().get("keyword_dms", []) if k["account"] == acc["id"] and k["site"] == site]
    if not entries:
        return {"send": False, "why": f"no keyword DMs set for @{acc['handle']} on {SITE_NAMES[site]}"}
    hit = next((k for k in entries if kw_match(k, a.get("comment", ""))), None) if a.get("comment") else \
        (entries[0] if len(entries) == 1 and a.get("sent") else None)
    if not hit:
        return {"send": False, "why": "the comment has none of the keywords: " + ", ".join(k["keyword"] for k in entries)}
    prev = next((s for s in hit.get("sent", []) if s["user"] == user), None)
    if a.get("sent"):
        if not prev:
            hub.store().update("keyword_dms", lambda l: [k | {"sent": k.get("sent", []) + [{"user": user, "at": now()}]}
                                                         if k["id"] == hit["id"] else k for k in l or []])
        return {"recorded": True, "keyword": hit["keyword"], "user": user}
    if prev:
        return {"send": False, "why": f"@{user} already got it", "at": prev["at"]}
    return {"send": True, "keyword": hit["keyword"], "link": hit["link"], "about": hit.get("about", ""),
            "how": "Reply in their DMs in your own words about what they asked, with the link; browser_type it with "
                   "allow_links=true, then call keyword_dm again with sent=true."}


@hub.tool("save_keyword_dm", "Add or change a keyword DM: when a comment has the keyword, the commenter gets the link by DM. "
          "Pass id to edit, delete=true to remove.",
          {"id": {"type": "string"}, "handle": {"type": "string"}, "site": {"type": "string"}, "keyword": {"type": "string"},
           "link": {"type": "string"}, "about": {"type": "string"}, "delete": {"type": "boolean"}}, writes=True)
def save_keyword_dm(a):
    if a.get("delete"):
        if not a.get("id"):
            raise hub.HttpError(400, "id is needed to delete")
        hub.store().update("keyword_dms", lambda l: [k for k in l or [] if k["id"] != a["id"]])
        return "Removed."
    cur = next((k for k in hub.store().get("keyword_dms", []) if k["id"] == a.get("id")), None) if a.get("id") else None
    if a.get("id") and not cur:
        raise hub.HttpError(404, f"no keyword DM {a['id']}")
    acc = find_account(a.get("handle") or (cur or {}).get("account"))
    site = site_arg(a.get("site") or (cur or {}).get("site"))
    kw = str(a.get("keyword") if a.get("keyword") is not None else (cur or {}).get("keyword", "")).strip()
    link = str(a.get("link") if a.get("link") is not None else (cur or {}).get("link", "")).strip()
    if not re.fullmatch(r"[\w#-]{2,30}", kw):
        raise hub.HttpError(400, "keyword is one word of 2-30 letters or digits, like GUIDE")
    if not re.match(r"https?://\S+\.\S+", link):
        raise hub.HttpError(400, "link must start with https://")
    clash = next((k for k in hub.store().get("keyword_dms", []) if k["account"] == acc["id"] and k["site"] == site
                  and k["keyword"].lower() == kw.lower() and k["id"] != a.get("id")), None)
    if clash:
        raise hub.HttpError(409, f"'{kw}' is already a keyword on {SITE_NAMES[site]} for @{acc['handle']}")
    rec = {**(cur or {"id": hub.new_id("kdm"), "sent": []}), "account": acc["id"], "site": site, "keyword": kw, "link": link,
           "about": str(a.get("about") if a.get("about") is not None else (cur or {}).get("about", ""))[:300]}
    hub.store().update("keyword_dms", lambda l: [rec if k["id"] == rec["id"] else k for k in l or []] +
                       ([] if cur else [rec]))
    return rec


@hub.route("GET", "/api/grow/inbox")
def inbox_page(req):
    accs = hub.store().get("accounts", [])
    box = hub.store().get("inbox") or {}
    return {"inbox": [{"account": a["id"], "handle": a["handle"], "site": s, "name": SITE_NAMES[s],
                       **(box.get(f"{a['id']}:{s}") or {"at": None, "threads": []})}
                      for a in accs for s in SITES if ((a.get("platforms") or {}).get(s) or {}).get("on")],
            "keyword_dms": [{**k, "handle": next((a["handle"] for a in accs if a["id"] == k["account"]), k["account"])}
                            for k in hub.store().get("keyword_dms", [])]}


@hub.route("POST", "/api/grow/keyword-dms")
def keyword_save_route(req):
    return save_keyword_dm(req.body)
