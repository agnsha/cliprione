// Cliprione UI core: API client, element helper, icons, page registry and router, dialogs, toasts, charts.
// Pages live in ui/pages/*.js and call C.page({...}). See DESIGN.md for the classes they use.
(() => {
  const q = new URLSearchParams(location.search);
  const API = `http://127.0.0.1:${q.get("port")}`, TOKEN = q.get("token");
  const C = (window.C = {});

  // ---------- API ----------
  C.api = async (path, body, method) => {
    const r = await fetch(API + path, {
      method: method || (body === undefined ? "GET" : "POST"),
      headers: { "X-Token": TOKEN, "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const d = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
    if (!r.ok || d?.error) throw new Error(d?.error || `HTTP ${r.status}`);
    return d;
  };
  C.media = (p, bust) => p && `${API}/media?t=${TOKEN}&p=${encodeURIComponent(p)}${bust ? "&v=" + encodeURIComponent(bust) : ""}`;
  C.tool = (name, args) => C.api(`/api/tool/${name}`, { args, source: "Cliprione" }).then((r) => r.result);

  // ---------- elements ----------
  // C.h("button", {class: "btn primary", on: {click}, "aria-label": "x"}, "text", node, [nodes])
  C.h = (tag, props, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k === "on") for (const [ev, fn] of Object.entries(v)) n.addEventListener(ev, fn);
      else if (k === "class") n.className = v;
      else if (k === "style" && typeof v === "object") for (const [sk, sv] of Object.entries(v)) sk.startsWith("--") ? n.style.setProperty(sk, sv) : (n.style[sk] = sv);
      else if (k === "html") n.innerHTML = v; // only for trusted, app-written markup
      else if (k.includes("-") || k === "role" || k === "for") n.setAttribute(k, v === true ? "" : v);
      else n[k] = v;
    }
    const add = (k) => (Array.isArray(k) ? k.forEach(add) : k != null && k !== false && n.append(k instanceof Node ? k : String(k)));
    kids.forEach(add);
    return n;
  };
  // the url() in --i resolves from css/ui.css, where the mask uses it, hence ../icons
  C.icon = (name, cls) => C.h("span", { class: "ic " + (cls || ""), "aria-hidden": "true", style: { "--i": `url("${new URL(`icons/${name}.svg`, location.href)}")` } });
  C.clear = (n, ...kids) => (n.replaceChildren(), kids.forEach((k) => k && n.append(k)), n);

  // ---------- formatting ----------
  C.fmt = {
    n: (x) => { x = Number(x) || 0; const a = Math.abs(x); return a >= 1e9 ? (x / 1e9).toFixed(1) + "B" : a >= 1e6 ? (x / 1e6).toFixed(a >= 1e7 ? 0 : 1) + "M" : a >= 1e3 ? (x / 1e3).toFixed(a >= 1e4 ? 0 : 1) + "K" : String(Math.round(x)); },
    int: (x) => (Number(x) || 0).toLocaleString(),
    pct: (x) => `${Math.round((Number(x) || 0) * 100)}%`,
    ago: (ts) => { const s = Date.now() / 1000 - ts; return s < 60 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 172800 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`; },
    until: (ts) => { const s = ts - Date.now() / 1000; if (s <= 0) return "now"; const h = Math.floor(s / 3600), m = Math.round((s % 3600) / 60); return h ? `in ${h} h ${m} min` : `in ${m} min`; },
    dur: (s) => { s = Math.max(0, Math.round(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; },
    tc: (s) => { s = Math.max(0, s || 0); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${(s % 60).toFixed(1).padStart(4, "0")}`; },
    date: (ts) => new Date(ts * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }),
  };

  // ---------- feedback ----------
  const toasts = document.createElement("div");
  toasts.className = "toasts";
  toasts.setAttribute("role", "status");
  toasts.setAttribute("aria-live", "polite");
  document.addEventListener("DOMContentLoaded", () => document.body.append(toasts));
  C.toast = (msg, kind) => {
    const t = C.h("div", { class: "toast " + (kind || "") }, msg);
    toasts.append(t);
    setTimeout(() => t.remove(), kind === "bad" ? 6000 : 3500);
    C.sound(kind === "bad" ? "err" : "ok");
  };
  // run an async action from a button: busy state, toast on error, returns the result
  C.act = async (btn, fn, okMsg) => {
    btn?.setAttribute("aria-busy", "true");
    try { const r = await fn(); if (okMsg) C.toast(okMsg); return r; }
    catch (e) { C.toast(e.message, "bad"); }
    finally { btn?.removeAttribute("aria-busy"); }
  };
  // a sheet dialog; build(body, close) fills it. Esc and the backdrop close it.
  C.sheet = (title, build, opts = {}) => {
    const d = C.h("dialog", { class: "sheet " + (opts.wide ? "wide" : ""), "aria-label": title });
    const body = C.h("div", { class: "body" }, C.h("div", { class: "row" }, C.h("h2", {}, title),
      C.h("button", { class: "btn quiet icon", style: { marginLeft: "auto" }, "aria-label": "Close", on: { click: () => d.close() } }, C.icon("dismiss"))));
    d.append(body);
    d.addEventListener("click", (e) => e.target === d && d.close());
    d.addEventListener("close", () => (opts.onClose?.(), d.remove()));
    document.body.append(d);
    build(body, () => d.close());
    d.showModal();
    C.sound("open");
    return d;
  };
  C.confirm = (title, text, ok = "Continue", danger) => new Promise((res) => {
    let yes = false;
    C.sheet(title, (b, close) => b.append(C.h("p", { class: "muted" }, text), C.h("div", { class: "row end" },
      C.h("button", { class: "btn", on: { click: close } }, "Cancel"),
      C.h("button", { class: "btn " + (danger ? "danger" : "primary"), on: { click: () => ((yes = true), close()) } }, ok))),
    { onClose: () => res(yes) });
  });

  // UI sounds, made here with WebAudio (no files): soft, short, and only on actions people take now and then.
  // Never on navigation or typing. Muted from the sidebar; quiet when reduced motion is on.
  let actx;
  const tone = (t, f1, f2, dur, gain, type = "sine") => {
    const o = actx.createOscillator(), g = actx.createGain();
    o.type = type; o.frequency.setValueAtTime(f1, t); if (f2 !== f1) o.frequency.exponentialRampToValueAtTime(f2, t + dur * 0.8);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + 0.006); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(actx.destination); o.start(t); o.stop(t + dur + 0.02);
  };
  const air = (t, from, to, dur, gain) => { // a filtered noise sweep: a soft "whoosh"
    const n = actx.createBuffer(1, actx.sampleRate * dur, actx.sampleRate), d = n.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const src = actx.createBufferSource(), f = actx.createBiquadFilter(), g = actx.createGain();
    src.buffer = n; f.type = "bandpass"; f.Q.value = 1.2; f.frequency.setValueAtTime(from, t); f.frequency.exponentialRampToValueAtTime(to, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + dur * 0.3); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(f).connect(g).connect(actx.destination); src.start(t);
  };
  const SOUNDS = {
    tap: (t) => tone(t, 1900, 1400, 0.035, 0.035, "triangle"),
    on: (t) => (tone(t, 740, 740, 0.06, 0.05), tone(t + 0.05, 1110, 1110, 0.08, 0.05)),
    off: (t) => (tone(t, 1110, 1110, 0.06, 0.04), tone(t + 0.05, 740, 740, 0.08, 0.04)),
    open: (t) => air(t, 600, 2400, 0.16, 0.05),
    close: (t) => air(t, 2000, 500, 0.12, 0.035),
    ok: (t) => (tone(t, 1318, 1318, 0.14, 0.05), tone(t + 0.07, 1976, 1976, 0.22, 0.045)),
    err: (t) => (tone(t, 392, 392, 0.12, 0.06, "triangle"), tone(t + 0.1, 294, 294, 0.2, 0.06, "triangle")),
    send: (t) => (air(t, 900, 4000, 0.22, 0.06), tone(t + 0.05, 880, 1760, 0.12, 0.02)),
    done: (t) => [1047, 1319, 1568, 2093].forEach((f, i) => tone(t + i * 0.075, f, f, 0.35, 0.04)),
  };
  C.sound = (kind) => {
    if (localStorage.getItem("muted") === "1" || !SOUNDS[kind]) return;
    try { actx ||= new AudioContext(); if (actx.state === "suspended") actx.resume(); SOUNDS[kind](actx.currentTime + 0.005); } catch {}
  };
  document.addEventListener("click", (e) => { const b = e.target.closest?.(".btn.primary, .btn.lg"); if (b && !b.disabled) C.sound("tap"); }, true);
  document.addEventListener("change", (e) => { if (e.target.matches?.('.switch input, input[type="checkbox"][role="switch"]')) C.sound(e.target.checked ? "on" : "off"); }, true);

  // Ctrl+K: jump to any page or start a common action. No animation: it is opened many times a day.
  C.actions = [
    { title: "New reel", hint: "Create", run: () => C.go("studio") },
    { title: "Clip a link", hint: "Paste a Twitch, Kick or YouTube link", run: () => C.go("studio", { clip: 1 }) },
    { title: "Run autopilot now", hint: "Autopilot", run: () => C.go("autopilot") },
    { title: "Ask the assistant", hint: "Autopilot", run: () => C.go("assistant") },
  ];
  C.palette = () => {
    if (document.querySelector("dialog.palette")) return;
    const d = C.h("dialog", { class: "palette", "aria-label": "Go to" });
    const input = C.h("input", { type: "search", placeholder: "Go to a page or do something…", "aria-label": "Search pages and actions" });
    const list = C.h("div", { class: "pl-list", role: "listbox" });
    const items = [...C.actions.map((a) => ({ ...a, icon: "flash" })),
      ...C.pages.map((p) => ({ title: p.title, hint: (C.groups.find((g) => g.id === p.group) || {}).label + (p.sub ? " · " + p.sub : ""), icon: p.icon, run: () => C.go(p.id) }))];
    let shown = [], sel = 0;
    const draw = () => {
      const q = input.value.trim().toLowerCase();
      shown = items.filter((i) => !q || (i.title + " " + i.hint).toLowerCase().includes(q)).slice(0, 9);
      sel = Math.min(sel, Math.max(0, shown.length - 1));
      list.replaceChildren(...shown.map((i, k) => C.h("div", { class: "pl-item", role: "option", "aria-selected": k === sel, on: { click: () => go(i), mousemove: () => { if (sel !== k) { sel = k; draw(); } } } },
        C.icon(i.icon || "circle"), C.h("b", {}, i.title), C.h("span", { class: "hint" }, i.hint))));
      if (!shown.length) list.append(C.h("p", { class: "muted pl-none" }, "Nothing matches."));
    };
    const go = (i) => { d.close(); i.run(); };
    input.addEventListener("input", () => ((sel = 0), draw()));
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % Math.max(1, shown.length); draw(); }
      if (e.key === "Enter" && shown[sel]) go(shown[sel]);
    });
    d.addEventListener("click", (e) => e.target === d && d.close());
    d.addEventListener("close", () => d.remove());
    d.append(input, list, C.h("div", { class: "pl-foot hint" }, "↑ ↓ to move · Enter to open · Esc to close"));
    document.body.append(d); draw(); d.showModal(); input.focus();
  };

  // ---------- live events ----------
  const subs = new Set();
  let since = 0;
  C.jobs = {};
  C.on = (fn) => (subs.add(fn), () => subs.delete(fn));
  const pollEvents = async () => {
    try {
      const r = await C.api(`/api/events?since=${since}`);
      C.jobs = r.jobs || {};
      for (const e of r.events) {
        if (since && /^(Rendered|Long video rendered)/.test(e.text || "")) C.sound("done"); // a finished render is worth a chime
        since = Math.max(since, e.id); subs.forEach((f) => f(e));
      }
      subs.forEach((f) => f(null)); // null = a tick, for job state
    } catch {}
    setTimeout(pollEvents, 1500);
  };

  // ---------- pages and router ----------
  // the sidebar is one row per group; a group's pages are tabs under the page title
  C.groups = [
    { id: "home", label: "Home", icon: "home" }, { id: "create", label: "Create", icon: "movies_and_tv" }, { id: "library", label: "Library", icon: "library" },
    { id: "discover", label: "Discover", icon: "data_trending" }, { id: "accounts", label: "Accounts", icon: "people" },
    { id: "autopilot", label: "Autopilot", icon: "airplane_take_off" }, { id: "learn", label: "Learn", icon: "hat_graduation" },
    { id: "system", label: "Settings", icon: "settings" },
  ];
  C.pages = [];
  // C.page({id, group, title, icon, order, sub, render(ctx)}); ctx: {root, bar, every, on, go, params}
  C.page = (p) => C.pages.push({ order: 50, ...p });
  C.go = (id, params) => (location.hash = "#/" + id + (params ? "?" + new URLSearchParams(params) : ""));
  C.badges = {}; // page id -> count shown in the sidebar
  C.groupPages = (g) => C.pages.filter((p) => p.group === g.id).sort((a, b) => a.order - b.order);
  const groupBadge = (g) => C.groupPages(g).reduce((t, p) => t + (C.badges[p.id] || 0), 0);
  C.setBadge = (id, n) => {
    C.badges[id] = n;
    document.querySelectorAll(`[data-id="${id}"] .badge`).forEach((b) => { b.textContent = n || ""; b.hidden = !n; });
    for (const g of C.groups) { const b = document.querySelector(`.nav a[data-group="${g.id}"] .badge`), t = groupBadge(g); if (b) { b.textContent = t || ""; b.hidden = !t; } }
  };

  let cleanup = [];
  // simple view (default): five places and the pages a new user needs; "All tools" shows everything
  const SIMPLE = new Set(["today", "studio", "styles", "library", "accounts", "settings", "connect", "help"]);
  C.simple = () => localStorage.getItem("pro") !== "1";
  const shown = (p, cur) => !C.simple() || SIMPLE.has(p.id) || p.id === cur;
  const label = (g) => (C.simple() && { create: "Make", library: "My reels", accounts: "Post" }[g.id]) || g.label;
  function sidebar() {
    const more = C.h("button", { class: "nav-more", type: "button", title: C.simple() ? "Show autopilot, trends, learning and the rest" : "Back to the five main places",
      on: { click: () => { localStorage.setItem("pro", C.simple() ? "1" : "0"); sidebar(); route(); } } }, C.simple() ? "Show all tools" : "Simple view");
    document.querySelector(".nav").replaceChildren(...C.groups.map((g) => {
      const ps = C.groupPages(g).filter((p) => shown(p)), t = groupBadge(g);
      return ps.length ? C.h("a", { href: "#/" + ps[0].id, "data-group": g.id }, C.icon(g.icon), C.h("span", {}, label(g)), C.h("span", { class: "badge", hidden: !t }, t || "")) : null;
    }).filter(Boolean), more);
  }
  // the group's pages as tabs; the pill slides when you move between tabs of one group
  let tabsEl;
  function tabs(p) {
    const ps = C.pages.filter((x) => x.group === p.group && shown(x, p.id)).sort((a, b) => a.order - b.order);
    if (ps.length < 2) return (tabsEl = null);
    if (tabsEl?.dataset.group !== p.group || tabsEl.childElementCount - 1 !== ps.length) tabsEl = C.h("nav", { class: "tabs", "data-group": p.group, "aria-label": "Sections" }, C.h("i", { class: "pill", "aria-hidden": "true" }),
      ps.map((x) => C.h("a", { href: "#/" + x.id, "data-id": x.id }, x.title, C.h("span", { class: "badge", hidden: !C.badges[x.id] }, C.badges[x.id] || ""))));
    const el = tabsEl;
    el.querySelectorAll("a").forEach((a) => (a.dataset.id === p.id ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    requestAnimationFrame(() => { const a = el.querySelector("[aria-current]"), pill = el.firstChild; if (!a) return;
      pill.style.width = a.offsetWidth + "px"; pill.style.transform = `translateX(${a.offsetLeft}px)`; el.classList.add("ready"); });
    return el;
  }
  async function route() {
    const [id, qs] = (location.hash.slice(2) || "today").split("?");
    const p = C.pages.find((x) => x.id === id) || C.pages.find((x) => x.id === "today") || C.pages[0];
    cleanup.forEach((f) => f()); cleanup = [];
    if (!p) return;
    document.querySelectorAll(".nav a").forEach((a) => (a.dataset.group === p.group ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    const main = document.querySelector(".main");
    const h1 = C.h("h1", {}, p.title), sub = C.h("p", { class: "sub" }, p.sub || ""), tools = C.h("div", { class: "tools" });
    const root = C.h("div", { class: "page", id: "page" });
    const same = main.dataset.group === p.group;
    main.dataset.group = p.group;
    root.classList.toggle("enter", !same); // a new place fades in; a tab switch inside one group does not
    main.replaceChildren(C.h("header", { class: "bar" }, C.h("div", { class: "titles" }, h1, sub), tools, tabs(p)), root);
    main.scrollTop = 0;
    const ctx = {
      root, params: Object.fromEntries(new URLSearchParams(qs || "")),
      bar: { title: (t) => (h1.textContent = t), sub: (t) => (sub.textContent = t), tools: (...n) => tools.replaceChildren(...n.flat().filter(Boolean)) },
      every: (ms, fn) => { const t = setInterval(fn, ms); cleanup.push(() => clearInterval(t)); },
      on: (fn) => cleanup.push(C.on(fn)),
      go: C.go,
    };
    document.title = `${p.title} · Cliprione`;
    try { await p.render(ctx); }
    catch (e) { root.replaceChildren(C.h("div", { class: "notice bad" }, C.icon("error_circle"), C.h("div", {}, C.h("b", {}, "This page could not load. "), e.message))); console.error(e); }
    root.querySelector("h2, [autofocus]")?.focus?.({ preventScroll: true });
  }
  C.refresh = route;

  // ---------- updates: card on Settings, a nudge in the sidebar when a new version is out ----------
  C.updateCard = () => {
    const U = window.cliprione, h = C.h;
    const msg = h("p", { class: "muted" }, "Checking for updates…"), btn = h("button", { class: "btn primary", hidden: true });
    const card = h("section", { class: "card upd" }, h("div", {}, h("h2", {}, "Updates"), msg), btn);
    if (!U?.updateCheck) { msg.textContent = "Updates work in the installed app."; return card; }
    const check = async () => {
      btn.hidden = true; msg.textContent = "Checking for updates…";
      const r = await U.updateCheck();
      if (r.error) { msg.textContent = `You have version ${r.current}. ${r.error}`; btn.hidden = false; btn.textContent = "Check again"; btn.onclick = check; return; }
      if (!r.available) { msg.textContent = `You have the newest version (${r.current}).`; return; }
      msg.textContent = `Version ${r.latest} is out. You have ${r.current}.` + (r.notes ? " " + r.notes : "");
      btn.hidden = false; btn.textContent = `Update to ${r.latest}`;
      btn.onclick = async () => {
        btn.disabled = true; btn.textContent = "Downloading… 0%";
        U.onUpdateProgress((p) => (btn.textContent = `Downloading… ${p}%`));
        try { await U.updateDownload(); } catch (e) { btn.disabled = false; btn.textContent = "Try again"; msg.textContent = "The download failed: " + e.message; return; }
        btn.disabled = false; btn.textContent = "Restart and install"; msg.textContent = `Version ${r.latest} is downloaded. Cliprione closes, installs it and opens again (about 20 seconds).`;
        btn.onclick = () => { btn.disabled = true; btn.textContent = "Restarting…"; U.updateInstall(); };
      };
    };
    check();
    return card;
  };
  const updateNudge = async () => {
    const r = await window.cliprione?.updateCheck?.().catch(() => null);
    if (!r?.available) return;
    document.querySelector(".side-foot").prepend(C.h("a", { class: "upd-nudge", href: "#/settings" }, C.icon("arrow_down"), `Update ${r.latest} is ready`));
  };

  document.addEventListener("DOMContentLoaded", async () => {
    if (window.cliprione) document.querySelector(".shell").classList.add("mica"); // real Mica only in the app window
    sidebar();
    setTimeout(updateNudge, 4000);
    window.addEventListener("hashchange", route);
    document.querySelector("#mute").addEventListener("click", (e) => {
      const m = localStorage.getItem("muted") === "1" ? "0" : "1";
      localStorage.setItem("muted", m);
      e.currentTarget.setAttribute("aria-pressed", m === "1");
      e.currentTarget.replaceChildren(C.icon(m === "1" ? "speaker_mute" : "speaker_2"));
    });
    try {
      const b = await C.api("/api/boot");
      C.boot = b;
      document.querySelector("#ws-name").textContent = (b.workspaces.find((w) => w.id === b.workspace) || {}).name || b.workspace;
      if (Object.keys(b.failed || {}).length) C.toast(`Some features did not load: ${Object.keys(b.failed).join(", ")}. See Help.`, "bad");
    } catch (e) { C.toast("The engine is not answering. Restart Cliprione.", "bad"); }
    pollEvents();
    route();
    document.addEventListener("keydown", (e) => { if (e.ctrlKey && e.key === "k") { e.preventDefault(); C.palette(); } });
  });

  // ---------- charts (SVG, no library) ----------
  const S = (tag, attrs, text) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v); if (text != null) n.textContent = text; return n; };
  C.svg = S;
  C.chart = {
    // series: [{name, points: [[x, y], ...]}]; x is a unix time or an index
    line(series, { height = 200, width = 640, yFmt = C.fmt.n, xFmt = (x) => (x > 1e9 ? new Date(x * 1000).toLocaleDateString([], { month: "short", day: "numeric" }) : x), label = "" } = {}) {
      const W = width, H = height, P = { l: 44, r: 12, t: 12, b: 24 };
      const svg = S("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img" });
      const pts = series.flatMap((s) => s.points);
      if (pts.length < 2) { svg.append(S("text", { x: W / 2, y: H / 2, "text-anchor": "middle", class: "lbl" }, "Not enough data yet")); svg.setAttribute("aria-label", "Not enough data yet"); return svg; }
      const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
      const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(0, ...ys), y1 = Math.max(...ys) || 1;
      const X = (x) => P.l + ((W - P.l - P.r) * (x - x0)) / Math.max(1, x1 - x0), Y = (y) => H - P.b - ((H - P.t - P.b) * (y - y0)) / Math.max(1e-9, y1 - y0);
      const g = S("g", { class: "grid" }), ax = S("g", { class: "axis" });
      for (let i = 0; i <= 3; i++) { const y = y0 + ((y1 - y0) * i) / 3; g.append(S("line", { x1: P.l, x2: W - P.r, y1: Y(y), y2: Y(y) })); ax.append(S("text", { x: P.l - 6, y: Y(y) + 4, "text-anchor": "end" }, yFmt(y))); }
      ax.append(S("text", { x: P.l, y: H - 6 }, xFmt(x0)), S("text", { x: W - P.r, y: H - 6, "text-anchor": "end" }, xFmt(x1)));
      svg.append(g, ax);
      series.forEach((s, i) => {
        const ps = s.points;
        svg.append(S("path", { class: `line s${i % 4}`, d: ps.map((p, j) => `${j ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("") }));
        ps.forEach((p) => { const c = S("circle", { class: `pt s${i % 4}`, cx: X(p[0]), cy: Y(p[1]), r: ps.length > 30 ? 0 : 3 }); c.append(S("title", {}, `${s.name}: ${yFmt(p[1])} · ${xFmt(p[0])}`)); svg.append(c); });
      });
      svg.setAttribute("aria-label", label || series.map((s) => `${s.name}: ${yFmt(s.points[0]?.[1])} to ${yFmt(s.points.at(-1)?.[1])}`).join("; "));
      return svg;
    },
    // items: [{label, value, hi}] horizontal bars with values written on them
    bars(items, { fmt = C.fmt.n, row = 26, labelW = 200 } = {}) {
      const W = 640, H = Math.max(row, items.length * row);
      const svg = S("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": items.map((i) => `${i.label}: ${fmt(i.value)}`).join("; ") || "No data yet" });
      const max = Math.max(1, ...items.map((i) => i.value));
      items.forEach((it, k) => {
        const w = Math.max(2, ((W - labelW - 60) * it.value) / max), y = k * row;
        svg.append(S("text", { x: 0, y: y + row / 2 + 4, class: "lbl" }, it.label.length > 28 ? it.label.slice(0, 27) + "…" : it.label),
          S("rect", { x: labelW, y: y + 5, width: w, height: row - 10, rx: 3, class: "bar" + (it.hi ? " hi" : "") }),
          S("text", { x: labelW + w + 6, y: y + row / 2 + 4, class: "val" }, fmt(it.value)));
      });
      return svg;
    },
    // items: [{label, value, hi}] vertical columns with the value on top, for a short run of days
    cols(items, { fmt = C.fmt.n, height = 170, width = 640, label = "" } = {}) {
      const W = width, H = height, slot = (W - 8) / Math.max(1, items.length), bw = Math.min(56, slot * 0.6), max = Math.max(1, ...items.map((i) => i.value));
      const svg = S("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": label || items.map((i) => `${i.label}: ${fmt(i.value)}`).join("; ") || "No data yet" });
      items.forEach((it, k) => {
        const hgt = Math.max(2, it.value ? ((H - 48) * it.value) / max : 0), x = 4 + k * slot + (slot - bw) / 2;
        svg.append(S("rect", { x, y: H - 22 - hgt, width: bw, height: hgt, rx: 4, class: "bar" + (it.hi ? " hi" : ""), opacity: it.value ? 1 : 0.35 }),
          S("text", { x: x + bw / 2, y: H - 6, "text-anchor": "middle", class: "lbl" }, it.label));
        if (it.value) svg.append(S("text", { x: x + bw / 2, y: H - 22 - hgt - 6, "text-anchor": "middle", class: "val" }, fmt(it.value)));
      });
      return svg;
    },
    spark(values, { w = 80, h = 24 } = {}) {
      const svg = S("svg", { class: "chart", viewBox: `0 0 ${w} ${h}`, width: w, height: h, "aria-hidden": "true" });
      if (values.length > 1) { const lo = Math.min(...values), hi = Math.max(...values);
        svg.append(S("path", { class: "line s0", style: "stroke-width:1.5", d: values.map((v, i) => `${i ? "L" : "M"}${((w * i) / (values.length - 1)).toFixed(1)},${(h - 2 - ((h - 4) * (v - lo)) / Math.max(1e-9, hi - lo)).toFixed(1)}`).join("") })); }
      return svg;
    },
  };
  // days: [{date, v (0..1), title, today}] -> 28-day activity grid
  C.heat = (days) => C.h("div", { class: "heat", role: "img", "aria-label": `Activity over ${days.length} days` },
    days.map((d) => C.h("i", { class: d.today ? "today" : "", style: { "--v": d.v || 0 }, title: d.title || d.date })));
  // a reel/clip cut timeline: segs [[start, end]], total seconds, playhead seconds
  C.timeline = (segs, total, { marks = [], playhead } = {}) => C.h("div", { class: "timeline", role: "img", "aria-label": segs.map(([a, b]) => `${C.fmt.tc(a)} to ${C.fmt.tc(b)}`).join(", ") || "Timeline" },
    segs.map(([a, b]) => C.h("span", { class: "seg-cut", style: { left: (100 * a) / total + "%", width: (100 * (b - a)) / total + "%" } })),
    marks.map((m) => C.h("span", { class: "mark " + (m.kind || ""), title: m.title || "", style: { left: (100 * m.at) / total + "%" } })),
    playhead != null ? C.h("span", { class: "playhead", style: { left: (100 * playhead) / total + "%" } }) : null);
})();
