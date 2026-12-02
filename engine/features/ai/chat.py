"""Chat with your own model (any OpenAI-compatible API) that can call every Cliprione tool.
Tools that change data wait for the user's OK unless Admin is on. The key is sealed with Windows DPAPI."""
import importlib.util, json, os, re

import requests

import hub
from . import state

# engine/vault.py by path: a plain "import secrets" can hand back Python's own module of that name
_spec = importlib.util.spec_from_file_location("cliprione_secrets", os.path.join(state.ENGINE, "vault.py"))
seal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seal)

DB = hub.Store(os.path.join(state.AI_DIR, "chat.json"))  # conversations: {chat: [...], assistant: [...], *_pending}
MAX_ROUNDS = 12
SYSTEM = {
    "chat": "You are the chat inside Cliprione, a desktop app that makes short videos and posts them for one creator. "
            "Use the tools to answer from real data. Call get_overview once before you act on accounts or posts. "
            "Short, plain answers. Never invent numbers.",
    "assistant": "You are Cliprione's in-app manager. The user asks you to check on or change their accounts, reels, "
                 "posts and autopilot. Call get_overview first in a new conversation, then use the tools. Settings change "
                 "only through hub_settings. Answer in a few short lines: what you did and what needs the user.",
}


def settings():
    c = state.ai()["chat"]
    return {"base_url": c["base_url"], "model": c["model"], "vision": bool(c["vision"]), "has_key": bool(c["key_enc"])}


def key():
    sealed = state.ai()["chat"]["key_enc"]
    try:
        return seal.unlock(sealed)
    except (OSError, ValueError) as e:
        raise hub.HttpError(409, f"The saved key can't be read ({e}). Enter it again in Chat settings.")


def ready():
    c = state.ai()["chat"]
    return bool(c["base_url"] and c["model"])


def api(path, body=None):
    c = state.ai()["chat"]
    if not c["base_url"]:
        raise hub.HttpError(409, "Set the model's base URL in Chat settings first.")
    h = {"Content-Type": "application/json"}
    k = key()
    if k:
        h["Authorization"] = f"Bearer {k}"
    url = c["base_url"].rstrip("/") + path
    try:
        r = requests.post(url, json=body, headers=h, timeout=180) if body is not None else requests.get(url, headers=h, timeout=20)
    except requests.RequestException as e:
        raise hub.HttpError(502, f"Could not reach {c['base_url']}: {e.__class__.__name__}. Check the base URL.")
    if r.status_code >= 400:
        try:
            msg = r.json().get("error")
            msg = msg.get("message") if isinstance(msg, dict) else msg
        except ValueError:
            msg = r.text[:200]
        raise hub.HttpError(502, f"The model API answered {r.status_code}: {msg or 'no detail'}. "
                                 + ("Check the key." if r.status_code in (401, 403) else "Check the model and base URL."))
    try:
        return r.json()
    except ValueError:
        raise hub.HttpError(502, "The model API did not answer JSON. Is the base URL the one ending in /v1?")


def functions(skip=("ask_assistant",)):
    return [{"type": "function", "function": {"name": n, "description": t["description"][:1000], "parameters": t["schema"]}}
            for n, t in sorted(hub.TOOLS.items()) if n not in skip]


def needs_ok(name):
    t = hub.TOOLS.get(name)
    return bool(t and t["writes"]) and not state.ai()["admin"]


def run_tool(name, args, source):
    if state.ai()["access"] is False:
        return "AI access is off in Cliprione (AI > Connect); tools can't run."
    try:
        out = hub.call_tool(name, args, source)
        s = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    except hub.HttpError as e:
        s = f"Error: {e}"
    except Exception as e:  # a broken tool should not end the chat
        s = f"Error: {e.__class__.__name__}: {e}"
    return s[:12000]


def history(conv):
    return DB.get(conv, [])


def save(conv, msgs):
    DB.set(conv, msgs[-80:])


def loop(conv, source):
    """Ask the model, run the tools it calls, ask again; stops at an answer or at tools waiting for the user's OK."""
    c = state.ai()["chat"]
    if not ready():
        raise hub.HttpError(409, "Set up a model first: base URL and model in Chat settings.")
    msgs = history(conv)
    for _ in range(MAX_ROUNDS):
        body = {"model": c["model"], "messages": [{"role": "system", "content": SYSTEM[conv]}] + msgs,
                "tools": functions()[:128]}  # most APIs cap a request at 128 tools
        d = api("/chat/completions", body)
        u = d.get("usage") or {}
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        state.record_usage(conv, "chat", c["model"], (u.get("prompt_tokens") or 0) - cached, u.get("completion_tokens") or 0, cached)
        try:
            m = d["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise hub.HttpError(502, "The model API sent no message back. Try again or pick another model.")
        msg = {"role": "assistant", "content": m.get("content") or ""}
        if m.get("tool_calls"):
            msg["tool_calls"] = [{"id": t["id"], "type": "function", "function": t["function"]} for t in m["tool_calls"]]
        msgs.append(msg)
        if not msg.get("tool_calls"):
            save(conv, msgs)
            return {"messages": view(msgs), "pending": []}
        pending = []
        for t in msg["tool_calls"]:
            name = t["function"]["name"]
            try:
                args = json.loads(t["function"].get("arguments") or "{}")
            except ValueError:
                args = None
            if not isinstance(args, dict):
                msgs.append({"role": "tool", "tool_call_id": t["id"], "content": "Error: arguments were not a JSON object"})
            elif needs_ok(name):
                pending.append({"id": t["id"], "tool": name, "args": args})
            else:
                msgs.append({"role": "tool", "tool_call_id": t["id"], "content": run_tool(name, args, source)})
        save(conv, msgs)
        if pending:
            DB.set(conv + "_pending", pending)
            return {"messages": view(msgs), "pending": pending}
    save(conv, msgs)
    return {"messages": view(msgs), "pending": [], "note": f"Stopped after {MAX_ROUNDS} rounds of tool calls."}


def send(conv, text, images=(), source="Chat"):
    if not isinstance(text, str) or not text.strip():
        raise hub.HttpError(400, "Type a message first.")
    if DB.get(conv + "_pending"):
        raise hub.HttpError(409, "Allow or decline the waiting tool call first.")
    if images and not state.ai()["chat"]["vision"]:
        raise hub.HttpError(400, "Switch on vision in Chat settings to send pictures (the model must support them).")
    if any(not (isinstance(i, str) and re.match(r"^data:image/(png|jpe?g|webp|gif);base64,", i)) for i in images):
        raise hub.HttpError(400, "Pictures must be PNG, JPG, WebP or GIF.")
    content = [{"type": "text", "text": text}] + [{"type": "image_url", "image_url": {"url": i}} for i in images[:4]] if images else text
    save(conv, history(conv) + [{"role": "user", "content": content}])
    return loop(conv, source)


def decide(conv, allow, source="Chat"):
    pending = DB.get(conv + "_pending", [])
    if not pending:
        raise hub.HttpError(409, "Nothing is waiting for your OK.")
    msgs = history(conv)
    for p in pending:
        out = run_tool(p["tool"], p["args"], source) if allow else "The user declined this. Do not try it again unless they ask."
        msgs.append({"role": "tool", "tool_call_id": p["id"], "content": out})
    save(conv, msgs)
    DB.set(conv + "_pending", [])
    return loop(conv, source)


def view(msgs):
    """The conversation as the page shows it: user, ai and tool lines (tool lines carry a short result)."""
    out, calls = [], {}
    for m in msgs:
        if m.get("role") in ("system",):
            continue
        if m["role"] == "user":
            c = m["content"]
            text = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if x.get("type") == "text")
            out.append({"role": "user", "text": text, "images": 0 if isinstance(c, str) else sum(x.get("type") == "image_url" for x in c)})
        elif m["role"] == "assistant":
            if m.get("content"):
                out.append({"role": "ai", "text": m["content"]})
            for t in m.get("tool_calls") or []:
                line = {"role": "tool", "tool": t["function"]["name"], "args": t["function"].get("arguments", "")[:200], "result": None}
                calls[t["id"]] = line
                out.append(line)
        elif m["role"] == "tool" and m.get("tool_call_id") in calls:
            calls[m["tool_call_id"]]["result"] = (m.get("content") or "")[:300]
    return out


# ---------- routes ----------

@hub.route("GET", "/api/ai/chat")
def r_get(req):
    return {"settings": settings(), "messages": view(history("chat")), "pending": DB.get("chat_pending", []),
            "admin": state.ai()["admin"], "access": state.ai()["access"] is not False, "tools": len(hub.TOOLS)}


@hub.route("POST", "/api/ai/chat/settings")
def r_settings(req):
    b, ch = req.body, {}
    if "base_url" in b:
        u = (b["base_url"] or "").strip().rstrip("/")
        if u and not re.match(r"^https?://[^\s/]+", u):
            raise hub.HttpError(400, "The base URL must start with http:// or https://, like https://api.openai.com/v1")
        ch["base_url"] = u
    if "model" in b:
        if not isinstance(b["model"], str) or len(b["model"]) > 200:
            raise hub.HttpError(400, "model must be a model id")
        ch["model"] = b["model"].strip()
    if "vision" in b:
        ch["vision"] = bool(b["vision"])
    if b.get("clear_key"):
        ch["key_enc"] = ""
    elif isinstance(b.get("key"), str) and b["key"].strip():
        ch["key_enc"] = seal.lock(b["key"].strip())
    state.update(lambda a: a["chat"].update(ch))
    return settings()


@hub.route("GET", "/api/ai/chat/models")
def r_models(req):
    d = api("/models")
    ids = sorted({m.get("id") for m in (d.get("data") or d.get("models") or []) if isinstance(m, dict) and m.get("id")})
    if not ids:
        raise hub.HttpError(502, "The API listed no models. Type the model id by hand.")
    return {"models": ids}


@hub.route("POST", "/api/ai/chat/send")
def r_send(req):
    imgs = req.arg("images") or []
    if not isinstance(imgs, list):
        raise hub.HttpError(400, "images must be a list")
    return send("chat", req.arg("text"), imgs)


@hub.route("POST", "/api/ai/chat/decide")
def r_decide(req):
    return decide("chat", bool(req.arg("allow")))


@hub.route("POST", "/api/ai/chat/clear")
def r_clear(req):
    DB.set("chat", [])
    DB.set("chat_pending", [])
    return {"messages": []}
