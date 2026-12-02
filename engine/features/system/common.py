"""Small helpers the system modules share: time parsing that accepts every shape the other modules write."""
import time
from datetime import datetime

import hub

SITES = ("instagram", "youtube", "tiktok", "x", "facebook", "threads", "pinterest")
SITE_NAMES = {"instagram": "Instagram", "youtube": "YouTube", "tiktok": "TikTok", "x": "X", "facebook": "Facebook",
              "threads": "Threads", "pinterest": "Pinterest"}


def ts(v):
    """A unix time from an int/float, a numeric string, or "YYYY-MM-DD[ T]HH:MM[:SS][Z]"; None when unreadable."""
    if isinstance(v, (int, float)):
        return float(v / 1000 if v > 1e12 else v)
    if not isinstance(v, str) or not v.strip():
        return None
    s = v.strip()
    try:
        return float(s)
    except ValueError:
        pass
    s = s.replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            d = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s[:16] if fmt.endswith("%M") else s[:10], fmt)
            return d.timestamp()
        except ValueError:
            continue
    return None


def day_start(t=None):
    """Local midnight of the day containing t (default now)."""
    lt = time.localtime(t or time.time())
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))


def is_today(v):
    t = ts(v)
    return t is not None and day_start() <= t < day_start() + 86400


def text(v, field, limit=200, required=False):
    """A trimmed string argument, or a 400 that says which field is wrong."""
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise hub.HttpError(400, f"{field} must be text")
    v = v.strip()
    if required and not v:
        raise hub.HttpError(400, f"{field} is empty; type one in")
    if len(v) > limit:
        raise hub.HttpError(400, f"{field} is too long (most {limit} characters)")
    return v


def text_list(v, field, limit=40):
    """A list of short strings, from a list or from text with one item per line or comma."""
    if v is None:
        return []
    if isinstance(v, str):
        v = [x for line in v.splitlines() for x in (line.split(",") if field in ("topics", "links") else [line])]
    if not isinstance(v, list):
        raise hub.HttpError(400, f"{field} must be a list")
    out = [text(x, field, 300) for x in v if isinstance(x, str)]
    return [x for x in out if x][:limit]
