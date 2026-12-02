"""Dev harness: run the engine on a private data folder and look at pages without the Electron window.
    python tools/dev.py shot <page-id>[,<page-id>...] <out.png, may hold {page}> [--dark] [--data DIR] [--w 1360 --h 860] [--wait 2.5] [--js CODE]
    python tools/dev.py call <METHOD> <path> [json-body] [--data DIR]
Several of these can run at once: each picks free ports, and --data keeps their data apart."""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def opt(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else default


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def engine(data):
    port, token = free_port(), "dev-token-0123456789abcdef"
    env = {**os.environ, "CLIPRIONE_DATA": data, "PYTHONIOENCODING": "utf-8"}
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "engine", "app.py"), str(port), token],
                         cwd=os.path.join(ROOT, "engine"), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = []
    for line in p.stdout:
        lines.append(line)
        if "ready" in line:
            break
        if p.poll() is not None:
            sys.exit("engine failed:\n" + "".join(lines))
    threading.Thread(target=lambda: [sys.stderr.write(l) for l in p.stdout], daemon=True).start()
    return p, port, token


def call(port, token, method, path, body=None):
    path = "/" + path.split("/Git/")[-1].lstrip("/")  # Git Bash turns "/api/x" into "C:/Program Files/Git/api/x"
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-Token": token, "Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=600).read() or b"null")
    except urllib.error.HTTPError as e:
        return {"status": e.code, **json.loads(e.read() or b"{}")}


def main():
    data = opt("--data") or tempfile.mkdtemp(prefix="cliprione-dev-")
    p, port, token = engine(data)
    try:
        if sys.argv[1] == "call":
            body = json.loads(sys.argv[4]) if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else None
            print(json.dumps(call(port, token, sys.argv[2], sys.argv[3], body), indent=1, ensure_ascii=False)[:20000])
            return
        page, out = sys.argv[2], sys.argv[3]
        ui_port = free_port()
        srv = ThreadingHTTPServer(("127.0.0.1", ui_port), partial(SimpleHTTPRequestHandler, directory=os.path.join(ROOT, "ui")))
        srv.RequestHandlerClass.log_message = lambda *a: None
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome", headless=True)
            pg = b.new_page(viewport={"width": int(opt("--w", 1360)), "height": int(opt("--h", 860))},
                            color_scheme="dark" if "--dark" in sys.argv else "light")
            errors = []
            pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
            pg.on("pageerror", lambda e: errors.append(str(e)))
            # several pages: shot a,b,c "out_{page}.png" reuses one engine and one browser
            for i, pid in enumerate(page.split(",")):
                url = f"http://127.0.0.1:{ui_port}/index.html?port={port}&token={token}#/{pid}"
                pg.goto(url) if i == 0 else pg.evaluate(f"location.hash = '#/{pid}'")
                pg.wait_for_timeout(float(opt("--wait", 2.5)) * 1000)
                if opt("--js"):
                    print("js:", pg.evaluate(opt("--js")))
                    pg.wait_for_timeout(1200)
                bad = pg.evaluate("document.querySelector('.page .notice.bad')?.textContent || ''")
                if bad:
                    errors.append(f"{pid}: {bad[:200]}")
                pg.screenshot(path=out.replace("{page}", pid), full_page="--full" in sys.argv)
                print("saved", out.replace("{page}", pid), "| data", data)
            for e in errors:
                print("console error:", e)
            b.close()
    finally:
        p.kill()


if __name__ == "__main__":
    main()
