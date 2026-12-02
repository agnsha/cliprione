// AI: autopilot, connect AI apps, chat with your own model, the in-app assistant, usage. Also fills the sidebar's AI line.
(() => {
  const h = C.h;
  const css = () => document.getElementById("css-ai") || document.head.append(h("style", { id: "css-ai" }, `
.ai-times { display: flex; flex-wrap: wrap; gap: var(--s-2); }
.ai-times .input { width: 120px; font-family: var(--mono); }
.ai-form { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: var(--s-4); align-items: start; }
.ai-day { display: grid; gap: 6px; }
.ai-day .timeline { height: 44px; }
.ai-day .timeline .mark { width: 3px; }
.ai-day .timeline .mark.short { background: var(--ink-3); top: 12px; bottom: 12px; }
.ai-day .timeline .mark.done { opacity: .45; }
.ai-day .axis { display: flex; justify-content: space-between; font: 11px var(--mono); color: var(--ink-3); }
.ai-slots { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 13px; color: var(--ink-2); }
.ai-slots .num { color: var(--ink); }
.ai-apps td { vertical-align: top; }
.ai-apps .path { font: 11.5px var(--mono); color: var(--ink-3); overflow-wrap: anywhere; max-width: 46ch; }
.ai-feed { max-height: 420px; overflow-y: auto; }
.ai-feed li { align-items: baseline !important; font-size: 13px; }
.ai-feed .tc { color: var(--ink-3); flex: none; width: 64px; }
.ai-feed .who { flex: none; width: 110px; color: var(--ink-2); }
.ai-feed .tool { font: 12.5px var(--mono); flex: none; }
.ai-chat { display: grid; grid-template-rows: 1fr auto; min-height: calc(100vh - 150px); gap: var(--s-3); align-content: stretch; }
.ai-chat .chat { padding-bottom: var(--s-2); }
.ai-chat .msg.tool b { font-weight: 600; color: var(--ink); }
.ai-wait { display: grid; gap: var(--s-2); }
.ai-wait pre.code { max-height: 140px; }
.ai-attach { display: flex; gap: 6px; flex-wrap: wrap; }
.ai-attach img { width: 52px; height: 52px; object-fit: cover; border-radius: var(--r-1); border: 1px solid var(--line); }
.ai-steps { max-height: 260px; overflow-y: auto; font: 12.5px/1.6 var(--mono); }
.ai-kv { display: grid; grid-template-columns: 140px 1fr; gap: 4px 12px; font-size: 13.5px; }
.ai-kv dt { color: var(--ink-2); } .ai-kv dd { margin: 0; }
.ai-can { display: grid; gap: 6px; margin: 0; padding-left: 18px; }
tr.click { cursor: pointer; }
`));

  const APPS = { claude: "Claude Code", codex: "Codex", gemini: "Gemini CLI", opencode: "OpenCode", cursor: "Cursor", copilot: "Copilot CLI" };
  const money = (x) => (x == null ? "–" : x < 0.01 && x > 0 ? "<$0.01" : `$${Number(x).toFixed(2)}`);
  const hm = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const skel = (root, n = 4) => C.clear(root, h("div", { class: "stack", "aria-busy": "true", "aria-label": "Loading" },
    Array.from({ length: n }, (_, i) => h("div", { class: "skeleton", style: { height: i ? "48px" : "68px" } }))));
  const empty = (title, text, ...actions) => h("div", { class: "empty" }, h("h3", {}, title), h("p", {}, text), actions.length ? h("div", { class: "row" }, actions) : null);
  const section = (title, tools, ...kids) => h("section", { class: "section" }, h("header", {}, h("h2", {}, title), tools ? h("div", { class: "tools" }, tools) : null), ...kids);
  const field = (label, control, help) => h("label", { class: "field" }, h("span", {}, label), control, help ? h("small", {}, help) : null);
  const sw = (label, checked, onChange, opts = {}) => {
    const i = h("input", { type: "checkbox", checked, "aria-label": opts.aria || label, on: { change: () => onChange(i.checked, i) } });
    return h("label", { class: "switch", title: opts.title || "" }, i, h("span", {}), label);
  };
  const seg = (label, opts, value, onPick) => {
    const box = h("div", { class: "seg", role: "tablist", "aria-label": label });
    const draw = (v) => C.clear(box, ...opts.map(([id, text]) => h("button", { role: "tab", type: "button", "aria-selected": String(id === v),
      on: { click: () => { draw(id); onPick(id); } } }, text)));
    draw(value);
    box.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
      const bs = [...box.children], i = bs.indexOf(document.activeElement);
      const n = bs[(i + (e.key === "ArrowRight" ? 1 : bs.length - 1)) % bs.length];
      n?.focus(); n?.click();
    });
    return box;
  };
  const select = (label, opts, value, onChange) => {
    const s = h("select", { class: "select", "aria-label": label, on: { change: () => onChange(s.value) } },
      opts.map(([v, t]) => h("option", { value: v, selected: String(v) === String(value) }, t)));
    return s;
  };
  const readouts = (items) => h("div", { class: "readouts" }, items.map(([k, v, d]) => h("div", { class: "readout" },
    h("div", { class: "v" }, v), h("div", { class: "k" }, k), d ? h("div", { class: "d muted" }, d) : null)));

  // ---------- sidebar footer ----------
  const foot = async () => {
    try {
      const s = await C.api("/api/ai/status");
      const dot = document.querySelector("#ai-dot"), lbl = document.querySelector("#ai-label");
      if (dot) dot.className = "dot " + (s.warn ? "warn" : s.ok ? "ok" : "");
      if (lbl) lbl.textContent = s.label;
    } catch {}
  };
  foot();
  setInterval(foot, 60000);

  // ---------- autopilot ----------
  const statusWord = (r) => ({ ok: ["ok", "Done"], stopped: ["warn", "Stopped"], failed: ["bad", "Failed"] }[r.status] || ["", r.status]);

  function reportSheet(id) {
    C.sheet("Autopilot run", async (b) => {
      const box = h("div", { class: "stack" }, h("div", { class: "skeleton", style: { height: "120px" } }));
      b.append(box);
      try {
        const r = await C.api(`/api/ai/autopilot/reports/${id}`);
        const [cls, word] = statusWord(r);
        const list = (title, items, none) => h("div", { class: "stack", style: { gap: "6px" } }, h("h3", {}, title),
          items.length ? h("ul", { class: "ai-can" }, items.map((x) => h("li", {}, x))) : h("p", { class: "muted" }, none));
        C.clear(box,
          h("div", { class: "row" }, h("span", { class: "badge " + cls }, word), h("span", { class: "muted" }, `${C.fmt.date(r.at)} · ${r.minutes} min · ${APPS[r.app] || r.app}`)),
          r.error ? h("div", { class: "notice bad" }, C.icon("error_circle"), h("div", {}, r.error)) : null,
          list("Posted", r.posted, "Nothing posted."), list("Done", r.done, "No steps reported."), list("Needs you", r.needs_you, "Nothing."),
          h("dl", { class: "ai-kv" }, [["Model", r.model || "–"], ["Turns", r.turns], ["Tokens in / out", `${C.fmt.int(r.tokens_in)} / ${C.fmt.int(r.tokens_out)}`],
            ["Cache read / written", `${C.fmt.int(r.read)} / ${C.fmt.int(r.written)}`], ["API price", money(r.cost)], ["Workspace", r.workspace]]
            .flatMap(([k, v]) => [h("dt", {}, k), h("dd", { class: "num" }, String(v))])),
          h("h3", {}, `Steps (${r.steps.length})`),
          r.steps.length ? h("div", { class: "ai-steps" }, r.steps.map((s) => h("div", { class: s.error ? "bad" : "" }, `${hm(s.at)}  ${s.tool}  ${s.text}`)))
            : h("p", { class: "muted" }, "No tool calls were logged."),
          h("details", {}, h("summary", {}, "Last message"), h("pre", { class: "code" }, r.text || "(empty)")));
      } catch (e) { C.clear(box, h("div", { class: "notice bad" }, C.icon("error_circle"), h("div", {}, e.message))); }
    }, { wide: true });
  }

  function dayRail(plan) {
    const mid = new Date(); mid.setHours(0, 0, 0, 0);
    const t0 = mid.getTime() / 1000, now = Date.now() / 1000 - t0;
    const marks = plan.slots.map((s) => ({ at: Math.min(86399, s.at - t0), kind: `${s.kind === "short" ? "short" : "run"}${s.status !== "planned" ? " done" : ""}`,
      title: `${s.kind === "short" ? "Short run" : "Run"} at ${hm(s.at)} (${s.status})` }));
    const rail = C.timeline([], 86400, { marks, playhead: now });
    rail.setAttribute("aria-label", plan.slots.length ? `Today's runs: ${plan.slots.map((s) => `${hm(s.at)} ${s.status}`).join(", ")}` : "No runs today");
    return h("div", { class: "ai-day" }, rail, h("div", { class: "axis", "aria-hidden": "true" }, ["00", "06", "12", "18", "24"].map((x) => h("span", {}, x))),
      plan.slots.length ? h("div", { class: "ai-slots" }, plan.slots.map((s) => h("span", {},
        h("span", { class: "num" }, hm(s.at)), ` ${s.kind === "short" ? "short run" : "run"} · `, s.status === "planned" ? "planned" : s.status)))
        : h("p", { class: "muted" }, "No runs planned today."));
  }

  C.page({ id: "autopilot", group: "autopilot", title: "Autopilot", icon: "airplane_take_off", order: 1, sub: "Your AI app runs the accounts on a schedule",
    async render(ctx) {
      css();
      skel(ctx.root);
      let d;
      const save = async (body, ok) => { try { await C.api("/api/ai/autopilot", body); if (ok) C.toast(ok); await draw(); foot(); } catch (e) { C.toast(e.message, "bad"); await draw(); } };
      const draw = async () => {
        d = await C.api("/api/ai/autopilot");
        const s = d.settings, st = d.status, run = st.running;
        const app = d.apps.find((a) => a.id === s.app);
        const runBtn = h("button", { class: "btn primary", disabled: !!run || !st.access, on: { click: async (e) => {
          const r = await C.act(e.currentTarget, () => C.api("/api/ai/autopilot/run", {}));
          if (r) { C.toast(r.started ? "Autopilot run started" : r.reason, r.started ? "" : "bad"); draw(); }
        } } }, C.icon("play"), "Run once now");
        const stopBtn = run ? h("button", { class: "btn danger", on: { click: async (e) => { await C.act(e.currentTarget, () => C.api("/api/ai/autopilot/stop", {}), "Stopping the run"); draw(); } } }, C.icon("stop"), "Stop run") : null;
        ctx.bar.tools(sw(s.on ? "On" : "Off", s.on, (on) => save({ on }, on ? "Autopilot on" : "Autopilot off"), { aria: "Autopilot on" }), stopBtn, runBtn);
        const nr = d.next;
        const times = Array.from({ length: s.runs_per_day }, (_, i) => h("input", { class: "input", type: "time", value: s.times[i] || "", "aria-label": `Run ${i + 1} time`,
          on: { change: () => save({ times: [...ctx.root.querySelectorAll(".ai-times input")].map((x) => x.value).filter(Boolean) }) } }));
        const reports = d.reports;
        C.clear(ctx.root, h("div", { class: "stack lg" },
          !st.access ? h("div", { class: "notice warn" }, C.icon("warning"), h("div", {}, h("b", {}, "AI access is off. "), "Runs won't start until you switch it on in Connect.")) : null,
          app && !app.installed ? h("div", { class: "notice warn" }, C.icon("warning"), h("div", {}, h("b", {}, `${app.name} is not installed. `), "Install it, or pick an app that is.")) : null,
          readouts([
            ["Autopilot", run ? "Running" : s.on ? "On" : "Off", run ? `${run.kind} run since ${hm(run.started)}` : APPS[s.app]],
            ["Next run", s.on && nr ? hm(nr.at) : "–", s.on && nr ? (nr.exact ? C.fmt.until(nr.at) : "tomorrow, from") : "switch it on to plan runs"],
            ["Runs today", String(st.runs_today), `${s.runs_per_day} a day${s.extra_runs ? ` + ${s.extra_runs} short` : ""}`],
            ["Last run", st.last_report ? statusWord(st.last_report)[1] : "–", st.last_report ? `${C.fmt.ago(st.last_report.at)} · ${money(st.last_report.cost)}` : "no runs yet"],
          ]),
          section("Schedule", null,
            h("div", { class: "ai-form" },
              field("AI app that runs it", select("AI app", d.apps.map((a) => [a.id, a.name + (a.installed ? "" : " (not installed)")]), s.app, (v) => save({ app: v }))),
              field("Runs a day", seg("Runs a day", [[2, "2"], [3, "3"], [4, "4"]], s.runs_per_day, (v) => save({ runs_per_day: v }))),
              field("Extra short runs", select("Extra short runs", [[0, "None"], [1, "1 a day"], [2, "2 a day"], [3, "3 a day"]], s.extra_runs, (v) => save({ extra_runs: Number(v) })),
                "Inbox and replies between runs, 30 min at most")),
            field("Run times", h("div", { class: "ai-times" }, times), "Each run starts a random 0 to 29 minutes after its time, picked fresh every day. Every run stops after 90 minutes."),
            d.multi_run ? h("p", { class: "hint" }, `Multi run is on: each run goes through all ${d.workspaces} workspaces in turn.`) : null),
          section("Today", h("span", { class: "hint" }, s.on ? "" : "Autopilot is off: nothing starts"), dayRail(d.plan)),
          section("Run instructions", null,
            h("p", { class: "muted" }, "Every run starts with this prompt. Your standing instructions are added at the end."),
            h("pre", { class: "code" }, d.prompt),
            field("Standing instructions", (() => { const t = h("textarea", { class: "textarea", placeholder: "For example: post the newest clip reel first. Reply to comments before you engage.", maxLength: 4000 }, s.instructions || "");
              t.addEventListener("change", () => save({ instructions: t.value }, "Instructions saved")); return t; })())),
          section("Reports", h("span", { class: "hint" }, "Last 60 runs"),
            reports.length ? h("table", { class: "table" },
              h("thead", {}, h("tr", {}, ["When", "Run", "App", "Status", "Posted", "Needs you", "Steps", "Tokens", "API price"].map((x, i) => h("th", { class: i > 3 && i !== 5 ? "n" : "" }, x)))),
              h("tbody", {}, reports.map((r) => {
                const [cls, word] = statusWord(r);
                const tr = h("tr", { class: "click", tabindex: 0, on: { click: () => reportSheet(r.id), keydown: (e) => e.key === "Enter" && reportSheet(r.id) } },
                  h("td", {}, C.fmt.date(r.at)), h("td", {}, r.kind), h("td", {}, APPS[r.app] || r.app), h("td", {}, h("span", { class: "badge " + cls }, word)),
                  h("td", { class: "n" }, String(r.posted.length)), h("td", { class: "ellipsis", style: { maxWidth: "260px" } }, r.needs_you.join("; ") || "–"),
                  h("td", { class: "n" }, String(r.steps)), h("td", { class: "n" }, C.fmt.n(r.tokens_in + r.tokens_out + r.read + r.written)), h("td", { class: "n" }, money(r.cost)));
                return tr;
              }))) : empty("No runs yet", "Switch the autopilot on, or press Run once now to see a report here."))));
      };
      await draw();
      ctx.every(5000, () => { if (d?.status.running || Date.now() / 1000 > (d?.next?.at || Infinity)) draw().catch(() => {}); });
    } });

  // ---------- connect ----------
  const CAN = { chat: "Its own chat", assistant: "Assistant", autopilot: "Autopilot" };
  const feedLine = (e) => h("li", {}, h("span", { class: "tc" }, hm(e.at)), h("span", { class: "who ellipsis" }, e.source),
    h("span", { class: "tool" + (e.kind === "error" ? " bad" : "") }, e.tool), h("span", { class: "grow ellipsis muted", title: e.text }, e.text));

  C.page({ id: "connect", group: "system", title: "Connect", icon: "plug_connected", order: 2, sub: "Give your AI apps Cliprione's tools",
    async render(ctx) {
      css();
      skel(ctx.root);
      const draw = async () => {
        const d = await C.api("/api/ai/apps");
        ctx.bar.tools(sw("AI access", d.access, async (on) => { await C.act(null, () => C.api("/api/ai/access", { on }), on ? "AI apps can use Cliprione" : "AI access off"); draw(); foot(); }));
        const first = d.apps.find((a) => a.detected && !a.connected);
        const rows = d.apps.map((a) => {
          const btn = a.connected
            ? h("button", { class: "btn sm danger", on: { click: async (e) => { if (await C.act(e.currentTarget, () => C.api(`/api/ai/apps/${a.id}/remove`, {}), `Removed from ${a.name}`)) { draw(); foot(); } } } }, "Remove")
            : h("button", { class: "btn sm" + (a === first ? " primary" : ""), on: { click: async (e) => {
              const r = await C.act(e.currentTarget, () => C.api(`/api/ai/apps/${a.id}/connect`, {}));
              if (r) { C.toast(`${a.name} connected. ${r.note}`); draw(); foot(); }
            } } }, "Connect");
          return h("tr", {},
            h("td", {}, h("div", {}, h("b", {}, a.name)), h("div", { class: "path" }, a.path)),
            h("td", {}, h("span", { class: "badge " + (a.detected ? "ok" : "") }, a.detected ? "Found" : "Not found")),
            h("td", {}, a.connected ? h("span", { class: "badge ok" }, C.icon("checkmark_circle", "sm"), "Connected") : h("span", { class: "muted" }, "Not connected")),
            h("td", { class: "muted" }, a.can.map((c) => CAN[c]).join(", ")),
            h("td", { style: { textAlign: "right" } }, btn));
        });
        C.clear(ctx.root, h("div", { class: "stack lg" },
          !d.access ? h("div", { class: "notice warn" }, C.icon("shield"), h("div", {}, h("b", {}, "AI access is off. "), "Connected apps see Cliprione's tools but every call is refused, and the autopilot does not run.")) : null,
          d.fake_home ? h("div", { class: "notice" }, C.icon("info"), h("div", {}, "Test mode: configs are read and written in a test home folder.")) : null,
          section("AI apps", null,
            h("p", { class: "muted" }, "Connect adds a Cliprione entry to the app's MCP config and keeps a dated backup next to it. Restart the app afterwards."),
            h("table", { class: "table ai-apps" }, h("thead", {}, h("tr", {}, ["App and config", "On this PC", "Cliprione", "Can do", ""].map((x) => h("th", {}, x)))), h("tbody", {}, rows)),
            h("p", { class: "hint" }, "Server: ", h("span", { class: "num" }, `python ${d.server}`), ". Cliprione must be open while an app uses it.")),
          section("Tool activity", h("span", { class: "hint" }, "Live"), feedBox)));
      };
      const feedBox = h("ul", { class: "list ai-feed", "aria-live": "polite", "aria-label": "Tool activity" });
      const r = await C.api("/api/ai/activity").catch(() => ({ events: [] }));
      const fill = (evs) => C.clear(feedBox, ...(evs.length ? evs.map(feedLine) : [h("li", { class: "muted" }, "No tool calls yet. They show here the moment an AI app, the chat or the autopilot uses a tool.")]));
      fill(r.events);
      await draw();
      ctx.on((e) => {
        if (!e || !e.tool) return;
        if (feedBox.firstChild?.classList?.contains("muted")) feedBox.replaceChildren();
        feedBox.prepend(feedLine(e));
        while (feedBox.children.length > 120) feedBox.lastChild.remove();
      });
    } });

  // ---------- conversation pieces shared by chat and assistant ----------
  const msgView = (m) => m.role === "user" ? h("div", { class: "msg user" }, m.text, m.images ? h("div", { class: "hint", style: { color: "inherit", opacity: .7 } }, `${m.images} picture(s)`) : null)
    : m.role === "ai" ? h("div", { class: "msg ai" }, m.text)
    : h("div", { class: "msg tool" }, h("b", {}, m.tool), m.args && m.args !== "{}" ? ` ${m.args}` : "", m.result ? `\n→ ${m.result}` : m.result === null ? "\n… waiting" : "");
  const waitBox = (pending, decide) => pending.length ? h("div", { class: "notice warn ai-wait", role: "alert" }, C.icon("shield"), h("div", { class: "stack", style: { gap: "8px" } },
    h("b", {}, pending.length > 1 ? `${pending.length} tool calls wait for your OK` : `${pending[0].tool} waits for your OK`),
    pending.map((p) => h("pre", { class: "code" }, `${p.tool} ${JSON.stringify(p.args, null, 1)}`)),
    h("div", { class: "row" }, h("button", { class: "btn", on: { click: (e) => decide(true, e.currentTarget) } }, C.icon("checkmark"), "Allow"),
      h("button", { class: "btn quiet", on: { click: (e) => decide(false, e.currentTarget) } }, "Decline")))) : null;
  const composer = (placeholder, onSend, extra) => {
    const t = h("textarea", { class: "textarea", rows: 1, placeholder, "aria-label": "Message" });
    const send = h("button", { class: "btn primary", on: { click: () => go() } }, C.icon("send"), "Send");
    const go = async () => { const v = t.value.trim(); if (!v) return t.focus(); C.sound("send"); const ok = await onSend(v, send); if (ok !== false) t.value = ""; };
    t.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); go(); } });
    return { el: h("div", { class: "composer" }, extra || null, t, send), t };
  };

  // ---------- chat ----------
  C.page({ id: "chat", group: "autopilot", title: "Chat", icon: "chat", order: 4, sub: "Your own model, with every Cliprione tool",
    async render(ctx) {
      css();
      skel(ctx.root);
      let d = await C.api("/api/ai/chat"), images = [];
      const ready = () => d.settings.base_url && d.settings.model;
      const log = h("div", { class: "chat", "aria-live": "polite" });
      const wait = h("div", {});
      const attach = h("div", { class: "ai-attach" });
      const drawLog = () => {
        C.clear(log, ...(d.messages.length ? d.messages.map(msgView) : [ready()
          ? empty("Ask anything", "For example: which reels are ready to post? The model calls Cliprione's tools to answer from your data.")
          : empty("Set up a model first", "Put in an OpenAI-compatible base URL, a key and a model on the right. Any provider or local server that speaks that API works.")]));
        C.clear(wait, waitBox(d.pending || [], decide));
        C.clear(attach, ...images.map((src, i) => h("button", { class: "btn quiet", style: { padding: 0 }, "aria-label": "Remove picture", on: { click: () => { images.splice(i, 1); drawLog(); } } }, h("img", { src, alt: "" }))));
        document.querySelector(".main").scrollTop = 1e9;
      };
      const decide = async (allow, btn) => { const r = await C.act(btn, () => C.api("/api/ai/chat/decide", { allow })); if (r) { d = { ...d, ...r }; drawLog(); } };
      const box = composer("Message the model (Enter to send, Shift+Enter for a new line)", async (text, btn) => {
        if (!ready()) { C.toast("Set the base URL and model first.", "bad"); return false; }
        d.messages = [...d.messages, { role: "user", text, images: images.length }]; drawLog();
        const r = await C.act(btn, () => C.api("/api/ai/chat/send", { text, images }));
        if (r) { d = { ...d, ...r }; images = []; } else d = await C.api("/api/ai/chat");
        drawLog();
      });
      const takeImages = (files) => [...files].filter((f) => f.type.startsWith("image/")).slice(0, 4).forEach((f) => {
        if (!d.settings.vision) return C.toast("Switch on vision to send pictures.", "bad");
        const fr = new FileReader(); fr.onload = () => { images.push(fr.result); drawLog(); }; fr.readAsDataURL(f);
      });
      box.t.addEventListener("paste", (e) => takeImages(e.clipboardData?.files || []));
      box.t.addEventListener("drop", (e) => { e.preventDefault(); takeImages(e.dataTransfer.files); });

      // settings panel
      const s = d.settings;
      const url = h("input", { class: "input", value: s.base_url, placeholder: "https://api.openai.com/v1", spellcheck: false });
      const key = h("input", { class: "input", type: "password", autocomplete: "off", placeholder: s.has_key ? "Saved and encrypted. Type to replace." : "sk-..." });
      const model = h("input", { class: "input", value: s.model, placeholder: "model id", list: "ai-models", spellcheck: false });
      const list = h("datalist", { id: "ai-models" });
      const vision = h("input", { type: "checkbox", checked: s.vision });
      const saveBtn = h("button", { class: "btn", on: { click: async (e) => {
        const r = await C.act(e.currentTarget, () => C.api("/api/ai/chat/settings", { base_url: url.value, key: key.value, model: model.value, vision: vision.checked }), "Chat settings saved");
        if (r) { d.settings = r; key.value = ""; key.placeholder = r.has_key ? "Saved and encrypted. Type to replace." : "sk-..."; drawLog(); foot(); }
      } } }, "Save settings");
      const loadBtn = h("button", { class: "btn sm", on: { click: async (e) => {
        const r = await C.act(e.currentTarget, async () => { await C.api("/api/ai/chat/settings", { base_url: url.value, key: key.value }); return C.api("/api/ai/chat/models"); });
        if (r) { C.clear(list, ...r.models.map((m) => h("option", { value: m }))); C.toast(`${r.models.length} models listed. Pick one in Model.`); key.value = ""; }
      } } }, "Load models");
      const panel = h("aside", { class: "panel stack", "aria-label": "Chat settings" }, h("h2", { style: { margin: 0, font: "600 16px var(--display)" } }, "Model"),
        field("Base URL", url, "OpenAI-compatible, ending in /v1"), field("API key", key, "Encrypted for your Windows user. Never shown again."),
        field("Model", h("div", { class: "row", style: { flexWrap: "nowrap" } }, model, loadBtn), list),
        h("label", { class: "switch" }, vision, h("span", {}), "Vision: send pictures"),
        h("div", { class: "row" }, saveBtn, s.has_key ? h("button", { class: "btn quiet sm", on: { click: async (e) => { const r = await C.act(e.currentTarget, () => C.api("/api/ai/chat/settings", { clear_key: true }), "Key removed"); if (r) d.settings = r; } } }, "Forget key") : null),
        h("p", { class: "hint" }, d.admin ? "Admin is on: tools that change data run without asking." : "Tools that change data or post wait for your OK."),
        !d.access ? h("p", { class: "hint bad" }, "AI access is off: tool calls are refused.") : null);
      ctx.bar.tools(h("button", { class: "btn quiet", on: { click: async (e) => { if (await C.confirm("Clear the conversation?", "The messages go; settings stay.", "Clear")) { await C.act(e.currentTarget, () => C.api("/api/ai/chat/clear", {})); d.messages = []; d.pending = []; drawLog(); } } } }, C.icon("delete"), "Clear"));
      C.clear(ctx.root, h("div", { class: "split" }, h("div", { class: "ai-chat" }, h("div", { class: "stack", style: { alignContent: "start" } }, log, wait), h("div", {}, attach, box.el)), panel));
      drawLog();
    } });

  // ---------- assistant ----------
  C.page({ id: "assistant", group: "autopilot", title: "Assistant", icon: "person_support", order: 3, sub: "Ask Cliprione's manager to check or change things",
    async render(ctx) {
      css();
      skel(ctx.root);
      let d = await C.api("/api/ai/assistant");
      const log = h("div", { class: "chat", "aria-live": "polite" }), wait = h("div", {});
      const decide = async (allow, btn) => { const r = await C.act(btn, () => C.api("/api/ai/assistant/decide", { allow, id: d.pending[0]?.id })); if (r) { d = r; draw(); } };
      const ask = async (message, btn) => {
        d.messages = [...d.messages, { role: "user", text: message }]; drawLog();
        log.append(h("div", { class: "msg ai muted", "aria-busy": "true" }, "Working on it…"));
        const r = await C.act(btn, () => C.api("/api/ai/assistant/ask", { message }));
        d = r || (await C.api("/api/ai/assistant"));
        draw();
      };
      const drawLog = () => {
        C.clear(log, ...(d.messages.length ? d.messages.map(msgView) : [empty(d.via ? "What should I look at?" : "No AI to talk through",
          d.via ? "Ask in plain words, or pick a quick prompt below." : "Install Claude Code or another AI app and pick it on the Autopilot page, or set up a model on the Chat page.",
          d.via ? null : h("button", { class: "btn", on: { click: () => C.go("connect") } }, "Open Connect"))]));
        C.clear(wait, waitBox(d.pending || [], decide));
        document.querySelector(".main").scrollTop = 1e9;
      };
      const box = composer("Tell the assistant what you need (Enter to send)", (m, btn) => d.via ? ask(m, btn) : (C.toast("Connect an AI app or a chat model first.", "bad"), false));
      const quick = h("div", { class: "chips", role: "group", "aria-label": "Quick prompts" });
      const draw = () => {
        ctx.bar.tools(
          sw(d.awake ? "Awake" : "Asleep", d.awake, async (on) => { const r = await C.act(null, () => C.api("/api/ai/assistant/awake", { on }), on ? "Awake: autopilot on" : "Asleep: autopilot off"); if (r) { d = r; draw(); foot(); } }, { aria: "Awake (autopilot on)", title: "Awake and asleep switch the autopilot on and off" }),
          sw("Admin", d.admin, async (on, i) => {
            if (on && !(await C.confirm("Switch Admin on?", "The assistant may then change settings and run tools that change data without asking you first.", "Switch on"))) return (i.checked = false);
            const r = await C.act(null, () => C.api("/api/ai/assistant/admin", { on })); if (r) { d = r; draw(); }
          }, { title: "Let the assistant change settings" }),
          h("button", { class: "btn quiet", "aria-label": "Clear conversation", on: { click: async (e) => { const r = await C.act(e.currentTarget, () => C.api("/api/ai/assistant/clear", {})); if (r) { d = r; draw(); } } } }, C.icon("delete")));
        C.clear(quick, ...d.quick.map((q) => h("button", { class: "chip", on: { click: () => { if (d.via) ask(q, null); else C.toast("Connect an AI app or a chat model first.", "bad"); } } }, q)));
        C.clear(head,
          h("div", { class: "notice" + (d.via ? "" : " warn") }, C.icon(d.via ? "bot" : "warning"), h("div", {},
            d.via ? [h("b", {}, `Talks through ${d.via.name}. `), d.via.kind === "cli" && d.via.app === "claude" ? "The conversation carries on between messages. " : ""] : h("b", {}, "Not connected. "),
            d.awake ? `Awake: the autopilot is on${d.next ? `, next run ${C.fmt.until(d.next.at)}` : ""}.` : "Asleep: the autopilot is off.",
            d.admin ? " Admin is on." : " Changes wait for your OK.")),
          h("details", {}, h("summary", {}, "What it can do"), h("ul", { class: "ai-can" },
            ["Tell you what needs you today, from the same data the autopilot uses", "Look up reels, posts, results and accounts",
              "Start an autopilot run, make reels and queue them (each change waits for your OK)",
              "With Admin on: change the autopilot (on/off, app, times, tier, model, token saver, extra runs), auto clips and ask before posting",
              "Never turns off ask before posting unless you say so in your own words"].map((x) => h("li", {}, x)))));
        drawLog();
      };
      const head = h("div", { class: "stack" });
      C.clear(ctx.root, h("div", { class: "stack" }, head, quick, log, wait, box.el));
      draw();
      if (ctx.params.ask) { box.t.value = ctx.params.ask; box.t.focus(); }
    } });

  // ---------- usage ----------
  C.page({ id: "usage", group: "system", title: "Usage", icon: "data_usage", order: 3, sub: "What the AI uses, and what your plan costs at API prices",
    async render(ctx) {
      css();
      skel(ctx.root);
      const save = async (body) => { try { await C.api("/api/ai/usage", body); await draw(); } catch (e) { C.toast(e.message, "bad"); } };
      const draw = async () => {
        const d = await C.api("/api/ai/usage"), s = d.settings, est = d.estimate[s.model], m = d.measured;
        const num = (label, k, lo, hi, help) => { const i = h("input", { class: "input num", type: "number", min: lo, max: hi, value: s[k], "aria-label": label });
          i.addEventListener("change", () => { const v = Math.round(Number(i.value)); if (v >= lo && v <= hi) save({ [k]: v }); else C.toast(`${label}: ${lo} to ${hi}`, "bad"); }); return field(label, i, help); };
        const days = d.days.slice(0, 14).reverse();
        C.clear(ctx.root, h("div", { class: "stack lg" },
          readouts([["Per run", money(est.run.cost), `${d.models[s.model].name}, about ${est.run.turns} turns`], ["Per day", money(est.day), `${s.runs_per_day} runs${s.extra_runs ? ` + ${s.extra_runs} short` : ""}`],
            ["30 days", money(est.month), "estimate"], ["Your runs", m ? money(m.avg) : "–", m ? `average of ${m.runs} on this model` : "no runs on this model yet"], ["Used so far", money(d.total), "all AI, at API prices"]]),
          section("Plan", null,
            field("Tier", seg("Tier", [["low", "Low"], ["medium", "Medium"], ["high", "High"], ["max", "Max"]], s.tier, (v) => save({ tier: v })), "A tier sets runs a day, platforms, minutes, model and token saver. Change any of them after."),
            h("div", { class: "ai-form" },
              field("Runs a day", seg("Runs a day", [[2, "2"], [3, "3"], [4, "4"]], s.runs_per_day, (v) => save({ runs_per_day: v }))),
              num("Platforms per run", "platforms_per_run", 1, 7, `of ${d.platforms.length}`), num("Minutes per platform", "minutes_per_platform", 5, 60),
              field("Model", select("Model", Object.entries(d.models).map(([id, x]) => [id, x.name]), s.model, (v) => save({ model: v })), s.app === "claude" ? "Used by Claude Code runs" : `${APPS[s.app]} runs use its own model`),
              h("div", { class: "field" }, h("span", {}, "Token saver"), sw(s.token_saver ? "On" : "Off", s.token_saver, (v) => save({ token_saver: v }), { aria: "Token saver" }), h("small", {}, "Shorter turns, lower effort")))),
          section("Cost by model", h("span", { class: "hint" }, "API list prices per million tokens"),
            h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Model", "Input", "Output", "Cache read", "Cache write", "Per run", "Per day", "30 days"].map((x, i) => h("th", { class: i ? "n" : "" }, x)))),
              h("tbody", {}, Object.entries(d.models).map(([id, x]) => { const e = d.estimate[id]; return h("tr", {},
                h("td", {}, x.name, id === s.model ? h("span", { class: "badge", style: { marginLeft: "8px" } }, "chosen") : null),
                ...[x.in, x.out, x.read, x.write].map((p) => h("td", { class: "n" }, `$${p}`)),
                h("td", { class: "n" }, money(e.run.cost)), h("td", { class: "n" }, money(e.day)), h("td", { class: "n" }, money(e.month))); }))),
            h("p", { class: "hint" }, "Estimates model a run's turns re-reading the conversation from the prompt cache. Your real runs replace them on the readout once there are some.")),
          section("Used so far", null,
            d.days.length ? [C.chart.bars(days.map((x, i) => ({ label: x.day, value: x.cost, hi: i === days.length - 1 })), { fmt: (v) => money(v), labelW: 110 }),
              h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Day", "Runs", "Tokens in", "Tokens out", "Cache read", "Cache written", "Minutes", "API price"].map((x, i) => h("th", { class: i ? "n" : "" }, x)))),
                h("tbody", {}, d.days.map((x) => h("tr", {}, h("td", {}, x.day), ...[x.runs, x.tokens_in, x.tokens_out, x.read, x.written].map((v) => h("td", { class: "n" }, C.fmt.int(v))),
                  h("td", { class: "n" }, String(Math.round(x.minutes))), h("td", { class: "n" }, money(x.cost))))))]
              : empty("Nothing used yet", "Each autopilot run, assistant answer and chat turn adds a line here with its tokens and price.")),
          section("Ways to use less", null, h("ul", { class: "ai-can" }, d.tips.map((t) => h("li", {}, t))))));
      };
      await draw();
    } });
})();
