"""Start an AI app's CLI headless with Cliprione's MCP server, wait for it (with a stop time) and read what it used."""
import json, os, subprocess, sys, threading, time

import hub
from . import state

APP_CLI = {"claude": "claude", "codex": "codex", "gemini": "gemini", "opencode": "opencode", "cursor": "cursor-agent",
           "copilot": "copilot"}
APP_NAME = {"claude": "Claude Code", "codex": "Codex", "gemini": "Gemini CLI", "opencode": "OpenCode",
            "cursor": "Cursor", "copilot": "Copilot CLI"}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def server_env(source, guard):
    env = {"CLIPRIONE_DATA": hub.DATA, "CLIPRIONE_SOURCE": source, "PYTHONIOENCODING": "utf-8"}
    if guard:
        env["CLIPRIONE_GUARD"] = "writes"
    return env


def build(app, prompt, source, guard=False, model=None, token_saver=False, resume=None, persist=False):
    """-> dict(cmd, cwd, env, stdin, last) for one headless run. The prompt goes in on stdin where the CLI allows it,
    because .cmd shims mangle quotes and & | < > in arguments."""
    exe = state.which(APP_CLI.get(app, ""))
    if not exe:
        raise hub.HttpError(409, f"{APP_NAME.get(app, app)} is not installed (no {APP_CLI.get(app, app)} on PATH). "
                                 "Install it or pick another app on the Autopilot page.")
    run = os.path.join(state.AI_DIR, "run", app)
    os.makedirs(run, exist_ok=True)
    srv = {"command": sys.executable, "args": [state.MCP_SERVER], "env": server_env(source, guard)}
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if exe.lower().endswith((".cmd", ".bat")):
        safe = prompt.translate({ord(c): " " for c in '&|<>^%"'})
    else:
        safe = prompt
    stdin, last = None, None
    if app == "claude":
        cfg = os.path.join(run, "mcp-guard.json" if guard else "mcp.json")
        json.dump({"mcpServers": {"cliprione": {"type": "stdio", **srv}}}, open(cfg, "w", encoding="utf-8"), indent=1)
        cmd = [exe, "-p", "--mcp-config", cfg, "--strict-mcp-config", "--allowedTools", "mcp__cliprione__*",
               "--tools", "", "--output-format", "json", "--effort", "low" if token_saver else "medium"]
        if model:
            cmd += ["--model", model]
        if resume:
            cmd += ["--resume", resume]
        if not persist:
            cmd += ["--no-session-persistence"]
        stdin = prompt
    elif app == "codex":
        last = os.path.join(run, "last.txt")
        e = ", ".join(f"{k} = '{v}'" for k, v in srv["env"].items())
        cmd = [exe, "exec", "--skip-git-repo-check", "-s", "read-only", "-C", run, "--json", "-o", last,
               "-c", "approval_policy='never'", "-c", f"mcp_servers.cliprione.command='{srv['command']}'",
               "-c", f"mcp_servers.cliprione.args=['{state.MCP_SERVER}']", "-c", f"mcp_servers.cliprione.env={{{e}}}"]
        if not persist:
            cmd.append("--ephemeral")
        cmd.append("-")
        stdin = prompt
    elif app == "gemini":
        os.makedirs(os.path.join(run, ".gemini"), exist_ok=True)
        json.dump({"mcpServers": {"cliprione": {**srv, "trust": True}}},
                  open(os.path.join(run, ".gemini", "settings.json"), "w", encoding="utf-8"), indent=1)
        cmd = [exe, "-p", safe, "--output-format", "json", "--allowed-mcp-server-names", "cliprione"]
    elif app == "opencode":
        cfg = os.path.join(run, "opencode.json")
        json.dump({"$schema": "https://opencode.ai/config.json",
                   "mcp": {"cliprione": {"type": "local", "command": [srv["command"], *srv["args"]], "environment": srv["env"],
                                         "enabled": True}}}, open(cfg, "w", encoding="utf-8"), indent=1)
        env["OPENCODE_CONFIG"] = cfg
        cmd = [exe, "run", safe]
    elif app == "cursor":
        os.makedirs(os.path.join(run, ".cursor"), exist_ok=True)
        json.dump({"mcpServers": {"cliprione": srv}}, open(os.path.join(run, ".cursor", "mcp.json"), "w", encoding="utf-8"), indent=1)
        cmd = [exe, "-p", safe, "--output-format", "json"]
    elif app == "copilot":
        cfg = os.path.join(run, "mcp.json")
        json.dump({"mcpServers": {"cliprione": {"type": "local", **srv, "tools": ["*"]}}}, open(cfg, "w", encoding="utf-8"), indent=1)
        cmd = [exe, "-p", safe, "--allow-tool", "cliprione", "--additional-mcp-config", "@" + cfg]
    else:
        raise hub.HttpError(400, f"unknown AI app {app}; use one of {', '.join(APP_CLI)}")
    return {"cmd": cmd, "cwd": run, "env": env, "stdin": stdin, "last": last}


def kill_tree(p):
    """The CLI starts the MCP server and more; stop all of them, not just the parent."""
    if p.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=NO_WINDOW)


def execute(spec, limit_s, should_stop=lambda: False, on_start=lambda p: None):
    """Run it; returns (stdout, stderr, stopped_reason or None, seconds)."""
    out_f = os.path.join(spec["cwd"], "stdout.txt")
    err_f = os.path.join(spec["cwd"], "stderr.txt")
    if spec.get("last") and os.path.exists(spec["last"]):
        os.remove(spec["last"])
    t0 = time.time()
    with open(out_f, "wb") as so, open(err_f, "wb") as se:
        p = subprocess.Popen(spec["cmd"], cwd=spec["cwd"], env=spec["env"], stdout=so, stderr=se,
                             stdin=subprocess.PIPE if spec["stdin"] is not None else subprocess.DEVNULL, creationflags=NO_WINDOW)
        on_start(p)
        if spec["stdin"] is not None:
            def feed():
                try:
                    p.stdin.write(spec["stdin"].encode("utf-8"))
                    p.stdin.close()
                except OSError:
                    pass
            threading.Thread(target=feed, daemon=True).start()
        reason = None
        while p.poll() is None:
            time.sleep(1)
            if should_stop():
                reason = "stopped by you"
            elif time.time() - t0 > limit_s:
                reason = f"stopped after {round(limit_s / 60)} min"
            if reason:
                kill_tree(p)
                break
        p.wait()
    read = lambda f: open(f, encoding="utf-8", errors="replace").read()
    return read(out_f), read(err_f), reason, time.time() - t0


def parse(app, stdout, last=None):
    """What the CLI said and used: text, tokens, turns, its own cost, model, session id."""
    r = {"text": stdout.strip(), "tin": 0, "tout": 0, "read": 0, "written": 0, "turns": 0, "cli_cost": None,
         "model": None, "session": None, "error": None, "cost": None}
    if app == "claude":
        try:
            d = json.loads(stdout.strip().splitlines()[-1] if stdout.strip() else "{}")
        except ValueError:
            return r
        if isinstance(d, list):
            d = next((x for x in reversed(d) if isinstance(x, dict) and x.get("type") == "result"), {})
        u = d.get("usage") or {}
        r.update(text=d.get("result") or "", turns=d.get("num_turns") or 0, cli_cost=d.get("total_cost_usd"),
                 session=d.get("session_id"), error=d.get("result") if d.get("is_error") else None,
                 tin=u.get("input_tokens") or 0, tout=u.get("output_tokens") or 0,
                 read=u.get("cache_read_input_tokens") or 0, written=u.get("cache_creation_input_tokens") or 0)
        mu = d.get("modelUsage") or {}
        if mu:  # several models can share one run (a small one for titles); price each at its own rate
            total, best = 0.0, None
            r.update(tin=0, tout=0, read=0, written=0)
            for name, m in mu.items():
                t = [m.get("inputTokens") or 0, m.get("outputTokens") or 0, m.get("cacheReadInputTokens") or 0,
                     m.get("cacheCreationInputTokens") or 0]
                r["tin"] += t[0]; r["tout"] += t[1]; r["read"] += t[2]; r["written"] += t[3]
                c = state.cost(state.model_id(name), *t)
                total += c if c is not None else (m.get("costUSD") or 0)
                if not best or t[1] > best[1]:
                    best = (name, t[1])
            r["cost"], r["model"] = round(total, 4), state.model_id(best[0]) or best[0]
    elif app == "codex":
        for line in stdout.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            u = ev.get("usage") if isinstance(ev, dict) else None
            if u:
                r["turns"] += 1
                r["read"] += u.get("cached_input_tokens") or 0
                r["tin"] += (u.get("input_tokens") or 0) - (u.get("cached_input_tokens") or 0)
                r["tout"] += u.get("output_tokens") or 0
        if last and os.path.isfile(last):
            r["text"] = open(last, encoding="utf-8", errors="replace").read().strip()
    elif app in ("gemini", "cursor"):
        try:
            d = json.loads(stdout)
        except ValueError:
            return r
        r["text"] = d.get("response") or d.get("result") or r["text"]
        r["session"] = d.get("session_id")
        for name, m in ((d.get("stats") or {}).get("models") or {}).items():
            t = m.get("tokens") or {}
            r["tin"] += (t.get("prompt") or 0) - (t.get("cached") or 0)
            r["read"] += t.get("cached") or 0
            r["tout"] += t.get("candidates") or 0
            r["model"] = name
    return r
