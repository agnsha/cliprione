"""Autopilot: runs an AI app headless 2-4 times a day (each start a random 0-29 min after its time), plus short runs,
stops each after 90 min, and keeps a report per run (posted, done, needs you, steps, tokens, cost)."""
import datetime, random, re, time

import hub
from . import cli, state

RUN = {"proc": None, "stop": False, "started": None, "kind": None, "workspace": None}
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
SHORT_MIN = 30


def prompt(ap, kind="main", note="", workspace=None):
    brand = (hub.store(workspace).get("brand") or {}).get("name") or "this workspace"
    lines = [f"You are Cliprione's autopilot for {brand}. Work only through the cliprione tools.",
             "1. Call get_overview first and follow its rules for the whole run.",
             "2. Call get_today and work through it in its order."]
    if kind == "short":
        lines.append(f"This is a short run (about {SHORT_MIN - 10} minutes): inbox, replies and the first THIS RUN goal only.")
    else:
        lines.append(f"This run: up to {ap['platforms_per_run']} platforms, about {ap['minutes_per_platform']} minutes on each. "
                     "Stop when that time is used.")
    if ap["token_saver"]:
        lines.append("Token saver is on: few tool calls, read each screen once, short notes, no long explanations.")
    lines.append("Never sign in, solve security checks or change limits. If something needs the user, note it and move on.")
    if note:
        lines.append("Note from the user for this run: " + note.strip())
    if ap.get("instructions"):
        lines.append("Standing instructions from the user: " + ap["instructions"].strip())
    lines += ["End your last message with exactly this block, one line per item:", "REPORT",
              "POSTED: site, account, what was posted (or POSTED: none)", "DONE: what you did",
              "NEEDS YOU: what the user must do (or NEEDS YOU: none)"]
    return "\n".join(lines)


def parse_report(text):
    out = {"posted": [], "done": [], "needs_you": []}
    at = (text or "").rfind("REPORT")
    for line in (text or "")[at if at >= 0 else 0:].splitlines():
        m = re.match(r"^\W*(POSTED|DONE|NEEDS YOU)\s*:\s*(.+)$", line.strip(), re.I)
        if m and m.group(2).strip().lower().rstrip(".") not in ("none", "nothing", "-", "n/a"):
            out[m.group(1).lower().replace(" ", "_")].append(m.group(2).strip())
    return out


# ---------- the day's plan ----------

def _at(day, hhmm):
    h, m = map(int, hhmm.split(":"))
    return int(datetime.datetime.combine(day, datetime.time(h, m)).timestamp())


def plan_key(ap):
    return f"{ap['runs_per_day']}|{','.join(ap['times'])}|{ap['extra_runs']}"


def build_plan(ap, day=None, catch_up=False):
    """Fresh random starts for one day. Rebuilt after a settings change: runs already in the past are skipped then;
    on a new day a run missed by up to an hour still starts (the PC was asleep)."""
    day = day or datetime.date.today()
    times = sorted(ap["times"][:ap["runs_per_day"]])
    base = [(t, _at(day, t), "main") for t in times]
    # short runs sit halfway between main runs; more than the gaps go 90 min after the last one
    gaps = [(a[1] + b[1]) // 2 for a, b in zip(base, base[1:])]
    last = base[-1][1] if base else _at(day, "12:00")
    gaps += [last + 5400 * k for k in range(1, 4)]
    extra = [(time.strftime("%H:%M", time.localtime(g)), g, "short") for g in gaps[:ap["extra_runs"]]]
    now, slots = time.time(), []
    for t, at, kind in sorted(base + extra, key=lambda x: x[1]):
        at += random.randint(0, 29) * 60 + random.randint(0, 59)
        late = now - at > (3600 if catch_up else 0)
        slots.append({"time": t, "at": at, "kind": kind, "status": "skipped" if late else "planned"})
    return {"day": day.isoformat(), "key": plan_key(ap), "slots": slots}


def ensure_plan():
    ap = state.ai()["autopilot"]
    p = ap.get("plan") or {}
    if p.get("day") != hub.today() or p.get("key") != plan_key(ap):
        p = build_plan(ap, catch_up=p.get("day") != hub.today())
        state.update(lambda a: a["autopilot"].__setitem__("plan", p))
    return p


def set_slot(i, status):
    def go(a):
        a["autopilot"]["plan"]["slots"][i]["status"] = status
    state.update(go)


def next_run():
    ap = state.ai()["autopilot"]
    if not ap["on"]:
        return None
    for s in ensure_plan()["slots"]:
        if s["status"] == "planned":
            return {"at": s["at"], "kind": s["kind"], "time": s["time"], "exact": True}
    times = sorted(ap["times"][:ap["runs_per_day"]])
    if times:  # tomorrow's start is picked tomorrow; show its earliest moment
        return {"at": _at(datetime.date.today() + datetime.timedelta(days=1), times[0]), "kind": "main",
                "time": times[0], "exact": False}
    return None


@hub.every(30, "autopilot")
def tick():
    a = state.ai()
    if not a["autopilot"]["on"] or a["access"] is False:
        return
    now = time.time()
    for i, s in enumerate(ensure_plan()["slots"]):
        if s["status"] != "planned" or s["at"] > now:
            continue
        if now - s["at"] > 7200:  # the app was closed through it
            set_slot(i, "skipped")
            continue
        if start(s["kind"], source="schedule")["started"]:
            set_slot(i, "started")
        return


# ---------- one run ----------

def start(kind="main", note="", source="you"):
    a = state.ai()
    if a["access"] is False:
        raise hub.HttpError(409, "AI access is off. Switch it on in AI > Connect first.")
    if RUN["proc"] is not None or (hub.JOBS.get("ai") or {}).get("name"):
        return {"started": False, "reason": "A run is already going. Wait for it or stop it on the Autopilot page."}
    ap = a["autopilot"]
    cli.build(ap["app"], "check", "Autopilot")  # fails now, not in the background, when the app is missing
    ok = hub.start_job(f"Autopilot {kind} run", run_all, kind, note, source, lane="ai")
    return {"started": ok, "reason": None if ok else "The AI lane is busy. Try again in a minute."}


def run_all(kind, note, source):
    """Every workspace in turn when multi run is on, else the open one."""
    ws = [w["id"] for w in hub.GLOBAL.get("workspaces", [])] if hub.GLOBAL.get("multi_run") else []
    first = hub.workspace_id()
    try:
        for wid in ws or [first]:
            if RUN["stop"]:
                break
            if wid != hub.workspace_id():
                hub.GLOBAL.update("active", lambda _: wid)  # the tools the CLI calls act on the active workspace
            run_one(kind, note, source)
    finally:
        if hub.workspace_id() != first:
            hub.GLOBAL.update("active", lambda _: first)
        RUN.update(proc=None, stop=False, started=None, kind=None, workspace=None)


def _ts(v):
    if isinstance(v, (int, float)):
        return v
    try:
        return datetime.datetime.fromisoformat(str(v)).timestamp()
    except ValueError:
        return 0


def run_one(kind, note, source, prompt_text=None):
    ap, wid = state.ai()["autopilot"], hub.workspace_id()
    text = prompt_text or prompt(ap, kind, note, wid)
    model = ap["model"] if ap["app"] == "claude" else None
    spec = cli.build(ap["app"], text, "Autopilot", model=model, token_saver=ap["token_saver"])
    limit = (SHORT_MIN if kind == "short" else ap.get("stop_minutes") or 90) * 60
    t0 = time.time()
    ev0 = max([e["id"] for e in hub.events_since(0)] or [0])
    RUN.update(stop=False, started=int(t0), kind=kind, workspace=wid)
    hub.job_log(f"Autopilot {kind} run started with {cli.APP_NAME[ap['app']]} ({source})", "ai")
    out, err, stopped, secs = cli.execute(spec, limit, lambda: RUN["stop"], lambda p: RUN.update(proc=p))
    RUN["proc"] = None
    r = cli.parse(ap["app"], out, spec["last"])
    rep = parse_report(r["text"])
    steps = [{"at": e["at"], "tool": e["tool"], "text": e["text"][:160], "error": e["kind"] == "error"}
             for e in hub.events_since(ev0) if e.get("tool") and e.get("source") == "Autopilot"]
    posts = [p for p in hub.store(wid).get("posts", []) if _ts(p.get("at")) >= t0 - 5]
    posted = [f"{p.get('site')}, {p.get('account')}, {p.get('url') or p.get('caption', '')[:60]}" for p in posts] or rep["posted"]
    model = r["model"] or model
    cost = r["cost"] if r["cost"] is not None else state.cost(model, r["tin"], r["tout"], r["read"], r["written"])
    failed = not r["text"] and not stopped
    report = {"id": hub.new_id("run"), "at": int(t0), "ended": int(time.time()), "minutes": round(secs / 60, 1),
              "kind": kind, "source": source, "workspace": wid, "app": ap["app"], "model": model,
              "status": "stopped" if stopped else "failed" if failed or r["error"] else "ok", "stopped": stopped,
              "error": (r["error"] or (err.strip()[-400:] if failed else None)), "posted": posted, "done": rep["done"],
              "needs_you": rep["needs_you"], "steps": steps, "tokens_in": r["tin"], "tokens_out": r["tout"],
              "read": r["read"], "written": r["written"], "turns": r["turns"] or len(steps), "cost": cost,
              "cli_cost": r["cli_cost"], "text": r["text"][-4000:], "prompt": text}
    state.update(lambda a: a["autopilot"].__setitem__("reports", (a["autopilot"].get("reports") or [])[-59:] + [report]))
    state.record_usage("autopilot", ap["app"], model, r["tin"], r["tout"], r["read"], r["written"], report["turns"],
                       secs / 60, r["cli_cost"], wid)
    what = f"{len(posted)} posted, {len(rep['needs_you'])} need you" + (f", {stopped}" if stopped else "")
    hub.emit(f"Autopilot run {report['status']}: {what}", kind="error" if report["status"] == "failed" else "ai",
             source="Autopilot", report=report["id"])
    return report


# ---------- tools and routes ----------

def status():
    a = state.ai()
    ap = a["autopilot"]
    reps = ap.get("reports") or []
    last = reps[-1] if reps else None
    nr = next_run()
    return {"on": ap["on"], "access": a["access"] is not False, "app": ap["app"], "app_name": cli.APP_NAME.get(ap["app"]),
            "next_run_at": nr and nr["at"], "next_run_exact": nr and nr["exact"], "next_run_kind": nr and nr["kind"],
            "running": {"started": RUN["started"], "kind": RUN["kind"], "workspace": RUN["workspace"]} if RUN["started"] else None,
            "runs_today": sum(1 for r in reps if time.strftime("%Y-%m-%d", time.localtime(r["at"])) == hub.today()),
            "needs_you": (last or {}).get("needs_you", []),
            "last_report": last and {k: last[k] for k in ("id", "at", "status", "posted", "done", "needs_you", "cost", "minutes")}}


@hub.tool("autopilot_status", "Autopilot state: on/off, which AI app runs it, when the next run starts, the run going now, "
          "runs today and the last report (posted, done, needs you).")
def t_status(args):
    return status()


@hub.tool("run_autopilot_now", "Start one autopilot run now (it posts and engages like a scheduled run). Optional note for "
          "this run; short=true for a short inbox-and-replies run.",
          {"note": {"type": "string", "description": "what this run should do first"},
           "short": {"type": "boolean"}}, writes=True)
def t_run_now(args):
    note = args.get("note") or ""
    if not isinstance(note, str) or len(note) > 2000:
        raise hub.HttpError(400, "note must be text under 2000 characters")
    return start("short" if args.get("short") else "now", note)


def public(ap):
    return {k: v for k, v in ap.items() if k not in ("reports", "plan")}


@hub.route("GET", "/api/ai/autopilot")
def r_get(req):
    ap = state.ai()["autopilot"]
    plan = ensure_plan()
    apps = [{"id": k, "name": cli.APP_NAME[k], "installed": bool(state.which(v))} for k, v in cli.APP_CLI.items()]
    reps = [{k: v for k, v in r.items() if k not in ("text", "prompt", "steps")} | {"steps": len(r.get("steps", []))}
            for r in reversed(ap.get("reports") or [])]
    return {"settings": public(ap), "plan": plan, "next": next_run(), "status": status(), "apps": apps,
            "prompt": prompt(ap), "short_prompt": prompt(ap, "short"), "reports": reps,
            "multi_run": bool(hub.GLOBAL.get("multi_run")), "workspaces": len(hub.GLOBAL.get("workspaces", [])) or 1,
            "models": state.MODELS}


@hub.route("GET", "/api/ai/autopilot/reports/{id}")
def r_report(req):
    for r in state.ai()["autopilot"].get("reports") or []:
        if r["id"] == req.params["id"]:
            return r
    raise hub.HttpError(404, "that report is gone (only the last 60 are kept)")


def save(body):
    """Validates and saves autopilot fields; also used by hub_settings."""
    ch = {}
    if "on" in body:
        if not isinstance(body["on"], bool):
            raise hub.HttpError(400, "on must be true or false")
        ch["on"] = body["on"]
    if "app" in body:
        if body["app"] not in cli.APP_CLI:
            raise hub.HttpError(400, f"app must be one of {', '.join(cli.APP_CLI)}")
        ch["app"] = body["app"]
    if "runs_per_day" in body:
        if body["runs_per_day"] not in (2, 3, 4):
            raise hub.HttpError(400, "runs_per_day must be 2, 3 or 4")
        ch["runs_per_day"] = body["runs_per_day"]
    if "times" in body:
        t = body["times"]
        if not isinstance(t, list) or not all(isinstance(x, str) and TIME.match(x) for x in t) or not 1 <= len(t) <= 4:
            raise hub.HttpError(400, "times must be 1-4 times like \"09:30\"")
        ch["times"] = sorted(t)
    if "extra_runs" in body:
        if body["extra_runs"] not in (0, 1, 2, 3):
            raise hub.HttpError(400, "extra_runs must be 0-3")
        ch["extra_runs"] = body["extra_runs"]
    if "instructions" in body:
        if not isinstance(body["instructions"], str) or len(body["instructions"]) > 4000:
            raise hub.HttpError(400, "instructions must be text under 4000 characters")
        ch["instructions"] = body["instructions"]
    if "tier" in body:
        if body["tier"] not in state.TIERS:
            raise hub.HttpError(400, f"tier must be one of {', '.join(state.TIERS)}")
        ch["tier"] = body["tier"]
        ch.update({k: v for k, v in state.TIERS[body["tier"]].items() if k not in body})
    if "model" in body:
        if body["model"] not in state.MODELS:
            raise hub.HttpError(400, f"model must be one of {', '.join(state.MODELS)}")
        ch["model"] = body["model"]
    if "token_saver" in body:
        if not isinstance(body["token_saver"], bool):
            raise hub.HttpError(400, "token_saver must be true or false")
        ch["token_saver"] = body["token_saver"]
    for k, lo, hi in (("platforms_per_run", 1, 7), ("minutes_per_platform", 5, 60)):
        if k in body:
            if not isinstance(body[k], int) or not lo <= body[k] <= hi:
                raise hub.HttpError(400, f"{k} must be a whole number {lo}-{hi}")
            ch[k] = body[k]
    rpd = ch.get("runs_per_day")
    old = state.ai()["autopilot"]
    if rpd and "times" not in ch and rpd != len(old["times"]):  # a new count spreads the runs over the day again
        ch["times"] = state.DEFAULT_TIMES[rpd]
    if ch.get("times") and len(ch["times"]) != (rpd or old["runs_per_day"]):
        ch["runs_per_day"] = len(ch["times"]) if len(ch["times"]) in (2, 3, 4) else None
        if not ch["runs_per_day"]:
            raise hub.HttpError(400, "give one time per run: 2, 3 or 4 times")
    state.update(lambda a: a["autopilot"].update(ch))
    if "on" in ch:
        hub.emit("Autopilot " + ("on" if ch["on"] else "off"), kind="ai", source="Autopilot")
    return public(state.ai()["autopilot"])


@hub.route("POST", "/api/ai/autopilot")
def r_save(req):
    return save(req.body)


@hub.route("POST", "/api/ai/autopilot/run")
def r_run(req):
    return hub.call_tool("run_autopilot_now", {"note": req.arg("note") or "", "short": bool(req.arg("short"))}, "Cliprione")


@hub.route("POST", "/api/ai/autopilot/stop")
def r_stop(req):
    if not RUN["started"]:
        return {"stopped": False, "reason": "No run is going."}
    RUN["stop"] = True
    return {"stopped": True}
