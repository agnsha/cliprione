"""Usage: what the AI used so far (by day) and what the autopilot plan will cost at API prices."""
import collections

import hub
from . import autopilot, state


def estimate_run(model, platforms, minutes, token_saver, short=False):
    """A rough agent-run model. Every turn re-reads the whole conversation, mostly from the prompt cache, so cost grows
    with the square of the turns: fewer, shorter platform sessions save more than a cheaper model alone."""
    turns = (6 + platforms * minutes * 1.2) if not short else 6 + 20 * 1.2
    base, grow = 25000, (900 if token_saver else 1500)  # system prompt + tool list; what each turn adds
    out_per = {"claude-haiku-5-5": 300, "claude-sonnet-5-5": 400, "claude-opus-5-5": 450, "claude-fable-5-2": 500}.get(model, 400)
    read = turns * base + grow * turns * (turns - 1) / 2
    written = base + turns * grow
    tin, tout = turns * 300, turns * out_per
    return {"turns": round(turns), "tokens_in": int(tin), "tokens_out": int(tout), "read": int(read), "written": int(written),
            "cost": state.cost(model, tin, tout, read, written)}


def plan_estimate(ap):
    per_model = {}
    for mid in state.MODELS:
        run = estimate_run(mid, ap["platforms_per_run"], ap["minutes_per_platform"], ap["token_saver"])
        short = estimate_run(mid, 1, 20, ap["token_saver"], short=True)
        day = run["cost"] * ap["runs_per_day"] + short["cost"] * ap["extra_runs"]
        per_model[mid] = {"run": run, "short": short["cost"], "day": round(day, 2), "month": round(day * 30, 2)}
    return per_model


def by_day(records):
    days = collections.OrderedDict()
    for r in sorted(records, key=lambda r: r["at"]):
        d = days.setdefault(r["day"], {"day": r["day"], "runs": 0, "tokens_in": 0, "tokens_out": 0, "read": 0,
                                       "written": 0, "cost": 0.0, "minutes": 0.0})
        d["runs"] += 1
        for k in ("tokens_in", "tokens_out", "read", "written", "minutes"):
            d[k] += r.get(k) or 0
        d["cost"] = round(d["cost"] + (r.get("cost") or 0), 4)
    return list(days.values())[::-1]


def measured(records, model):
    runs = [r for r in records if r["kind"] == "autopilot" and r.get("model") == model and r.get("cost") is not None]
    return {"runs": len(runs), "avg": round(sum(r["cost"] for r in runs) / len(runs), 4)} if runs else None


def tips(ap, est):
    t = []
    if not ap["token_saver"]:
        t.append("Switch on token saver: each turn carries less, about a third less per run.")
    if ap["model"] in ("claude-opus-5-5", "claude-fable-5-2"):
        t.append("Sonnet 5.5 does posting and replies well at about half the Opus price.")
    if ap["minutes_per_platform"] > 15:
        t.append("Shorter sessions cost less than the minutes suggest: a run's cost grows faster than its length.")
    if ap["extra_runs"]:
        t.append(f"{ap['extra_runs']} short run(s) a day add about {money(est[ap['model']]['short'] * ap['extra_runs'])} a day.")
    t += ["Put the runs where the day's posting gaps are, so each run has work to do.",
          "With a Claude subscription the CLI's runs come out of your plan; these prices are what the same work costs on the API."]
    return t


def money(x):
    return f"${x:,.2f}"


@hub.route("GET", "/api/ai/usage")
def r_usage(req):
    a = state.ai()
    ap, recs = a["autopilot"], a.get("usage") or []
    est = plan_estimate(ap)
    return {"settings": {k: ap[k] for k in ("tier", "runs_per_day", "extra_runs", "platforms_per_run",
                                              "minutes_per_platform", "model", "token_saver", "app")},
            "tiers": state.TIERS, "models": state.MODELS, "estimate": est, "measured": measured(recs, ap["model"]),
            "days": by_day(recs)[:60], "recent": recs[-30:][::-1], "tips": tips(ap, est),
            "total": round(sum(r.get("cost") or 0 for r in recs), 2), "platforms": state.PLATFORMS}


@hub.route("POST", "/api/ai/usage")
def r_save(req):
    keys = ("tier", "runs_per_day", "extra_runs", "platforms_per_run", "minutes_per_platform", "model", "token_saver")
    return autopilot.save({k: v for k, v in req.body.items() if k in keys})
