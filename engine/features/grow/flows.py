"""Posting flows per platform, run inside the account's Chrome window (on its worker thread).
Platforms change their pages; when a step times out, the error names the step so the selector there can be updated.
Every flow takes dry_run: it does everything up to the final Publish/Share/Post click and stops there."""
import os, re
from . import browser

TEST_BASE = os.environ.get("CLIPRIONE_FLOW_BASE") if browser.TEST else None  # tests: local fake uploader pages

UPLOAD = {"instagram": "https://www.instagram.com/", "youtube": "https://studio.youtube.com/",
          "tiktok": "https://www.tiktok.com/tiktokstudio/upload", "x": "https://x.com/compose/post",
          "facebook": "https://business.facebook.com/latest/reels_composer", "threads": "https://www.threads.com/",
          "pinterest": "https://www.pinterest.com/pin-creation-tool/"}

REMAINING = {
    "instagram": "Pick crop Original (9:16), Next, cover (optional), Next, write the caption, then Share (counted as a post).",
    "youtube": "Title (with #shorts), description, 'No, it's not made for kids', Next three times, Public, wait for "
               "'Checks complete', then Publish (counted as a post).",
    "tiktok": "Write the caption, wait until the upload finishes and Post is enabled, then Post (counted as a post).",
    "x": "Write the text, wait for the upload, then Post (counted as a post).",
    "facebook": "Write the description, Next until Share, then Share (counted as a post). Pick the Page at the top if asked.",
    "threads": "Write the text, then Post (counted as a post).",
    "pinterest": "Title, description, link, pick the board, then Publish (counted as a post).",
}


class DryRun(Exception):
    pass


class Step(Exception):
    pass


def url_for(site):
    return f"{TEST_BASE.rstrip('/')}/{site}.html" if TEST_BASE else UPLOAD[site]


def step(what, fn):
    try:
        return fn()
    except (DryRun, Step):
        raise
    except Exception as e:
        raise Step(f"{what} failed ({type(e).__name__}: {str(e).splitlines()[0][:120]}). The page may have changed or the "
                   "account is signed out: take a browser_screenshot to see it.")


def final(page, loc, job, what):
    """The one click that publishes. dry_run stops right here, with the button found and enabled."""
    step(f"finding {what}", lambda: loc.wait_for(state="visible", timeout=60000))
    if job.get("dry_run"):
        raise DryRun(f"Dry run: everything up to {what} worked; stopped before clicking it.")
    loc.click()


def try_(fn):
    try:
        fn()
        return True
    except Exception:
        return False


def type_into(page, loc, text, clear=True):
    loc.click()
    if clear:
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
    page.keyboard.insert_text(text)


# ---------- openers: get to the uploader and put the files in ----------

def open_instagram(page, files, kind):
    page.goto(url_for("instagram"), wait_until="domcontentloaded")
    step("Instagram sign-in", lambda: page.locator("svg[aria-label='Home'], svg[aria-label='New post']").first.wait_for(timeout=30000))
    step("New post", lambda: page.get_by_role("link", name=re.compile("New post|Create")).first.click(timeout=15000))
    try_(lambda: page.get_by_role("link", name="Post", exact=True).click(timeout=4000))  # newer menu: Post / Live / Ad
    dlg = page.locator("div[role='dialog']")
    step("choosing the files", lambda: dlg.locator("input[type='file']").first.set_input_files(files, timeout=20000))
    if kind == "video":
        try_(lambda: page.get_by_role("button", name="OK").click(timeout=6000))  # "video posts are now shared as reels"


def open_youtube(page, files, kind):
    page.goto(url_for("youtube"), wait_until="domcontentloaded")
    step("YouTube Studio Create", lambda: page.locator("#create-icon").click(timeout=30000))
    step("Upload videos", lambda: page.locator("#text-item-0").click(timeout=10000))
    step("choosing the video", lambda: page.locator("input[type='file']").first.set_input_files(files[0], timeout=20000))


def open_tiktok(page, files, kind):
    page.goto(url_for("tiktok"), wait_until="domcontentloaded")
    step("choosing the files", lambda: page.locator("input[type='file']").first.set_input_files(files, timeout=30000))


def open_x(page, files, kind):
    page.goto(url_for("x"), wait_until="domcontentloaded")
    step("X composer", lambda: page.locator("[data-testid='tweetTextarea_0']").first.wait_for(timeout=30000))
    if files:
        step("choosing the files", lambda: page.locator("input[data-testid='fileInput']").first.set_input_files(files[:4], timeout=15000))


def open_facebook(page, files, kind):
    page.goto(url_for("facebook"), wait_until="domcontentloaded")
    step("choosing the video", lambda: page.locator("input[type='file']").first.set_input_files(files[0], timeout=45000))


def open_threads(page, files, kind):
    page.goto(url_for("threads"), wait_until="domcontentloaded")
    step("Threads Create", lambda: page.locator("[aria-label='Create'], svg[aria-label='Create']").first.click(timeout=30000))
    dlg = page.locator("div[role='dialog']").first
    step("Threads composer", lambda: dlg.locator("[contenteditable='true']").first.wait_for(timeout=15000))
    if files:
        step("choosing the files", lambda: dlg.locator("input[type='file']").first.set_input_files(files[:10], timeout=15000))


def open_pinterest(page, files, kind):
    page.goto(url_for("pinterest"), wait_until="domcontentloaded")
    step("choosing the file", lambda: page.locator("input[type='file']").first.set_input_files(files[0], timeout=45000))


OPEN = {"instagram": open_instagram, "youtube": open_youtube, "tiktok": open_tiktok, "x": open_x,
        "facebook": open_facebook, "threads": open_threads, "pinterest": open_pinterest}


# ---------- the rest of each flow ----------

def instagram(page, job):
    dlg = page.locator("div[role='dialog']")
    if job["kind"] == "video":
        step("crop", lambda: page.get_by_role("button", name="Select crop").first.click(timeout=60000))
        try_(lambda: page.get_by_role("button", name="Original").first.click(timeout=5000))
    step("Next", lambda: page.get_by_role("button", name="Next").first.click(timeout=30000))
    if job.get("cover"):  # nice to have; never stop a post for it
        try_(lambda: dlg.locator("input[type='file'][accept*='image']").first.set_input_files(job["cover"], timeout=8000))
        page.wait_for_timeout(2000)
    step("Next", lambda: page.get_by_role("button", name="Next").first.click(timeout=30000))
    box = page.get_by_role("textbox", name=re.compile("caption", re.I))
    step("caption", lambda: box.click(timeout=20000))
    page.keyboard.insert_text(job["caption"][:2200])
    if job.get("trial"):
        sw = dlg.get_by_role("switch", name=re.compile("trial", re.I)).or_(dlg.get_by_role("checkbox", name=re.compile("trial", re.I)))
        if not try_(lambda: sw.first.click(timeout=8000)):
            raise Step("This account's uploader has no Trial reel switch (Instagram offers it to some accounts only). "
                       "Post it as a normal reel or skip.")
    final(page, dlg.get_by_role("button", name="Share", exact=True).first, job, "Share")
    step("sharing", lambda: page.get_by_text(re.compile("has been shared|Reel shared|post shared", re.I)).first.wait_for(timeout=240000))
    me = job.get("me")
    if me:
        page.goto(f"https://www.instagram.com/{me}/{'reels/' if job['kind'] == 'video' else ''}")
        href = step("finding the new post", lambda: page.locator("a[href*='/reel/'], a[href*='/p/']").first.get_attribute("href", timeout=30000))
        return "https://www.instagram.com" + re.sub(r"^https://www\.instagram\.com", "", href)
    return None


def youtube(page, job):
    t = page.locator("#title-textarea #textbox")
    step("title", lambda: t.wait_for(timeout=90000))
    title = (job.get("title") or job["caption"]).strip()
    if "#shorts" not in title.lower():
        title = title[:91] + " #shorts"
    type_into(page, t, title[:100])
    type_into(page, page.locator("#description-textarea #textbox"), job["caption"][:5000], clear=False)
    if job.get("cover"):
        try_(lambda: page.locator("input#file-loader").set_input_files(job["cover"], timeout=5000))
    step("not made for kids", lambda: page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").click(timeout=20000))
    for _ in range(3):
        step("Next", lambda: page.locator("#next-button").click(timeout=20000))
        page.wait_for_timeout(800)
    step("Public", lambda: page.locator("tp-yt-paper-radio-button[name='PUBLIC']").click(timeout=20000))
    url = step("reading the Short's link", lambda: page.locator("a[href*='youtu.be/'], a[href*='/shorts/']").first
               .get_attribute("href", timeout=60000))
    # YouTube's copyright check: going out before it ends gets Shorts limited
    step("waiting for checks", lambda: page.get_by_text(re.compile("Checks complete|No issues found", re.I)).first.wait_for(timeout=900000))
    final(page, page.locator("#done-button"), job, "Publish")
    step("publishing", lambda: page.get_by_text(re.compile("published|Video published", re.I)).first.wait_for(timeout=120000))
    return url


def tiktok(page, job):
    box = page.locator("div[contenteditable='true']").first
    step("caption", lambda: box.wait_for(timeout=120000))
    type_into(page, box, job["caption"][:2200])
    post = page.locator("button[data-e2e='post_video_button']")
    step("upload", lambda: page.wait_for_function(  # Post stays disabled until the upload is done
        "b => b && !b.disabled && b.getAttribute('aria-disabled') !== 'true'",
        arg=post.element_handle(timeout=30000), timeout=600000))
    final(page, post, job, "Post")
    step("posting", lambda: page.wait_for_url(re.compile(r"tiktokstudio/content"), timeout=180000))
    href = step("finding the new video", lambda: page.locator("a[href*='/video/']").first.get_attribute("href", timeout=60000))
    return href if href.startswith("http") else "https://www.tiktok.com" + href


def x(page, job):
    box = page.locator("[data-testid='tweetTextarea_0']").first
    type_into(page, box, job["caption"][:280])
    btn = page.locator("[data-testid='tweetButton']").first
    step("upload", lambda: page.wait_for_function(
        "b => b && !b.disabled && b.getAttribute('aria-disabled') !== 'true'", arg=btn.element_handle(timeout=20000), timeout=600000))
    final(page, btn, job, "Post")
    link = page.locator("[data-testid='toast'] a[href*='/status/']").first
    href = step("finding the new post", lambda: link.get_attribute("href", timeout=60000))
    return href if href.startswith("http") else "https://x.com" + href


def facebook(page, job):
    box = page.locator("[contenteditable='true'][role='textbox']").first
    step("description", lambda: box.wait_for(timeout=120000))
    type_into(page, box, job["caption"][:2200])
    for _ in range(3):
        if not try_(lambda: page.get_by_role("button", name="Next", exact=True).first.click(timeout=8000)):
            break
        page.wait_for_timeout(1200)
    final(page, page.get_by_role("button", name="Share", exact=True).first, job, "Share")
    step("sharing", lambda: page.get_by_text(re.compile("reel (is|has been) (shared|published)|being processed|Published", re.I))
         .first.wait_for(timeout=300000))
    page.goto("https://business.facebook.com/latest/posts/published_posts")
    href = step("finding the new reel", lambda: page.locator("a[href*='/reel/'], a[href*='/videos/']").first.get_attribute("href", timeout=60000))
    return href


def threads(page, job):
    dlg = page.locator("div[role='dialog']").first
    type_into(page, dlg.locator("[contenteditable='true']").first, job["caption"][:500])
    btn = dlg.get_by_role("button", name="Post", exact=True).last
    step("upload", lambda: page.wait_for_function(
        "b => b && b.getAttribute('aria-disabled') !== 'true' && !b.disabled", arg=btn.element_handle(timeout=20000), timeout=300000))
    final(page, btn, job, "Post")
    link = page.locator("a[href*='/post/']").first
    href = step("finding the new post", lambda: (page.get_by_text(re.compile("^Posted$|^View$")).first.wait_for(timeout=120000),
                                                 link.get_attribute("href", timeout=30000))[1])
    return href if href.startswith("http") else "https://www.threads.com" + href


def pinterest(page, job):
    title = page.locator("#storyboard-selector-title, input[placeholder*='title' i]").first
    step("title", lambda: title.wait_for(timeout=120000))
    type_into(page, title, (job.get("title") or job["caption"])[:100])
    desc = page.locator("[contenteditable='true'], textarea[placeholder*='description' i]").first
    try_(lambda: type_into(page, desc, job["caption"][:500]))
    if job.get("link"):
        step("link", lambda: type_into(page, page.locator("#WebsiteField, input[placeholder*='link' i]").first, job["link"]))
    board = job.get("board")
    if not board:
        raise Step("Name the Pinterest board (board) or set one on the account.")
    step("board list", lambda: page.locator("[data-test-id='board-dropdown-select-button']").first.click(timeout=20000))
    step("board search", lambda: type_into(page, page.locator("#pickerSearchField, input[placeholder*='Search' i]").first, board))
    step(f"board '{board}'", lambda: page.get_by_text(board, exact=True).first.click(timeout=15000))
    final(page, page.get_by_role("button", name="Publish", exact=True).first, job, "Publish")
    href = step("finding the new Pin", lambda: page.locator("a[href*='/pin/']").first.get_attribute("href", timeout=180000))
    return href if href.startswith("http") else "https://www.pinterest.com" + href


FLOW = {"instagram": instagram, "youtube": youtube, "tiktok": tiktok, "x": x, "facebook": facebook,
        "threads": threads, "pinterest": pinterest}
CAN = {"instagram": {"video", "image", "slides"}, "youtube": {"video"}, "tiktok": {"video", "slides"},
       "x": {"video", "image", "slides", "text"}, "facebook": {"video"}, "threads": {"video", "image", "slides", "text"},
       "pinterest": {"video", "image"}}


def run(page, site, job):
    """Returns the new post's URL (None when the platform gave none). Raises DryRun or Step."""
    OPEN[site](page, job["files"], job["kind"])
    return FLOW[site](page, job)
