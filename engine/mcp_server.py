"""Cliprione MCP server: AI apps (Claude Code, Codex, Cursor, ...) start this over stdio and get every Cliprione tool.
It holds no logic of its own: each call is forwarded to the running engine (port and token in <data>/engine.json).
    python mcp_server.py
JSON-RPC 2.0, one message per line. Env: CLIPRIONE_DATA (data folder), CLIPRIONE_SOURCE (name in the activity feed),
CLIPRIONE_GUARD=writes (tools that change data wait for the user's OK in the app instead of running)."""
import json, os, sys, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub  # only for DATA and GLOBAL: the engine itself runs in another process

VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
NOT_OPEN = "Open Cliprione first: the app is not running, so its tools can't answer."
CACHE = os.path.join(hub.DATA, "ai", "mcp_tools.json")  # last tool list, so the AI sees tools while the app is closed
SOURCE = os.environ.get("CLIPRIONE_SOURCE") or ""
GUARD = os.environ.get("CLIPRIONE_GUARD") == "writes"


class Closed(Exception):
    pass


def engine(method, path, body=None, timeout=1800):
    try:
        e = json.load(open(os.path.join(hub.DATA, "engine.json"), encoding="utf-8"))
    except (OSError, ValueError):
        raise Closed()
    req = urllib.request.Request(f"http://127.0.0.1:{e['port']}{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-Token": e["token"], "Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read() or b"null")
    except urllib.error.HTTPError as err:
        try:
            msg = json.loads(err.read() or b"{}").get("error")
        except ValueError:
            msg = None
        raise RuntimeError(msg or f"Cliprione answered HTTP {err.code}")
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
        raise Closed()


def access_on():
    return (hub.GLOBAL.get("ai") or {}).get("access", True) is not False


def list_tools():
    try:
        tools = engine("GET", "/api/tools", timeout=10)
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(tools, open(CACHE, "w", encoding="utf-8"))
    except (Closed, RuntimeError):
        try:
            tools = json.load(open(CACHE, encoding="utf-8"))
        except (OSError, ValueError):
            tools = [{"name": "cliprione_status", "description": "Cliprione is not open. Call this to check again.",
                      "inputSchema": {"type": "object", "properties": {}}}]
    return tools


def text(s, error=False):
    return {"content": [{"type": "text", "text": s}], "isError": error}


def call_tool(name, args, client):
    if not access_on():
        return text("AI access is off in Cliprione (AI > Connect). Ask the user to switch it on.", True)
    try:
        if GUARD:
            writes = {t["name"]: t.get("writes") for t in list_tools()}
            if writes.get(name):
                engine("POST", "/api/ai/pending", {"tool": name, "args": args, "source": SOURCE or client})
                return text(f"{name} changes data, so it waits for the user's OK in Cliprione. Tell the user in one line "
                            "what it will do; they allow it on the Assistant page and you get the result.", True)
        if name == "cliprione_status":
            engine("GET", "/api/tools", timeout=10)
            return text("Cliprione is open. List the tools again to see them.")
        out = engine("POST", f"/api/tool/{name}", {"args": args or {}, "source": SOURCE or client or "AI"})["result"]
        return text(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=1))
    except Closed:
        return text(NOT_OPEN, True)
    except RuntimeError as e:
        return text(str(e), True)


def handle(msg, state):
    """One JSON-RPC message -> the reply dict, or None for notifications."""
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:  # notifications (initialized, cancelled) need no answer
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    if method == "initialize":
        asked = params.get("protocolVersion")
        state["client"] = (params.get("clientInfo") or {}).get("name") or "AI"
        return ok({"protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "cliprione", "version": "1.0"},
                   "instructions": "Cliprione makes and posts short videos for one creator. Call get_overview first in "
                                   "every conversation; it holds the working rules."})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": t["name"], "description": t["description"], "inputSchema": t["inputSchema"]}
                             for t in list_tools()]})
    if method == "tools/call":
        if not isinstance(params.get("name"), str):
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "tools/call needs a tool name"}}
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "arguments must be an object"}}
        return ok(call_tool(params["name"], args, state.get("client")))
    if method in ("resources/list", "prompts/list"):
        return ok({method.split("/")[0]: []})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}


def main():
    state, out = {}, sys.stdout.buffer
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            batch = msg if isinstance(msg, list) else [msg]
            replies = [r for r in (handle(m, state) if isinstance(m, dict) else
                                   {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
                                   for m in batch) if r]
            reply = replies if isinstance(msg, list) else (replies[0] if replies else None)
        if reply:
            out.write((json.dumps(reply, ensure_ascii=False) + "\n").encode("utf-8"))
            out.flush()


if __name__ == "__main__":
    main()
