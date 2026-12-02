"""What stands between the AI and the platforms: outgoing text checks, the approvals queue, and the classifier that
says which click is a like, follow, save, comment, message, post, unfollow, repost (counted) or a delete, block,
report or settings change (always asks)."""
import difflib, re, time
import hub
from .common import SITE_NAMES, allow, bump, gap_check, now, settings

COUNTED = {"like": "likes", "save": "saves", "follow": "follows", "comment": "comments", "message": "messages",
           "post": "posts", "unfollow": "unfollows", "repost": "reposts"}
ASK_WHEN_ON = {"post", "comment", "message", "unfollow", "repost"}
ALWAYS_ASK = {"delete", "block", "report", "settings"}

URL_RX = re.compile(r"(https?://|www\.)\S+|\b[\w-]+\.(com|net|org|io|gg|ly|me|co|tv|app|link|xyz|shop|store|bio)\b(/\S*)?", re.I)
PITCH = ["link in bio", "check my", "check out my", "follow me", "follow back", "follow for follow", "f4f", "sub4sub",
         "dm me", "dm for", "promo", "discount", "coupon", "giveaway", "free followers", "buy now", "use code",
         "visit my", "my page", "my channel", "click the link", "make money", "passive income", "guaranteed"]
MAX_LEN = {"comment": 300, "message": 1000}


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", t.lower())).strip()


def check_text(text, kind, acc_id, site, thread="", allow_links=False):
    """Raise with what to change, or return the cleaned text. kind: comment / message / caption."""
    t = (text or "").strip()
    if not t:
        raise hub.HttpError(400, "Refused: the text is empty. Write what to send.")
    if not allow_links and URL_RX.search(t):
        raise hub.HttpError(400, f"Refused: the text has a link ({URL_RX.search(t).group(0)}). Remove it, or pass "
                                 "allow_links=true only when the user asked for this link to go out.")
    if kind == "caption":
        return t
    low = t.lower()
    pitch = next((p for p in PITCH if p in low), None)
    if pitch:
        raise hub.HttpError(400, f"Refused: '{pitch}' reads as a pitch. Say something about what you just watched instead.")
    if len(t) < 2 or len(t) > MAX_LEN.get(kind, 1000):
        raise hub.HttpError(400, f"Refused: {len(t)} characters. Keep a {kind} between 2 and {MAX_LEN.get(kind, 1000)}.")
    if len(re.findall(r"[A-Z]", t)) > 12 and t.upper() == t:
        raise hub.HttpError(400, "Refused: all capitals reads as shouting. Write it in normal case.")
    sent = hub.store().get("sent_texts", [])
    n = norm(t)
    for s in sent[-200:]:
        if s["norm"] == n or (len(n) > 20 and difflib.SequenceMatcher(None, s["norm"], n).ratio() > 0.9):
            raise hub.HttpError(400, f"Refused: this was already sent ({s['site']}, {time.strftime('%b %d', time.localtime(s['at']))}"
                                     f": \"{s['text'][:60]}\"). Write something new and specific to this post.")
    if thread:
        cap = int(settings().get("per_thread") or 2)
        mine = sum(1 for s in sent if s["account"] == acc_id and s["site"] == site and s["thread"] == thread)
        if mine >= cap:
            raise hub.HttpError(400, f"Refused: already {mine} replies in this thread (cap {cap}, Settings > replies per "
                                     "thread). Leave this thread and move on.")
    return t


def remember_text(text, kind, acc_id, site, thread):
    rec = {"text": text, "norm": norm(text), "kind": kind, "account": acc_id, "site": site, "thread": thread, "at": now()}
    hub.store().update("sent_texts", lambda s: ((s or []) + [rec])[-1000:])


# ---------- approvals ----------

def ask(kind, site, acc, text="", url="", action=None):
    """Put an action in the approvals list (or reuse the same waiting one). Returns the approval."""
    def f(lst):
        lst = lst or []
        for a in lst:
            if a["status"] == "waiting" and a["kind"] == kind and a["site"] == site and a["account"] == acc["id"] \
                    and a.get("text", "") == text and a.get("action") == action:
                return lst
        lst.append({"id": hub.new_id("apv"), "kind": kind, "site": site, "account": acc["id"], "handle": acc["handle"],
                    "text": text, "url": url, "action": action, "created": now(), "status": "waiting", "used": False})
        return lst[-300:]
    lst = hub.store().update("approvals", f)
    a = next(a for a in reversed(lst) if a["kind"] == kind and a["site"] == site and a["account"] == acc["id"]
             and a.get("text", "") == text and a["status"] == "waiting")
    hub.emit(f"Waiting for you: {kind} on {SITE_NAMES[site]} for @{acc['handle']}", kind="approval", source="Grow",
             approval=a["id"])
    return a


def ticket(kind, site, acc, text="", approval=None):
    """An approved, unused approval matching this action, marked used; None when there is none."""
    hit = []

    def f(lst):
        for a in lst or []:
            if a["status"] == "approved" and not a.get("used") and a["kind"] == kind and a["site"] == site \
                    and a["account"] == acc["id"] and (approval in (None, a["id"])) \
                    and (kind not in ("comment", "message") or norm(a.get("text", "")) == norm(text)) \
                    and now() - a.get("decided", a["created"]) < 86400 and not hit:
                a["used"] = True
                hit.append(a)
        return lst or []
    hub.store().update("approvals", f)
    return hit[0] if hit else None


def waiting_msg(a):
    return (f"Waiting for the user's approval ({a['id']}): {a['kind']} on {SITE_NAMES[a['site']]}. Nothing was sent. "
            f"Once it shows approved in list_approvals, do the same action again (it goes through then); "
            f"meanwhile carry on with other work.")


def gate(kind, site, acc, text="", url="", approval=None, action=None):
    """Before an action leaves: gap, limits, then approvals (so an approval is never spent on a refused action).
    Returns (warning, approval or None); raises when it is refused or must wait. Counting happens after it worked."""
    if kind == "post":
        gap_check(acc, site)
    warn = allow(acc, site, COUNTED[kind]) if kind in COUNTED else ""
    used = None
    if kind in ALWAYS_ASK or (kind in ASK_WHEN_ON and settings()["ask_before_posting"]):
        used = ticket(kind, site, acc, text, approval)
        if not used:
            raise hub.HttpError(409, waiting_msg(ask(kind, site, acc, text, url, action)))
    return warn, used


def count(kind, site, acc):
    if kind in COUNTED:
        bump(acc["id"], site, COUNTED[kind])


# ---------- the classifier ----------

def classify(el, url, site):
    """el: {role, label, text, pressed, form_text, dialog_text, field}. Returns a kind or None.
    Undo labels (Unlike, Liked, Following, Saved) are not counted: they take nothing new."""
    label = (el.get("label") or el.get("text") or "").strip().lower()
    label = re.sub(r"\s+", " ", label)[:120]
    ctx = (el.get("form_text") or "").lower()
    dlg = (el.get("dialog_text") or "").lower()
    u = (url or "").lower()
    pressed = el.get("pressed") in ("true", True)
    first = label.split(" ")[0] if label else ""
    if re.search(r"/(settings|accounts/edit|account/|privacy|edit_profile|preferences)", u) and \
            re.match(r"(save|submit|done|update|confirm|apply|change)", label):
        return "settings"
    if re.match(r"(delete|remove post|remove video|delete post|delete video)\b", label) and "draft" not in label:
        return "delete"
    if re.match(r"(block|report|restrict)\b", label):
        return "block" if first == "block" or first == "restrict" else "report"
    if re.match(r"(unfollow|unsubscribe)\b", label):
        return "unfollow"
    if re.match(r"(follow|follow back|subscribe)\b", label) and not re.match(r"(following|followers|subscribed|subscriptions)", label):
        return "follow"
    if re.match(r"(repost|retweet)\b", label) and "undo" not in label and not pressed:
        return "repost"
    if (re.match(r"like\b", label) or re.search(r"\blike this", label) or label in ("heart", "love", "react")) \
            and not pressed and "unlike" not in label:
        return "like"
    if re.search(r"\b\d[\d.,km]* likes?\b.*\blike$", label) and not pressed:  # X: "12 Likes. Like"
        return "like"
    if re.match(r"(save|bookmark|add to saved|add to bookmarks)\b", label) and not pressed and "draft" not in label \
            and not re.match(r"save (changes|profile|settings)", label):
        return "save"
    is_dm = bool(re.search(r"/(direct|messages|messaging|inbox|chat|i/chat|t/)", u)) or "message" in ctx
    if label in ("send", "send message") and is_dm:
        return "message"
    composing = bool(re.search(r"(write a caption|create new|new reel|new post|upload|details|what's new|start a thread|"
                               r"what is happening|what's happening|add a title|tell everyone)", dlg + " " + ctx)) or \
        bool(re.search(r"/(compose|upload|create|pin-creation|tiktokstudio/upload|reels_composer|composer)", u))
    if label in ("share", "publish", "post", "post all", "share now", "schedule", "pin it") and composing:
        return "post"
    if label in ("post", "reply", "comment", "send", "respond") and \
            re.search(r"(comment|reply|add a|respond)", ctx + " " + dlg):
        return "comment"
    if label in ("post", "reply") and site in ("x", "threads"):
        return "post"
    return None


def classify_field(field_label, url):
    """What text typed into this field becomes: comment, message, caption, search, login (never typed) or None."""
    l, u = (field_label or "").lower(), (url or "").lower()
    if re.search(r"password|passcode|verification|security code|one-time|2fa|\bcode\b", l):
        return "login"
    if re.search(r"/(login|signin|accounts/login|i/flow/login|ServiceLogin)", url or "", re.I) and \
            re.search(r"(user|email|phone|login|e-mail)", l):
        return "login"
    if re.search(r"search", l):
        return "search"
    if re.search(r"(message|chat)", l) and re.search(r"/(direct|messages|messaging|inbox|chat|t/)", u):
        return "message"
    if re.search(r"(comment|reply|add a reply|post your reply|respond)", l):
        return "comment"
    if re.search(r"(caption|description|title|what's new|what is happening|start a thread|tell your viewers|"
                 r"tell everyone|say something|write something|add a detailed)", l):
        return "caption"
    return None


def thread_key(url):
    return re.sub(r"[?#].*$", "", (url or "")).rstrip("/").lower()

