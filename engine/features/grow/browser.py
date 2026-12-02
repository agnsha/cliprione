"""Cliprione's own Chrome windows, one profile per account, and the browser_* tools the AI drives them with.
Playwright's sync API only works on the thread that started it, so each profile lives in its own worker thread and
every call is a command put on that thread's queue."""
import concurrent.futures, os, queue, random, re, threading, time
from urllib.parse import unquote, urlparse
import hub
from . import guard, sessions
from .common import SITE_NAMES, SITES, allow, bump, find_account, site_arg

SNAP_JS = open(os.path.join(os.path.dirname(__file__), "snapshot.js"), encoding="utf-8").read()
TEST = os.environ.get("CLIPRIONE_TEST") == "1"  # lets tests use local pages and a headless window
HEADLESS = os.environ.get("CLIPRIONE_HEADLESS") == "1"

HOME = {"instagram": "https://www.instagram.com/", "youtube": "https://www.youtube.com/", "tiktok": "https://www.tiktok.com/",
        "x": "https://x.com/home", "facebook": "https://www.facebook.com/", "threads": "https://www.threads.com/",
        "pinterest": "https://www.pinterest.com/"}
DOMAINS = {"instagram": ["instagram.com"], "youtube": ["youtube.com", "youtu.be", "google.com"],
           "tiktok": ["tiktok.com"], "x": ["x.com", "twitter.com"], "facebook": ["facebook.com", "fb.com", "meta.com"],
           "threads": ["threads.com", "threads.net"], "pinterest": ["pinterest.com", "pin.it"]}

# What a signed-in page has and a signed-out page has, per site. Read only: nothing is clicked.
SIGNED_IN_JS = {
    "instagram": ("svg[aria-label='Home'], a[href='/direct/inbox/'], svg[aria-label='New post']",
                  "input[name='username'], a[href*='/accounts/login']"),
    "youtube": ("#avatar-btn, button[aria-label*='Account menu'], ytd-topbar-menu-button-renderer img#img",
                "a[href*='accounts.google.com/ServiceLogin'], ytd-button-renderer a[href*='ServiceLogin']"),
    "tiktok": ("[data-e2e='profile-icon'], a[data-e2e='nav-profile'], [data-e2e='upload-icon']",
               "[data-e2e='top-login-button'], #header-login-button"),
    "x": ("[data-testid='SideNav_AccountSwitcher_Button'], [data-testid='AppTabBar_Home_Link']",
          "[data-testid='loginButton'], a[href='/login'], input[autocomplete='username']"),
    "facebook": ("[aria-label='Your profile'], [aria-label='Account controls and settings'], [aria-label='Account']",
                 "input[name='email'][type='text'], input[name='pass']"),
    "threads": ("svg[aria-label='Create'], [aria-label='Create'], svg[aria-label='Profile']",
                "a[href*='/login'], input[autocomplete='username']"),
    "pinterest": ("[data-test-id='header-profile'], [data-test-id='HeaderAccountsOptionsButton']",
                  "[data-test-id='simple-login-button'], [data-test-id='login-button'], input#email"),
}


class Worker:
    def __init__(self, key, path, proxy):
        self.key, self.path, self.proxy = key, path, proxy
        self.q, self.ctx, self.dead = queue.Queue(), None, False
        self.tabs = {}  # (account id, site) -> Tab; touched only on this worker's thread
        threading.Thread(target=self._run, daemon=True, name=f"browser-{key[1]}").start()

    def _run(self):
        from playwright.sync_api import sync_playwright
        try:
            with sync_playwright() as p:
                opts = dict(channel="chrome", headless=HEADLESS, viewport=None, args=["--start-maximized"])
                if HEADLESS:
                    opts["viewport"] = {"width": 1280, "height": 900}
                if self.proxy:
                    opts["proxy"] = self.proxy
                os.makedirs(self.path, exist_ok=True)
                self.ctx = p.chromium.launch_persistent_context(self.path, **opts)
                self.ctx.on("close", lambda *_: setattr(self, "dead", True))
                while True:
                    fn, fut = self.q.get()
                    if fn is None:
                        break
                    if self.dead:
                        fut.set_exception(hub.HttpError(410, "the Chrome window was closed: call browser_open again"))
                        continue
                    try:
                        fut.set_result(fn(self))
                    except Exception as e:
                        fut.set_exception(e)
                try:
                    self.ctx.close()
                except Exception:
                    pass
        except Exception as e:
            self.dead = True
            self.error = str(e)
            while not self.q.empty():
                fn, fut = self.q.get()
                if fut:
                    fut.set_exception(hub.HttpError(500, f"Chrome did not start: {e}. Is Google Chrome installed? "
                                                         "Close any window already using this profile."))
        finally:
            self.dead = True

    def call(self, fn, timeout=180):
        fut = concurrent.futures.Future()
        self.q.put((fn, fut))
        try:
            return fut.result(timeout)
        except concurrent.futures.TimeoutError:
            raise hub.HttpError(504, f"the browser did not answer in {timeout} s; take a browser_screenshot to see it")


class Tab:
    def __init__(self, page, acc, site):
        self.page, self.acc_id, self.site = page, acc["id"], site
        self.prev = None          # {doc, lines} of the last snapshot, for the "same page" diff
        self.typed = {}           # field number -> text typed there, for the approval of the click that sends it
        self.last = time.time()   # for minutes


WORKERS, _lock = {}, threading.Lock()
LAST = {}  # site -> account id last used there, so a call may leave the handle out


def profile_dir(acc):
    ws = next((w for w in hub.GLOBAL.get("workspaces", []) if w.get("id") == hub.workspace_id()), {})
    name = hub.slug(acc.get("browser_profile") or ws.get("browser_profile") or acc.get("handle") or acc["id"])
    return os.path.join(hub.DATA, "browsers", hub.workspace_id(), name)


def proxy_for(acc):
    """The account's proxy, else its workspace's. A proxy is an id from Settings > Proxies or a URL."""
    ws = next((w for w in hub.GLOBAL.get("workspaces", []) if w.get("id") == hub.workspace_id()), {})
    val = acc.get("proxy") or ws.get("proxy")
    if not val:
        return None
    from features.system.workspace import proxy_url  # adds the DPAPI-stored login back
    url = next((proxy_url(p) for p in hub.GLOBAL.get("proxies", []) if p.get("id") == val), val)
    u = urlparse(url if "://" in url else "http://" + url)
    if not u.hostname:
        raise hub.HttpError(400, f"proxy '{val}' is not a URL like http://user:pass@host:port; fix it on the Accounts page")
    out = {"server": f"{u.scheme}://{u.hostname}:{u.port or 80}"}
    if u.username:
        out |= {"username": unquote(u.username), "password": unquote(u.password or "")}
    return out


def worker(acc):
    key = (hub.workspace_id(), hub.slug(acc.get("browser_profile") or acc.get("handle") or acc["id"]))
    with _lock:
        w = WORKERS.get(key)
        if not w or w.dead:
            w = WORKERS[key] = Worker(key, profile_dir(acc), proxy_for(acc))
    return w


def on_site(site, url):
    host = (urlparse(url).hostname or "").lower()
    if TEST and host in ("127.0.0.1", "localhost"):
        return True
    return any(host == d or host.endswith("." + d) for d in DOMAINS[site])


def tab(w, acc, site, open_=False):
    t = w.tabs.get((acc["id"], site))
    if t and t.page.is_closed():
        t = w.tabs.pop((acc["id"], site))
        t = None
    if not t:
        if not open_:
            raise hub.HttpError(400, f"{SITE_NAMES[site]} is not open for @{acc['handle']}: call browser_open first")
        blank = [p for p in w.ctx.pages if p.url in ("about:blank", "") and p not in [x.page for x in w.tabs.values()]]
        t = w.tabs[(acc["id"], site)] = Tab(blank[0] if blank else w.ctx.new_page(), acc, site)
    return t


def resolve(site, handle):
    site = site_arg(site)
    acc = find_account(handle) if handle else (find_account(LAST[site]) if site in LAST else find_account(None))
    LAST[site] = acc["id"]
    return site, acc


def spend_minutes(t, acc, site, extra=0.0):
    """Time in the window counts toward the day's minutes; gaps over 2 minutes between calls count as 2."""
    gap = min(time.time() - t.last, 120) + extra
    t.last = time.time()
    allow(acc, site, "minutes", gap / 60)
    bump(acc["id"], site, "minutes", gap / 60)


def snap(t, full=False):
    """Numbered lines; when the page is the same as the last read and full is false, only what changed."""
    page = t.page
    try:
        r = page.evaluate(SNAP_JS)
    except Exception:
        page.wait_for_timeout(1200)  # mid-navigation: read once more
        r = page.evaluate(SNAP_JS)
    cur = dict(r["lines"])
    head = f"{SITE_NAMES[t.site]} · {r['title'][:80]} · {r['url'][:160]} · {r['scroll']}" + (" · dialog open" if r["dialog"] else "")
    prev, t.prev = t.prev, {"doc": r["doc"], "lines": cur}
    if not full and prev and prev["doc"] == r["doc"]:
        new = [line for k, line in r["lines"] if prev["lines"].get(k) != line]
        gone = [k for k in prev["lines"] if k not in cur]
        if not new and not gone:
            return f"Same page, nothing changed on screen. {head}"
        nums = [k[1:] for k in gone if k.startswith("#")]
        out = [f"Same page, {len(new)} new or changed, {len(gone)} gone. {head}"] + ["+ " + l for l in new]
        if nums:
            out.append("gone from screen: " + ", ".join(f"[{n}]" for n in nums))
        if len(gone) > len(nums):
            out.append(f"{len(gone) - len(nums)} text lines gone")
        return "\n".join(out)
    return "\n".join([head] + [line for _, line in r["lines"]] + ([] if r["lines"] else ["(nothing readable on screen yet: browser_wait 2, then snapshot)"]))


INFO_JS = """(n) => {
  const cl = window.__cl, el = cl && cl.byNo.get(n)?.deref();
  if (!el || !el.isConnected) return null;
  const box = el.closest('form, [role=dialog], article, li, section') || el.parentElement;
  const fields = [...(box?.querySelectorAll('textarea, [contenteditable=true], [contenteditable=""], input[type=text], [role=textbox]') || [])];
  const fv = fields[0] ? (fields[0].isContentEditable ? fields[0].innerText : fields[0].value || '') : '';
  const form_text = fields.map(f => (cl.label(f) || '') + ' ' + (f.isContentEditable ? f.innerText : f.value || '')).join(' | ').slice(0, 600);
  const dlg = el.closest('[role=dialog], dialog');
  return {role: cl.role(el), label: cl.label(el), text: (el.innerText || '').slice(0, 120), pressed: el.getAttribute('aria-pressed'),
          form_text, field_value: fv, dialog_text: dlg ? dlg.innerText.slice(0, 600) : '', type: el.type || '', tag: el.tagName,
          value: el.isContentEditable ? el.innerText : (el.value || ''), password: el.type === 'password'};
}"""

FOCUS_JS = """() => { let a = document.activeElement; while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
  if (!a || a === document.body) return null; const cl = window.__cl; let no = cl && cl.ids.get(a);
  return {no: no || 0, label: cl ? cl.label(a) : (a.getAttribute('aria-label') || a.placeholder || ''),
          value: a.isContentEditable ? a.innerText : (a.value || ''), password: a.type === 'password'}; }"""


def element(t, n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise hub.HttpError(400, "number must be a line number from browser_snapshot, like 7")
    info = t.page.evaluate(INFO_JS, n)
    h = t.page.evaluate_handle("(n) => window.__cl?.byNo.get(n)?.deref() || null", n).as_element() if info else None
    if not info or not h:
        raise hub.HttpError(404, f"[{n}] is not on this page any more (it changed or navigated): take a new browser_snapshot")
    return info, h


def settle(page, ms=900):
    try:
        page.wait_for_load_state("domcontentloaded", timeout=8000)
    except Exception:
        pass
    page.wait_for_timeout(ms)


def run(site, handle, fn, timeout=180):
    site, acc = resolve(site, handle)
    return worker(acc).call(lambda w: fn(w, acc, site), timeout)


# ---------- tools ----------

S = {"type": "string"}
SITE = {"type": "string", "enum": SITES, "description": "the platform this call is on"}
HANDLE = {"type": "string", "description": "the account (handle or id); may be left out when that site was used last"}


@hub.tool("browser_open", "Open a platform in the account's own Chrome window (its signed-in profile) and read the screen. "
          "url must be on that site; leave it out for the home feed.", {"site": SITE, "handle": HANDLE, "url": S},
          required=["site"])
def browser_open(a):
    def go(w, acc, site):
        url = a.get("url") or HOME[site]
        if not on_site(site, url):
            raise hub.HttpError(400, f"{url} is not on {SITE_NAMES[site]}: name the site that page belongs to")
        t = tab(w, acc, site, open_=True)
        spend_minutes(t, acc, site)
        t.page.bring_to_front()
        t.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        settle(t.page, 1800)
        t.prev, t.typed = None, {}
        sessions.touch(acc, site, t.page.url, t.page.title())
        return snap(t, full=True)
    return run(a.get("site"), a.get("handle"), go)


@hub.tool("browser_snapshot", "Read what is on screen as numbered lines: text, and every button, link and field with a "
          "number that keeps meaning the same element while the page stays. On the same page it lists only what changed "
          "unless full=true.", {"site": SITE, "handle": HANDLE, "full": {"type": "boolean"}}, required=["site"])
def browser_snapshot(a):
    return run(a.get("site"), a.get("handle"), lambda w, acc, site: snap(tab(w, acc, site), bool(a.get("full"))))


@hub.tool("browser_click", "Click a numbered element. Likes, saves, follows, comments, messages, posts, unfollows and reposts "
          "are recognised from the button and page, counted and refused past today's number; with Ask before posting on "
          "they wait for approval; deletes, blocks, reports and settings changes always wait.",
          {"site": SITE, "handle": HANDLE, "number": {"type": "integer"}, "approval": S, "allow_links": {"type": "boolean"}},
          required=["site", "number"],
          writes=True)
def browser_click(a):
    def go(w, acc, site):
        t = tab(w, acc, site)
        spend_minutes(t, acc, site)
        info, h = element(t, a.get("number"))
        kind = guard.classify(info, t.page.url, site)
        text = next(iter(t.typed.values()), "") if kind in ("comment", "message") else ""
        if kind in ("comment", "message"):
            text = text or (info.get("field_value") or "").strip()
            if text:
                guard.check_text(text, kind, acc["id"], site, guard.thread_key(t.page.url), bool(a.get("allow_links")))
        warn, _ = guard.gate(kind, site, acc, text, t.page.url, a.get("approval")) if kind else ("", None)
        h.scroll_into_view_if_needed(timeout=5000)
        t.page.wait_for_timeout(random.randint(250, 700))
        h.click(timeout=10000)
        guard.count(kind, site, acc) if kind else None
        if kind in ("comment", "message") and text:
            guard.remember_text(text, kind, acc["id"], site, guard.thread_key(t.page.url))
            t.typed = {}
        if kind:
            sessions.touch(acc, site, t.page.url, t.page.title(), action=kind)
            hub.emit(f"{kind} on {SITE_NAMES[site]} for @{acc['handle']}", kind="grow", source="Grow")
        settle(t.page, 1200)
        done = f"Clicked [{a['number']}] {info['role']} \"{info['label'][:60]}\"" + (f": counted as a {kind}." if kind else ".")
        return "\n".join(x for x in [done, warn, snap(t)] if x)
    return run(a.get("site"), a.get("handle"), go)


@hub.tool("browser_type", "Type into a numbered field. Comments and messages are checked before anything is typed (no links "
          "unless allow_links, nothing sent before, replies per thread, length). submit=true presses Enter, which sends "
          "comments and messages (counted like a click). Never for passwords or codes: sign-ins are the user's.",
          {"site": SITE, "handle": HANDLE, "number": {"type": "integer"}, "text": S, "clear": {"type": "boolean"},
           "submit": {"type": "boolean"}, "allow_links": {"type": "boolean"}, "approval": S},
          required=["site", "number", "text"], writes=True)
def browser_type(a):
    def go(w, acc, site):
        t = tab(w, acc, site)
        spend_minutes(t, acc, site)
        info, h = element(t, a.get("number"))
        if info["role"] not in ("field",) and info["tag"] not in ("INPUT", "TEXTAREA"):
            raise hub.HttpError(400, f"[{a['number']}] is a {info['role']}, not a field: type into a field line")
        kind = "login" if info.get("password") else guard.classify_field(info["label"], t.page.url)
        if kind == "login":
            raise hub.HttpError(403, "That is a sign-in field. Sign-ins, passwords and codes are the user's: tell the user "
                                     f"to sign in to {SITE_NAMES[site]} in the Cliprione Chrome window.")
        text = str(a.get("text") or "")
        if kind in ("comment", "message"):
            text = guard.check_text(text, kind, acc["id"], site, guard.thread_key(t.page.url), bool(a.get("allow_links")))
        elif kind == "caption":
            text = guard.check_text(text, "caption", acc["id"], site, allow_links=bool(a.get("allow_links")))
        warn = ""
        sending = a.get("submit") and kind in ("comment", "message")
        if sending:
            warn, _ = guard.gate(kind, site, acc, text, t.page.url, a.get("approval"))
        h.scroll_into_view_if_needed(timeout=5000)
        h.click(timeout=10000)
        if a.get("clear"):
            t.page.keyboard.press("Control+A")
            t.page.keyboard.press("Backspace")
        t.page.keyboard.type(text, delay=random.randint(18, 45))
        t.typed = {int(a["number"]): text} if kind in ("comment", "message") else t.typed
        if a.get("submit"):
            t.page.wait_for_timeout(random.randint(300, 800))
            t.page.keyboard.press("Enter")
            if sending:
                guard.count(kind, site, acc)
                guard.remember_text(text, kind, acc["id"], site, guard.thread_key(t.page.url))
                sessions.touch(acc, site, t.page.url, t.page.title(), action=kind)
                hub.emit(f"{kind} on {SITE_NAMES[site]} for @{acc['handle']}", kind="grow", source="Grow")
                t.typed = {}
        settle(t.page, 900)
        done = f"Typed {len(text)} characters into [{a['number']}]" + (" and pressed Enter" if a.get("submit") else "") + \
            (f": sent as a {kind}." if sending else ".")
        return "\n".join(x for x in [done, warn, snap(t)] if x)
    return run(a.get("site"), a.get("handle"), go)


@hub.tool("browser_press", "Press a key (Enter, Escape, Tab, ArrowDown, PageDown, Space...). Enter in a comment or message "
          "box sends it and is checked and counted.", {"site": SITE, "handle": HANDLE, "key": S, "approval": S,
                                                     "allow_links": {"type": "boolean"}},
          required=["site", "key"], writes=True)
def browser_press(a):
    key = str(a.get("key") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9+]{1,30}", key):
        raise hub.HttpError(400, "key must be a key name like Enter, Escape, ArrowDown or Control+A")

    def go(w, acc, site):
        t = tab(w, acc, site)
        spend_minutes(t, acc, site)
        kind, text = None, ""
        if key.lower() == "enter":
            f = t.page.evaluate(FOCUS_JS)
            if f and f.get("password"):
                raise hub.HttpError(403, "Focus is on a sign-in field: sign-ins are the user's.")
            kind = guard.classify_field(f["label"], t.page.url) if f else None
            kind = kind if kind in ("comment", "message") and (f.get("value") or "").strip() else None
            if kind:
                text = f["value"].strip()
                guard.check_text(text, kind, acc["id"], site, guard.thread_key(t.page.url), bool(a.get("allow_links")))
        warn = guard.gate(kind, site, acc, text, t.page.url, a.get("approval"))[0] if kind else ""
        t.page.keyboard.press(key)
        if kind:
            guard.count(kind, site, acc)
            guard.remember_text(text, kind, acc["id"], site, guard.thread_key(t.page.url))
            sessions.touch(acc, site, t.page.url, t.page.title(), action=kind)
        settle(t.page, 700)
        return "\n".join(x for x in [f"Pressed {key}" + (f": sent as a {kind}." if kind else "."), warn, snap(t)] if x)
    return run(a.get("site"), a.get("handle"), go)


@hub.tool("browser_scroll", "Scroll the page by screens (down by default) and read what came into view.",
          {"site": SITE, "handle": HANDLE, "direction": {"type": "string", "enum": ["down", "up"]},
           "screens": {"type": "number"}}, required=["site"])
def browser_scroll(a):
    screens = max(0.2, min(float(a.get("screens") or 1), 5))

    def go(w, acc, site):
        t = tab(w, acc, site)
        spend_minutes(t, acc, site)
        sign = -1 if a.get("direction") == "up" else 1
        h = t.page.evaluate("innerHeight")
        for _ in range(int(screens * 4)):
            t.page.mouse.wheel(0, sign * h * 0.2)
            t.page.wait_for_timeout(random.randint(60, 160))
        t.page.wait_for_timeout(700)
        return snap(t)
    return run(a.get("site"), a.get("handle"), go)


@hub.tool("browser_wait", "Wait on the page (1-120 seconds), for example to watch a video. 3 seconds or more is logged "
          "as a watched item in the session. Returns what changed.",
          {"site": SITE, "handle": HANDLE, "seconds": {"type": "number"}}, required=["site", "seconds"])
def browser_wait(a):
    try:
        secs = max(0.5, min(float(a.get("seconds")), 120))
    except (TypeError, ValueError):
        raise hub.HttpError(400, "seconds must be a number from 1 to 120")

    def go(w, acc, site):
        t = tab(w, acc, site)
        spend_minutes(t, acc, site)
        t.page.wait_for_timeout(int(secs * 1000))
        spend_minutes(t, acc, site)
        if secs >= 3:
            sessions.touch(acc, site, t.page.url, t.page.title(), watched=secs)
        return snap(t)
    return run(a.get("site"), a.get("handle"), go, timeout=secs + 60)


@hub.tool("browser_back", "Go back one page.", {"site": SITE, "handle": HANDLE}, required=["site"])
def browser_back(a):
    def go(w, acc, site):
        t = tab(w, acc, site)
        spend_minutes(t, acc, site)
        t.page.go_back(wait_until="domcontentloaded", timeout=30000)
        settle(t.page, 1200)
        return snap(t, full=True)
    return run(a.get("site"), a.get("handle"), go)


@hub.tool("browser_close", "Close that site's tab; all=true closes the account's whole Chrome window.",
          {"site": SITE, "handle": HANDLE, "all": {"type": "boolean"}}, required=["site"])
def browser_close(a):
    site, acc = resolve(a.get("site"), a.get("handle"))
    w = worker(acc)
    if a.get("all"):
        with _lock:
            WORKERS.pop(w.key, None)
        w.q.put((None, None))
        return f"Closed the Chrome window of @{acc['handle']}."

    def go(w, acc, site):
        t = w.tabs.pop((acc["id"], site), None)
        if t and not t.page.is_closed():
            spend_minutes(t, acc, site)
            if len(w.ctx.pages) > 1:
                t.page.close()
            else:
                t.page.goto("about:blank")
        return f"Closed {SITE_NAMES[site]} for @{acc['handle']}."
    return w.call(lambda w: go(w, acc, site))


@hub.tool("browser_screenshot", "Save a picture of the site's tab and return the file path.", {"site": SITE, "handle": HANDLE},
          required=["site"])
def browser_screenshot(a):
    def go(w, acc, site):
        t = tab(w, acc, site)
        d = os.path.join(hub.DATA, "browsers", "shots")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f"{site}-{acc['handle']}-{time.strftime('%Y%m%d-%H%M%S')}.png")
        t.page.screenshot(path=p)
        return {"path": p, "url": t.page.url}
    return run(a.get("site"), a.get("handle"), go)


# ---------- signed-in check ----------

def read_signed_in(page, site):
    yes, no = SIGNED_IN_JS[site]
    for _ in range(8):
        r = page.evaluate("([y, n]) => document.querySelector(y) ? 'yes' : (document.querySelector(n) || "
                          "location.pathname.match(/login|signin|ServiceLogin|i\\/flow/i) ? 'no' : '')", [yes, no])
        if r:
            return r == "yes"
        page.wait_for_timeout(1000)
    return None


def check_signed_in(acc, sites):
    """Open each platform in the account's window and read whether it is signed in. No clicks."""
    def go(w):
        out = {}
        for site in sites:
            t = tab(w, acc, site, open_=True)
            try:
                url = os.environ.get("CLIPRIONE_SIGNIN_URL") if TEST and os.environ.get("CLIPRIONE_SIGNIN_URL") else HOME[site]
                t.page.goto(url, wait_until="domcontentloaded", timeout=45000)
                settle(t.page, 1500)
                out[site] = read_signed_in(t.page, site)
            except Exception as e:
                out[site] = None
                hub.emit(f"Could not read the {SITE_NAMES[site]} sign-in for @{acc['handle']}: {str(e)[:80]}", kind="warn",
                         source="Grow")
            t.prev = None
        return out
    return worker(acc).call(go, timeout=90 * len(sites) + 30)
