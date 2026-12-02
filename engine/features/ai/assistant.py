"""Assistant: the in-app manager. Talks through the autopilot's AI app (claude -p --resume keeps the conversation) or,
without one, the chat model. Tools that change data wait for the user's OK unless Admin is on."""
import threading, time

import hub
from . import autopilot, chat, cli, state

DB = chat.DB
BUSY = threading.Lock()
QUICK = ["What needs me today?", "How did yesterday's posts do?", "Run the autopilot now",
         "Which reels are ready to post?", "Pause the autopilot until tomorrow", "Make 3 reels from this week's top clips"]


def via():
    app = state.ai()["autopilot"]["app"]
    if state.which(cli.APP_CLI.get(app, "")):
        return {"kind": "cli", "app": app, "name": cli.APP_NAME[app]}
    if chat.ready():
        return {"kind": "chat", "app": "chat", "name": "your chat model (" + state.ai()["chat"]["model"] + ")"}
    return None


def cli_ask(v, message):
    a = state.ai()
    sessions = DB.get("assistant_session", {})
    sid = sessions.get(v["app"]) if v["app"] == "claude" else None
    msgs = DB.get("assistant_cli", [])
    if v["app"] == "claude":
        text = message if sid else chat.SYSTEM["assistant"] + "\n\nThe user says: " + message
    else:  # one-shot CLIs get the last few lines of the conversation instead of a session
        past = "\n".join(f"{'User' if m['role'] == 'user' else 'You'}: {m['text']}" for m in msgs[-8:] if m["role"] in ("user", "ai"))
        text = chat.SYSTEM["assistant"] + ("\n\nConversation so far:\n" + past if past else "") + "\n\nThe user says: " + message
    ap = a["autopilot"]
    spec = cli.build(v["app"], text, "Assistant", guard=not a["admin"], model=ap["model"] if v["app"] == "claude" else None,
                     token_saver=True, resume=sid, persist=True)
    ev0 = max([e["id"] for e in hub.events_since(0)] or [0])
    out, err, stopped, secs = cli.execute(spec, 15 * 60)
    r = cli.parse(v["app"], out, spec["last"])
    if sid and not r["text"] and "No conversation found" in (out + err):  # session gone: start over once
        sessions.pop(v["app"], None)
        DB.set("assistant_session", sessions)
        return cli_ask(v, message)
    if r["session"]:
        sessions[v["app"]] = r["session"]
        DB.set("assistant_session", sessions)
    steps = [{"role": "tool", "tool": e["tool"], "args": "", "result": e["text"][:300]}
             for e in hub.events_since(ev0) if e.get("tool") and e.get("source") == "Assistant"]
    reply = r["text"] or r["error"] or (f"The assistant {stopped}." if stopped else
                                        "No answer came back. " + (err.strip()[-300:] or "Check that the AI app is signed in."))
    msgs += [{"role": "user", "text": message, "at": int(time.time())}, *steps, {"role": "ai", "text": reply, "at": int(time.time())}]
    DB.set("assistant_cli", msgs[-120:])
    state.record_usage("assistant", v["app"], r["model"] or ap["model"], r["tin"], r["tout"], r["read"], r["written"],
                       r["turns"], secs / 60, r["cli_cost"])
    return {"reply": reply, "messages": msgs[-120:], "pending": DB.get("assistant_cli_pending", [])}


def ask(message):
    if not isinstance(message, str) or not message.strip():
        raise hub.HttpError(400, "Type what you want the assistant to do.")
    v = via()
    if not v:
        raise hub.HttpError(409, "The assistant has no AI to talk through. Install Claude Code (or another AI app) and "
                                 "pick it on the Autopilot page, or set up a model on the Chat page.")
    if not BUSY.acquire(blocking=False):
        raise hub.HttpError(409, "The assistant is still answering the last message.")
    try:
        if v["kind"] == "chat":
            r = chat.send("assistant", message, source="Assistant")
            last = next((m["text"] for m in reversed(r["messages"]) if m["role"] == "ai"), "")
            return {"reply": last, "messages": r["messages"], "pending": r["pending"], "via": v}
        return {**cli_ask(v, message.strip()), "via": v}
    finally:
        BUSY.release()


@hub.tool("ask_assistant", "Send a message to Cliprione's in-app assistant (it works through the connected AI app or the "
          "chat model) and get its reply.", {"message": {"type": "string"}}, required=["message"])
def t_ask(args):
    r = ask(args.get("message"))
    return {"reply": r["reply"], "waiting_for_ok": [p["tool"] for p in r["pending"]]}


SETTING_KEYS = {"autopilot_on": bool, "app": str, "times": list, "runs_per_day": int, "tier": str, "model": str,
                "token_saver": bool, "extra_runs": int, "auto_clips": int, "ask_before_posting": bool, "user_asked": bool}


def current():
    ap = state.ai()["autopilot"]
    s = hub.store().get("settings") or {}
    ac = s.get("research") or {}  # owned by Research: auto_clips bool, clips_per_day
    return {"autopilot_on": ap["on"], "app": ap["app"], "times": ap["times"], "runs_per_day": ap["runs_per_day"],
            "tier": ap["tier"], "model": ap["model"], "token_saver": ap["token_saver"], "extra_runs": ap["extra_runs"],
            "auto_clips": int(ac.get("clips_per_day", 3)) if ac.get("auto_clips") else 0,
            "ask_before_posting": bool(s.get("ask_before_posting")), "admin": state.ai()["admin"]}


@hub.tool("hub_settings", "Read or change Cliprione's settings: autopilot on/off, app (claude, codex, gemini, opencode, "
          "cursor, copilot), times [\"HH:MM\"], runs_per_day 2-4, tier low/medium/high/max, model, token_saver, extra_runs "
          "0-3, auto_clips (clip reels a day per account, 0 = off), ask_before_posting. With no changes it returns the "
          "current values. Changes need Admin on. Turning ask_before_posting off needs user_asked=true, set only when the "
          "user asked for that in their own words.",
          {k: {"type": {bool: "boolean", str: "string", list: "array", int: "integer"}[t], **({"items": {"type": "string"}} if t is list else {})}
           for k, t in SETTING_KEYS.items()})
def t_settings(args):
    ch = {k: v for k, v in (args or {}).items() if k in SETTING_KEYS and k != "user_asked"}
    for k, v in ch.items():
        if not isinstance(v, SETTING_KEYS[k]) or (SETTING_KEYS[k] is int and isinstance(v, bool)):
            raise hub.HttpError(400, f"{k} must be a {SETTING_KEYS[k].__name__}")
    if not ch:
        return current()
    if not state.ai()["admin"]:
        raise hub.HttpError(403, "Admin is off, so settings can't be changed by the AI. Ask the user to switch Admin on "
                                 "(AI > Assistant) or to change it themselves.")
    if ch.get("ask_before_posting") is False and args.get("user_asked") is not True:
        raise hub.HttpError(403, "Turning off ask before posting needs the user's own request: pass user_asked=true only "
                                 "if they asked for it.")
    ap = {("on" if k == "autopilot_on" else k): v for k, v in ch.items() if k not in ("auto_clips", "ask_before_posting")}
    if ap:
        autopilot.save(ap)
    if "auto_clips" in ch or "ask_before_posting" in ch:
        if not 0 <= ch.get("auto_clips", 0) <= 20:
            raise hub.HttpError(400, "auto_clips must be 0-20 a day")

        def go(s):
            s = dict(s or {})
            if "ask_before_posting" in ch:
                s["ask_before_posting"] = ch["ask_before_posting"]
            if "auto_clips" in ch:
                r = dict(s.get("research") or {})
                r["auto_clips"] = ch["auto_clips"] > 0
                if ch["auto_clips"]:
                    r["clips_per_day"] = ch["auto_clips"]
                s["research"] = r
            return s
        hub.store().update("settings", go)
    hub.emit("Assistant changed settings: " + ", ".join(f"{k} {v}" for k, v in ch.items()), kind="ai", source="Assistant")
    return current()


# ---------- routes ----------

def page():
    a, v = state.ai(), via()
    if v and v["kind"] == "chat":
        msgs, pending = chat.view(chat.history("assistant")), DB.get("assistant_pending", [])
    else:
        msgs, pending = DB.get("assistant_cli", []), DB.get("assistant_cli_pending", [])
    return {"via": v, "awake": a["autopilot"]["on"], "admin": a["admin"], "access": a["access"] is not False,
            "messages": msgs, "pending": pending, "quick": QUICK, "busy": BUSY.locked(),
            "next": autopilot.next_run()}


@hub.route("GET", "/api/ai/assistant")
def r_get(req):
    return page()


@hub.route("POST", "/api/ai/assistant/ask")
def r_ask(req):
    hub.call_tool("ask_assistant", {"message": req.arg("message")}, "Cliprione")
    return page()


@hub.route("POST", "/api/ai/assistant/awake")
def r_awake(req):
    autopilot.save({"on": bool(req.arg("on"))})
    return page()


@hub.route("POST", "/api/ai/assistant/admin")
def r_admin(req):
    on = bool(req.arg("on"))
    state.update(lambda a: a.__setitem__("admin", on))
    hub.emit("Assistant admin " + ("on: it may change settings and run tools without asking" if on else "off"),
             kind="ai", source="Assistant")
    return page()


@hub.route("POST", "/api/ai/pending")
def r_pending(req):
    """The MCP server in guard mode parks a tool call here for the user's OK."""
    name, args = req.arg("tool"), req.arg("args") or {}
    if name not in hub.TOOLS or not isinstance(args, dict):
        raise hub.HttpError(400, "send {tool, args}")
    item = {"id": hub.new_id("ok"), "tool": name, "args": args, "source": req.arg("source") or "AI", "at": int(time.time())}
    DB.update("assistant_cli_pending", lambda p: (p or [])[-19:] + [item])
    hub.emit(f"{name} waits for your OK (Assistant)", kind="ai", source="Assistant")
    return item


@hub.route("POST", "/api/ai/assistant/decide")
def r_decide(req):
    allow, v = bool(req.arg("allow")), via()
    if v and v["kind"] == "chat":
        if not BUSY.acquire(blocking=False):
            raise hub.HttpError(409, "The assistant is still answering.")
        try:
            chat.decide("assistant", allow, "Assistant")
        finally:
            BUSY.release()
        return page()
    pending = DB.get("assistant_cli_pending", [])
    pid = req.arg("id")
    item = next((p for p in pending if p["id"] == pid), None) if pid else (pending[0] if pending else None)
    if not item:
        raise hub.HttpError(409, "Nothing is waiting for your OK.")
    DB.set("assistant_cli_pending", [p for p in pending if p["id"] != item["id"]])
    if allow:
        out = chat.run_tool(item["tool"], item["args"], "Assistant")
        ask(f"I allowed {item['tool']}. Its result: {out[:3000]}\nCarry on from there.")
    else:
        ask(f"I declined {item['tool']}. Don't try it again unless I ask.")
    return page()


@hub.route("POST", "/api/ai/assistant/clear")
def r_clear(req):
    for k in ("assistant", "assistant_cli", "assistant_pending", "assistant_cli_pending"):
        DB.set(k, [])
    DB.set("assistant_session", {})
    return page()
