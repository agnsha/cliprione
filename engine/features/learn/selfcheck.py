"""Self-check for Learn: the score, the hook-style rotation, get_today's order, and the tools end to end on a temp folder.
    python engine/features/learn/selfcheck.py"""
import os, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["CLIPRIONE_DATA"] = tempfile.mkdtemp(prefix="cl-learn-check-")  # never the real data folder
sys.path.insert(0, HERE)
import logic  # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


# ---------- score ----------
hit = {"at": 0, "views": 28000, "reach": 17000, "likes": 900, "comments": 60, "shares": 150, "saves": 120, "follows": 70, "avg_watch": 24, "stayed": 79.1}
flop = {"at": 0, "views": 1100, "reach": 900, "likes": 20, "comments": 1, "shares": 1, "saves": 2, "follows": 0, "avg_watch": 12, "stayed": 0.55}
s_hit, parts = logic.score_read(hit, 30)
s_flop, _ = logic.score_read(flop, 30)
check(s_hit > 70 and s_flop < 40, f"a 79%-stayed hit scores high ({s_hit}) and a 55% flop low ({s_flop})")
check(set(parts) == set(logic.SCORE_PARTS), "every part counts when every number is there")
check(sum(p["weight"] for p in logic.SCORE_PARTS.values()) == 100, "weights add up to 100")
ig = {k: v for k, v in hit.items() if k != "stayed"}
s_ig, p_ig = logic.score_read(ig, 30)
check("stayed" not in p_ig and abs(s_ig - s_hit) <= 10, f"a missing skip rate is left out, not scored as zero ({s_ig})")
check(logic.score_read({"views": 0, "reach": 0}, 30)[0] is None, "nothing reached anyone: no score")
check(logic.score_read(None, 30)[0] is None, "no read: no score")
check(logic.frac("79%") == 0.79 and logic.frac(0.5) == 0.5 and logic.seconds("0:24") == 24, "readers accept 79, 0.79, '79%' and '0:24'")
check(logic.length_band(17) == "15-25 s" and logic.length_band(65) == "60 s+", "length bands")

# ---------- hook rotation ----------
def row(style, score, at):
    return {"hook_style": style, "score": score, "at": at, "reel": f"r{at}", "title": "", "stayed": None}

seq, rows = [], []
for i in range(30):
    t = logic.hook_test(rows)
    if t["running"] and rows and t["next"] == rows[-1]["hook_style"]:
        check(False, f"post {i} repeats {t['next']}")
    seq.append(t["next"])
    rows.append(row(t["next"], 80 if t["next"] == "test" else 50, i))
check(all(a != b for a, b in zip(seq[:24], seq[1:24])), "never the same style twice in a row while the test runs")
check(set(seq[:8]) == set(logic.HOOK_ORDER), "the first 8 posts try all 8 styles")
done = logic.hook_test(rows)
check(not done["running"] and done["next"] == "test", f"after 3 scored posts each the test ends and the best ('test') is next: {done['why']}")
check(logic.hook_test([])["next"] == "outcome", "an empty platform starts with the first style")

# unscored posts still count as tried, so the rotation moves on, but they do not end the test
r2 = [row(s, None, i) for i, s in enumerate(logic.HOOK_ORDER * 3)]
check(logic.hook_test(r2)["running"], "posts without numbers do not end the test")

# ---------- disagreements ----------
rows3 = [{"reel": "a", "score": 25, "stayed": 0.5, "title": "A"}, {"reel": "b", "score": 70, "stayed": 0.75, "title": "B"}]
dis = logic.disagreements(rows3, {"a": {"stars": 5}, "b": {"stars": 1}}, {"a": "up", "b": "down"})
check(len(dis) == 4, f"loved-but-flopped, hated-but-held and both opening mismatches are called out ({len(dis)})")

# ---------- get_today order ----------
now = time.mktime((2026, 12, 1, 14, 0, 0, 0, 0, -1))
day = 86400
acc = lambda i, st, **pl: {"id": i, "handle": i, "status": st, "limits": {s: {"posts": 2, "likes": 40, "comments": 10, "follows": 10, "minutes": 30} for s in pl},
                           "platforms": {s: {"on": True, "signed_in": v} for s, v in pl.items()}}
d = {"accounts": [acc("a1", "active", instagram=True, youtube=True, tiktok=False), acc("a2", "paused", instagram=True), acc("a3", "watch", x=True)],
     "counts_today": {"a1": {"instagram": {"posts": 2, "likes": 40}, "youtube": {"posts": 0, "likes": 5}}},
     "posts": [{"id": "p1", "account": "a1", "site": "youtube", "reel": "r1", "at": now - 2 * day},
               {"id": "p2", "account": "a1", "site": "instagram", "reel": "r1", "at": now - 3600}],
     "metrics": {}, "reels": [{"id": "r1", "account": "a1", "status": "posted", "video": "x.mp4"},
                              {"id": "r2", "account": "a1", "status": "rendered", "video": "y.mp4"}],
     "sessions": [], "approvals": [{"status": "waiting"}], "settings": {"gap_minutes": {"youtube": 120}},
     "tier": "high", "times": None, "warmup": {}, "hook_next": {"youtube": "myth"}}
plan = logic.plan_today(d, now)
stages = [s["stage"] for s in plan["steps"]]
order = ["blocker", "metrics", "inbox", "post", "engage", "make", "wrap_up"]
check(stages == sorted(stages, key=order.index), f"steps run blockers > metrics > inbox > post > engage > make > wrap up: {stages}")
check([s["order"] for s in plan["steps"]] == list(range(1, len(stages) + 1)), "steps are numbered in order")
txt = " | ".join(s["do"] for s in plan["steps"])
check("paused" in txt and "TikTok for @a1 is signed out" in txt and "approval" in txt, "paused account, signed-out platform and approvals are blockers")
check(not any(s["stage"] == "post" and s.get("account") == "a2" for s in plan["steps"]), "a paused account gets no work")
check(any(s["stage"] == "metrics" and s.get("posts") == ["p1"] for s in plan["steps"]), "a 2-day-old post without a read is due; a 1-hour-old one is not")
posts = [s for s in plan["steps"] if s["stage"] == "post"]
check(len(posts) == 1 and posts[0]["site"] == "youtube" and posts[0]["hook_style"] == "myth" and posts[0]["reels"] == ["r2"],
      "only YouTube still needs posts; it gets the ready reel and its next hook style")
a1 = next(a for a in plan["accounts"] if a["id"] == "a1")
ig = next(p for p in a1["platforms"] if p["site"] == "instagram")
check(ig["left"]["likes"] == 0 and ig["posts"]["done"] == 2, "what is left = limit minus today's counts")
a3 = next(a for a in plan["accounts"] if a["id"] == "a3")
check(set(a3["platforms"][0]["left"]) == {"minutes"} and a3["platforms"][0]["posts"]["target"] == 0, "a watch-only account only gets minutes")
low = logic.plan_today({**d, "tier": "low"}, now)
yt_hi = next(p for p in a1["platforms"] if p["site"] == "youtube")["this_run"]
yt_lo = next(p for p in next(a for a in low["accounts"] if a["id"] == "a1")["platforms"] if p["site"] == "youtube")["this_run"]
check(yt_lo["minutes"] <= yt_hi["minutes"] and low["per_run"]["platforms"] < plan["per_run"]["platforms"], "a lower tier means a smaller run")
check(logic.runs_left("medium", ["09:00", "15:00", "21:00"], now) == 3, "runs left counts this run plus later autopilot times")

# ---------- the tools, end to end on the temp folder ----------
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import hub  # noqa: E402
import features.learn as L  # noqa: E402
s = hub.store()
s.set("reels", [{"id": "reel_1", "title": "Same crash", "hook": "SAME CRASH, 13 YEARS APART", "hook_style": "number", "status": "posted", "duration": 30, "video": "v.mp4"}])
s.set("posts", [{"id": "post_1", "reel": "reel_1", "account": "a1", "site": "youtube", "at": int(time.time()) - 2 * day}])
s.set("metrics", {"post_1": [{"at": int(time.time()) - day, **{k: v for k, v in hit.items() if k != "at"}}]})
hub.call_tool("record_votes", {"ratings": {"reel_1": {"stars": 2, "note": "meh"}}, "openings": {"reel_1": "down"}, "topics": [{"text": "GTA 6 details", "dir": "more"}]})
hub.call_tool("save_playbook_note", {"text": "Open on a face", "kind": "rule"})
hub.call_tool("save_playbook_note", {"text": "my notes", "kind": "doc", "title": "Mine"})
hub.call_tool("add_learning", {"text": "Splits hold 79% on YouTube", "platform": "youtube"})
hub.call_tool("save_feedback", {"text": "the music is too loud"})
perf = hub.call_tool("get_performance", {})
check(perf["posts"][0]["score"] > 70 and perf["next_hook_style"]["youtube"] != "number", "get_performance scores the post and rotates off the style just used")
check(len(perf["disagreements"]) == 2, "a 2-star, thumbs-down reel that held 79% is called out twice")
check(perf["newer_than_brief"]["feedback"] and perf["newer_than_brief"]["learnings"], "with no brief yet, everything counts as newer")
hub.call_tool("save_brief", {"text": "Make more same-action splits; next on YouTube: " + perf["next_hook_style"]["youtube"]})
perf2 = hub.call_tool("get_performance", {})
check(not perf2["newer_than_brief"]["feedback"], "after save_brief, older feedback is no longer 'newer'")
pb = hub.call_tool("get_playbook", {})
check(any(x["mine"] for x in pb["docs"]) and sum(not x["mine"] for x in pb["docs"]) >= 7, "playbook has the built-in docs (mine=false) and the user's own")
try:
    hub.call_tool("delete_playbook_note", {"id": "pb_02-hooks"})
    check(False, "built-in docs cannot be deleted")
except hub.HttpError:
    check(True, "built-in docs cannot be deleted")
ov = hub.call_tool("get_overview", {})
check("Working rules" in ov and "Open on a face" in ov and "Make more same-action splits" in ov, "get_overview carries the rules, the user's rules and the brief")
try:
    hub.call_tool("record_votes", {"ratings": {"reel_x": 9}})
    check(False, "bad votes are refused")
except hub.HttpError as e:
    check("no reel" in str(e), f"bad votes are refused with a reason: {e}")

print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED'}")
sys.exit(1 if fails else 0)
