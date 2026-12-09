// Make pages: Studio, Styles, Examples, Library, Covers, Campaigns. Engine side: engine/features/make.
(() => {
  const h = C.h;
  const STATUS = { draft: ["Draft", ""], needs_hook: ["Needs a hook", "warn"], rendering: ["Rendering", "info"], rendered: ["Rendered", "ok"], posted: ["Posted", "ok"] };
  const KIND = [["text", "Text-led"], ["drawn", "Drawn"], ["clip", "Clip"], ["custom", "Yours"]];
  const NO_RENDER = "The renderer is not installed yet.";
  const CSS = `
.mk-studio{display:grid;grid-template-columns:240px minmax(0,1fr) 340px;gap:var(--s-5);align-items:start}
.mk-col{position:sticky;top:88px;max-height:calc(100vh - 112px);overflow-y:auto}
.mk-browse,.mk-props{display:grid;gap:var(--s-3);align-content:start;padding:2px 6px 2px 2px}
.mk-narrow{display:none!important}
@media (max-width:1240px){.mk-studio{grid-template-columns:minmax(0,1fr) 320px;gap:var(--s-4)}.mk-studio>.mk-browse{display:none}.mk-narrow{display:inline-flex!important}}
@media (max-width:860px){.mk-studio{grid-template-columns:1fr}.mk-col{position:static;max-height:none}}
.mk-pick{display:grid;grid-template-columns:30px minmax(0,1fr);gap:10px;align-items:center;width:100%;text-align:left;padding:5px 8px;border:0;border-radius:var(--r-1);background:none;cursor:pointer;color:inherit}
.mk-pick:hover{background:var(--line)}.mk-pick[aria-current=true]{background:var(--surface-2);box-shadow:inset 2px 0 0 var(--ink)}
.mk-pick .th{width:30px;aspect-ratio:9/16;border-radius:4px;overflow:hidden;background:var(--surface-3);display:grid;place-items:center;color:var(--ink-2)}
.mk-pick .th img{width:100%;height:100%;object-fit:cover}.mk-pick .tx{display:grid;min-width:0}
.mk-pick .m{font-size:12px;color:var(--ink-2)}.mk-gh{font-size:12px;font-weight:600;color:var(--ink-3);padding:10px 8px 2px}
.mk-studio.blank{grid-template-columns:minmax(0,1fr)}.mk-studio.blank>.mk-browse,.mk-studio.blank>.mk-props{display:none}.mk-studio.blank>.mk-stage{position:static;max-height:none}
.mk-start{display:grid;margin-top:var(--s-3);gap:var(--s-4);width:100%;max-width:760px}.mk-start-t{margin:0;font:700 22px/1.2 var(--font);letter-spacing:-.02em}
.mk-start-2{display:grid;grid-template-columns:1fr 1fr;gap:var(--s-4)}@media (max-width:1100px){.mk-start-2{grid-template-columns:1fr}}
.mk-rules{list-style:none;margin:0;padding:0;display:grid;gap:6px}.mk-rules li{display:flex;gap:8px;align-items:flex-start}.mk-rules li.pass .ic{color:var(--ok)}.mk-rules li.warn .ic{color:var(--warn)}.mk-rules li.fail .ic{color:var(--bad)}
.mk-check:not(:empty){padding:var(--s-3);border-radius:var(--r-2);background:var(--surface-2)}
.mk-way{display:grid;gap:var(--s-3);align-content:start;padding:var(--s-5);border-radius:var(--r-4);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow-card)}
.mk-way.hero{background:linear-gradient(180deg,var(--signal-wash),var(--surface) 70%)}
.mk-way-h{display:flex;gap:var(--s-3);align-items:flex-start}.mk-way-h h3{margin:0 0 2px;font:650 16px var(--font)}.mk-way-h p{margin:0;font-size:13.5px}
.mk-way-h .ico{flex:none;width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:var(--surface-2);color:var(--ink)}
.mk-way.hero .ico{background:var(--signal);color:var(--on-signal)}
.mk-way .row>input[type=url]{flex:1;min-width:0}.mk-way .row.wrap{flex-wrap:wrap}
.mk-frames{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}.mk-frames img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:6px}
.mk-stage{display:grid;gap:var(--s-3);justify-items:center;align-content:start}
.mk-player{display:grid;gap:10px;width:min(100%,calc((100vh - 330px)*9/16),400px)}
.mk-frame{position:relative;width:100%;aspect-ratio:9/16;border-radius:var(--r-3);overflow:hidden;background:#141518;box-shadow:var(--shadow-2)}
.mk-frame img,.mk-frame video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.mk-frame[role=button]{cursor:pointer}
.mk-draft{position:absolute;inset:0;container-type:size;display:grid;grid-template-rows:auto 1fr auto;gap:4%;padding:14% 8%;background:#141518;color:#fff;text-align:center;font-family:var(--display)}
.mk-draft .hb{justify-self:center;background:#fff;color:#111;padding:.3em .6em;border-radius:.3em;font-weight:700;font-size:3.4cqh;line-height:1.2}
.mk-draft .tx{align-self:center;font-weight:700;font-size:4.4cqh;line-height:1.15;text-wrap:balance;overflow-wrap:break-word;text-shadow:0 .15cqh 0 #000}
.mk-draft .sy{font:2.4cqh/1.35 var(--font);color:rgb(255 255 255/.8)}
.mk-draft .lb{position:absolute;left:8px;top:8px;font:600 11px var(--font);color:rgb(255 255 255/.7)}
.mk-tr{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:var(--s-3);align-items:center}
.mk-play{width:38px;height:38px;border-radius:50%;border:0;background:var(--ink);color:var(--surface);display:grid;place-items:center;cursor:pointer}
.mk-play:hover{filter:brightness(1.15)}.mk-pause{width:4px;height:14px;background:currentColor;box-shadow:7px 0 currentColor;margin-right:7px;border-radius:1px}
.mk-tl{width:100%}.mk-tl .seg-cut{background:var(--line-2);cursor:pointer;display:grid;place-items:center;font:11px var(--mono);color:var(--ink-2);overflow:hidden}
.mk-tl .seg-cut:hover{background:var(--ink-3);color:var(--surface)}.mk-tl .seg-cut.on{background:var(--ink);color:var(--surface)}
.mk-stage .notice{width:100%}
.mk-beats{list-style:none;margin:0;padding:0;display:grid;gap:2px}
.mk-beat{display:grid;grid-template-columns:20px minmax(0,1fr) auto;gap:8px;align-items:center;padding:6px 8px;border-radius:var(--r-1);cursor:pointer}
.mk-beat:hover{background:var(--line)}.mk-beat[aria-selected=true]{background:var(--surface-2)}.mk-beat .n{font:12px var(--mono);color:var(--ink-3)}
.mk-edit{display:grid;gap:var(--s-3);padding:var(--s-3);background:var(--surface-2);border-radius:var(--r-2);margin:2px 0 6px}
.mk-edit .input,.mk-edit .textarea,.mk-edit .select{background:var(--surface)}
.mk-2{display:grid;grid-template-columns:1fr 1fr;gap:var(--s-3)}.mk-props .textarea{min-height:60px}
.mk-go{display:grid;gap:var(--s-3);padding:var(--s-4);background:var(--surface-2);border-radius:var(--r-2)}
.mk-go .btn.primary{min-height:44px;font-size:15px}
.mk-prog.det .meter i{animation:none;margin:0;width:calc(var(--v)*100%)}
.mk-prog{display:grid;gap:6px}.mk-prog .meter i{width:35%;animation:mk-ind 1.2s ease-in-out infinite alternate}
@keyframes mk-ind{from{margin-left:0}to{margin-left:65%}}
.mk-sec{border-top:1px solid var(--line);padding:var(--s-3) 0}
.mk-sec>summary{display:flex;align-items:center;justify-content:space-between;cursor:pointer;list-style:none;font:600 14px var(--display);min-height:28px;border-radius:var(--r-1)}
.mk-sec>summary::-webkit-details-marker{display:none}
.mk-sec>summary::after{content:"";width:7px;height:7px;border-right:2px solid var(--ink-3);border-bottom:2px solid var(--ink-3);transform:rotate(45deg);margin-right:4px;transition:transform var(--dur-fast)}
.mk-sec[open]>summary::after{transform:rotate(-135deg)}
.mk-sec>.bd{display:grid;gap:var(--s-3);padding-top:var(--s-3)}
.mk-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:var(--s-5) var(--s-4)}
.mk-grid.wide{grid-template-columns:repeat(auto-fill,minmax(270px,1fr))}
.mk-card{display:grid;gap:8px;align-content:start;min-width:0;text-align:left;border:0;padding:0;background:none;color:inherit;font:inherit}
button.mk-card,a.mk-card{cursor:pointer}a.mk-card{text-decoration:none}
.mk-vis{position:relative;aspect-ratio:9/16;border-radius:var(--r-2);overflow:hidden;background:#141518;box-shadow:var(--shadow-1);transition:transform var(--dur-fast) var(--ease-enter),box-shadow var(--dur-fast),filter var(--dur-fast)}
.mk-grid.wide .mk-vis{aspect-ratio:16/9}
.mk-card:hover .mk-vis,.mk-card:focus-within .mk-vis,button.mk-card:focus-visible .mk-vis{box-shadow:var(--shadow-2);transform:translateY(-2px)}
.mk-vis>img,.mk-vis>video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.mk-vis>video.lp{opacity:0;transition:opacity var(--dur-fast)}.mk-vis>video.lp.on{opacity:1}
.mk-card.off .mk-vis{filter:grayscale(.7) opacity(.65)}
.mk-snd{position:absolute;right:8px;bottom:8px;z-index:2;width:34px;height:34px;border-radius:50%;border:0;background:rgb(0 0 0/.7);color:#fff;display:grid;place-items:center;cursor:pointer}
.mk-snd[aria-pressed=true]{background:var(--signal);color:var(--on-signal)}
.mk-st{position:absolute;top:8px;left:8px;z-index:2;display:inline-flex;align-items:center;gap:6px;padding:2px 10px 2px 8px;border-radius:99px;background:rgb(0 0 0/.72);color:#fff;font-size:12px;font-weight:600}
.mk-st .dot.info{background:var(--info)}.mk-st.r{left:auto;right:8px}
.mk-card .nm{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}.mk-card .nm b{font-size:14px}
.mk-card .ds{color:var(--ink-2);font-size:12.5px}
.mk-tags{display:flex;gap:4px;flex-wrap:wrap}.mk-tag{font-size:11.5px;line-height:18px;padding:0 8px;border-radius:99px;background:var(--surface-2);color:var(--ink-2);border:1px solid var(--line)}
.mk-tag.ok{color:var(--ok)}
.mk-mix{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--s-3)}
.mk-mixc{display:grid;gap:6px;text-align:left;padding:var(--s-4);border:1px solid var(--line-2);border-radius:var(--r-2);background:var(--surface);cursor:pointer}
.mk-mixc:hover{border-color:var(--ink-3)}.mk-mixc[aria-checked=true]{border-color:var(--ink);box-shadow:inset 0 0 0 1px var(--ink);background:var(--surface-2)}
.mk-mixc b{font:600 15px var(--display)}.mk-mixc span{color:var(--ink-2);font-size:13px}
@media (max-width:760px){.mk-mix{grid-template-columns:1fr}}
.mk-empty{display:grid;justify-items:center;text-align:center;gap:var(--s-3);padding:var(--s-7) var(--s-4);margin:0 auto;max-width:46ch}
.mk-empty .ico{width:64px;height:64px;border-radius:50%;background:var(--surface-2);display:grid;place-items:center;color:var(--ink-2)}
.mk-empty .ico .ic{width:28px;height:28px}.mk-empty h3{margin:0;font:600 18px var(--display)}.mk-empty p{margin:0;color:var(--ink-2)}
.mk-acc{display:grid;grid-template-columns:140px minmax(0,1fr) auto auto;gap:var(--s-3);align-items:center}
.mk-sheet{display:grid;grid-template-columns:260px minmax(0,1fr);gap:var(--s-5)}
.mk-dl{display:grid;grid-template-columns:100px minmax(0,1fr);gap:6px 12px;margin:0;font-size:13.5px}.mk-dl dt{color:var(--ink-2)}.mk-dl dd{margin:0;overflow-wrap:anywhere}
.mk-cv .th{position:relative;aspect-ratio:16/9;border-radius:var(--r-1);overflow:hidden;background:var(--surface-3);display:grid;place-items:center;color:var(--ink-2);font-size:12.5px}
.mk-cv .th img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.mk-box{position:relative;user-select:none;background:#141518;border-radius:var(--r-1);overflow:hidden;aspect-ratio:16/9}
.mk-box video,.mk-box img{width:100%;height:100%;object-fit:contain;display:block;pointer-events:none}
.mk-box i{position:absolute;border:2px solid var(--signal);background:rgb(255 216 77/.15)}
.mk-table tr{cursor:pointer}
.mk-player .seg{display:flex}.mk-player .seg button{flex:1;padding:4px 6px}
.mk-frame .mk-vis{position:absolute;inset:0;aspect-ratio:auto;border-radius:0;box-shadow:none}
.mk-card .t{font-weight:600;font-size:13.5px}.mk-card .m{color:var(--ink-2);font-size:12.5px}
.mk-cv .nm,.mk-cv b{font-size:14px}.mk-cv .input{min-height:32px}
@media (max-width:900px){.mk-sheet{grid-template-columns:1fr}}`;
  const css = () => document.getElementById("css-make") || document.head.append(h("style", { id: "css-make" }, CSS));

  const api = {
    cat: () => C.api("/api/make/catalog"),
    reels: (q = {}) => C.api("/api/make/reels?" + new URLSearchParams(q)),
    reel: (id) => C.api(`/api/make/reels/${id}`),
    create: (a) => C.api("/api/make/reels", a),
    save: (id, p) => C.api(`/api/make/reels/${id}`, p),
    dup: (id) => C.api(`/api/make/reels/${id}/duplicate`, {}),
    del: (id) => C.api(`/api/make/reels/${id}`, { confirm: true }, "DELETE"),
  };
  const title = (r) => r.title || r.hook || "Untitled reel";
  const badge = (s) => { const [t, k] = STATUS[s] || [s || "Draft", ""]; return h("span", { class: "badge " + k }, t); };
  const sect = (t, tools, ...kids) => h("section", { class: "section" }, h("header", {}, h("h2", {}, t), tools ? h("div", { class: "tools" }, tools) : null), ...kids);
  const fld = (label, ctl, hint) => h("label", { class: "field" }, h("span", {}, label), ctl, hint ? h("small", {}, hint) : null);
  const seg = (opts, cur, pick, label) => {
    const el = h("div", { class: "seg", role: "tablist", "aria-label": label }, opts.map(([v, t]) => h("button", { role: "tab", "aria-selected": String(v === cur),
      on: { click: () => { el.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-selected", String(opts[i][0] === v))); pick(v); } } }, t)));
    return el;
  };
  const sw = (on, label, change, disabled) => h("label", { class: "switch" }, h("input", { type: "checkbox", checked: !!on, disabled, on: { change: (e) => change(e.target.checked) } }), h("span", {}), label);
  const note = (kind, text) => h("div", { class: "notice " + kind }, C.icon(kind === "info" ? "info" : "warning"), h("div", {}, text));
  const empty = (icon, t, p, ...acts) => h("div", { class: "mk-empty" }, h("div", { class: "ico" }, C.icon(icon)), h("h3", {}, t), h("p", {}, p), acts.length ? h("div", { class: "row", style: { justifyContent: "center" } }, acts) : null);
  const showFile = (p) => (window.cliprione?.showFile ? window.cliprione.showFile(p) : C.toast(p ? `File: ${p}` : "Nothing rendered yet"));
  const draft = (text, opts = {}) => h("div", { class: "mk-draft", "aria-label": "Draft view: " + (text || "") },
    opts.label ? h("span", { class: "lb" }, opts.label) : null, opts.hook ? h("div", { class: "hb" }, opts.hook) : h("div"),
    h("div", { class: "tx" }, text || "Empty beat"), h("div", { class: "sy" }, opts.say || ""));
  const RM = matchMedia("(prefers-reduced-motion: reduce)");
  let live = null;
  const hush = () => { if (live) { live.pause(); live.classList.remove("on"); live = null; } };
  const vis = (poster, loop, name, { sound = true, kids = [] } = {}) => {
    let v, snd = false;
    const sb = h("button", { class: "mk-snd", "aria-pressed": "false", "aria-label": `Sound on for ${name}`, hidden: !loop, on: { click: () => { snd = !snd; sb.setAttribute("aria-pressed", String(snd)); sb.replaceChildren(C.icon(snd ? "speaker_2" : "speaker_mute", "sm")); if (v) v.muted = !snd; if (snd) go(true); } } }, C.icon("speaker_mute", "sm"));
    const box = h("div", { class: "mk-vis" }, poster, ...kids, sound ? sb : null);
    const go = (force) => {
      if (!loop || (RM.matches && !force)) return;
      if (!v) { v = h("video", { class: "lp", src: C.media(loop), muted: true, loop: true, playsInline: true, preload: "none", "aria-hidden": "true" }); v.addEventListener("playing", () => v.classList.add("on")); v.addEventListener("error", () => { v.remove(); v = null; sb.hidden = true; }, { once: true }); box.insertBefore(v, poster.nextSibling); }
      if (live && live !== v) hush();
      v.muted = !snd; live = v; v.play().catch(() => {});
    };
    const off = (e) => { if (e?.relatedTarget && box.parentNode?.contains(e.relatedTarget)) return; if (v) { v.pause(); v.classList.remove("on"); } if (live === v) live = null; };
    return { box, go, off };
  };
  const hover = (card, o) => { card.addEventListener("mouseenter", () => o.go()); card.addEventListener("focusin", () => o.go()); card.addEventListener("mouseleave", () => o.off()); card.addEventListener("focusout", (e) => o.off(e)); return card; };
  const vbadge = (s, text) => h("span", { class: "mk-st" }, h("i", { class: "dot " + ({ ok: "ok", warn: "warn", info: "info", bad: "bad" }[s] || "") }), text);
  const kindName = (k) => (KIND.find((x) => x[0] === k) || [0, k])[1];
  const poster = (s) => s.still ? h("img", { src: C.media(s.still), alt: "", loading: "lazy" }) : draft(s.example?.hook || s.sample, { label: s.name });
  const picture = (r) => r.cover ? h("img", { src: C.media(r.cover, r.updated), alt: "", loading: "lazy" })
    : r.video ? h("video", { src: C.media(r.video, r.updated) + "#t=1", muted: true, preload: "metadata" }) : draft(r.hook || r.beats?.[0]?.text, {});
  const stayed = (v) => (v == null ? "" : v <= 1 ? C.fmt.pct(v) : Math.round(v) + "%");
  const loading = (root) => root.append(h("div", { class: "stack" }, [1, 2, 3].map(() => h("div", { class: "skeleton", style: { height: "48px" } }))));
  const fail = (root, e) => C.clear(root, note("bad", `Make could not load: ${e.message}. Check that the engine is running, then reload.`));
  const stills = (o) => (Array.isArray(o) ? o : o?.stills || o?.frames || o?.images || [])
    .map((s) => (typeof s === "string" ? { path: s, t: null } : { path: s.path || s.file || s.image, t: s.t ?? s.time ?? null })).filter((s) => s.path);
  const outPath = (o, ...keys) => (typeof o === "string" ? null : keys.map((k) => o?.[k]).find((x) => typeof x === "string"));

  // ---------- Studio ----------
  async function studio(ctx) {
    css();
    let cat, reels, reel = null, sel = 0, mode = "draft", frames = [], warns = [], q = "", tab = "start", saved = "Saved", timer, clock = 0, tick = 0, vid = null, rendering = false;
    const pending = new Set();
    const el = { browse: h("aside", { class: "mk-col mk-browse", "aria-label": "Start from or open a reel" }),
      stage: h("section", { class: "mk-col mk-stage", "aria-label": "Preview" }), props: h("section", { class: "mk-col mk-props", "aria-label": "Reel properties" }) };
    ctx.root.append(h("div", { class: "mk-studio" }, el.browse, el.stage, el.props));
    loading(el.stage);
    try { [cat, reels] = await Promise.all([api.cat(), api.reels()]); } catch (e) { return fail(el.stage, e); }
    const can = (t) => cat.tools.includes(t);
    const styleOf = (id) => cat.styles.find((s) => s.id === id) || {};
    const beats = () => reel.beats || (reel.beats = []);
    const starts = () => { let t = 0; return beats().map((b) => ((t += b.seconds), t - b.seconds)); };
    const stale = () => reel?.video && ["draft", "needs_hook"].includes(reel.status);
    window.addEventListener("hashchange", () => { flush(); clearInterval(tick); hush(); }, { once: true });

    function touch(...keys) {
      keys.forEach((k) => pending.add(k));
      setSaved("Saving…");
      clearTimeout(timer);
      timer = setTimeout(flush, 600);
      preview();
    }
    async function flush() {
      clearTimeout(timer);
      if (!reel || !pending.size) return;
      const patch = {};
      pending.forEach((k) => (patch[k] = reel[k]));
      pending.clear();
      try {
        const r = await api.save(reel.id, patch);
        Object.assign(reel, { status: r.status, updated: r.updated, duration: r.duration, preset: r.preset, credit: r.credit || reel.credit });
        const i = reels.findIndex((x) => x.id === r.id);
        if (i >= 0) reels[i] = r;
        setSaved("Saved");
      } catch (e) { setSaved("Not saved"); C.toast(`Not saved: ${e.message}`, "bad"); }
    }
    function setSaved(t) { saved = t; if (reel) ctx.bar.sub(`${title(reel)} · ${(STATUS[reel.status] || ["Draft"])[0]} · ${saved}`); }

    async function open(id) {
      await flush();
      try { reel = await api.reel(id); } catch (e) { C.toast(e.message, "bad"); reel = null; }
      sel = 0; frames = stills(reel?.stills); warns = [];
      mode = reel?.video && !stale() ? "video" : frames.length ? "stills" : styleOf(reel?.style).still ? "style" : "draft";
      clock = 0;
      if (reel) history.replaceState(null, "", "#/studio?id=" + reel.id);
      draw();
    }
    async function start(args, done) {
      try {
        const r = await api.create(args);
        reels.unshift(r); done?.(); await open(r.id); C.toast("Reel started");
      } catch (e) { C.toast(e.message, "bad"); }
    }
    function draw() { bar(); C.clear(el.browse, browse()); stage(); props(); }

    function bar() {
      const browseBtn = h("button", { class: "btn mk-narrow", on: { click: () => C.sheet("Start from or open", (b, close) => b.append(browse(close))) } }, C.icon("search"), "Browse");
      if (!reel) { ctx.bar.sub("Make a reel from a format or a style"); return ctx.bar.tools(browseBtn); }
      const ib = (icon, label, fn, dis) => h("button", { class: "btn quiet icon", "aria-label": label, title: label, disabled: dis, on: { click: fn } }, C.icon(icon));
      ctx.bar.tools(browseBtn,
        ib("copy", "Duplicate", async () => { await flush(); const r = await C.act(null, () => api.dup(reel.id), "Copied"); if (r) { reels.unshift(r); open(r.id); } }),
        ib("delete", "Delete reel", remove),
        ib("folder_open", "Show file", () => showFile(reel.video), !reel.video));
      setSaved(saved);
    }
    async function remove() {
      if (!(await C.confirm("Delete this reel?", `"${title(reel)}" is removed from Cliprione. Rendered files stay on disk.`, "Delete reel", true))) return;
      pending.clear();
      if (!(await C.act(null, () => api.del(reel.id), "Reel deleted"))) return;
      reels = reels.filter((r) => r.id !== reel.id);
      reel = null;
      reels[0] ? open(reels[0].id) : draw();
    }
    async function render(btn, square) {
      await flush();
      rendering = true; progress();
      await C.act(btn, async () => {
        const out = await C.tool("render_reel", { id: reel.id, shape: square ? "square" : "vertical" });
        const p = outPath(out, square ? "square" : "video", "path", "file");
        if (p && reel[square ? "square" : "video"] !== p) await api.save(reel.id, square ? { square: p } : { video: p, status: "rendered" });
        C.toast(p ? "Rendered" : typeof out === "string" ? out.slice(0, 160) : "Render started; the reel updates when it is done");
        await open(reel.id);
      });
      rendering = false; progress();
    }
    function progress() {
      if (!parts.prog) return;
      const j = C.jobs?.render || {}, on = rendering || !!j.name;
      parts.prog.hidden = !on;
      const line = ((j.log || []).at(-1) || "").replace(/^\d\d:\d\d /, ""), pct = /(\d+)%/.exec(line);
      parts.prog.classList.toggle("det", !!pct); parts.prog.style.setProperty("--v", pct ? pct[1] / 100 : 0);
      if (on) parts.progText.textContent = line || "Rendering, this takes a minute";
    }
    ctx.on((e) => e || progress());
    ctx.every(3000, async () => { // a render running in the background: pick up the new file when it lands
      if (!reel || reel.status !== "rendering") return;
      const r = await api.reel(reel.id).catch(() => null);
      if (r && (r.status !== reel.status || r.video !== reel.video)) open(reel.id);
    });

    function browse(done) {
      const list = h("div", { class: "stack", style: { gap: "2px" } });
      const pick = (t, m, fn, cur, th) => h("button", { class: "mk-pick", "aria-current": String(!!cur), on: { click: fn } }, h("span", { class: "th" }, th),
        h("span", { class: "tx" }, h("span", { class: "ellipsis" }, t), m ? h("span", { class: "m ellipsis" }, m) : null));
      const img = (p) => h("img", { src: C.media(p), alt: "", loading: "lazy" });
      const fill = () => {
        const f = (s) => !q || s.toLowerCase().includes(q.toLowerCase());
        if (tab === "start") {
          const fm = cat.formats.filter((x) => f(x.name + x.description)), st = cat.styles.filter((s) => f(s.name + s.description)).sort((a, b) => b.enabled - a.enabled);
          C.clear(list, h("div", { class: "mk-gh" }, "Formats"), ...fm.map((x) => pick(x.name, `${x.length[0]}–${x.length[1]} s · ${x.beats.length} beats`, () => start({ format: x.id }, done), false, styleOf(x.style).still ? img(styleOf(x.style).still) : C.icon("text_bullet_list_ltr", "sm"))),
            h("div", { class: "mk-gh" }, "Styles"), ...st.map((s) => pick(s.name, (s.enabled ? "" : "Off · ") + (s.installed ? kindName(s.kind) : "not installed"), () => start({ style: s.id }, done), false, s.still ? img(s.still) : C.icon("paint_brush", "sm"))));
        } else {
          const rs = reels.filter((r) => f(title(r) + (r.caption || "")));
          C.clear(list, ...(rs.length ? rs.map((r) => pick(title(r), `${(STATUS[r.status] || [r.status])[0]} · ${styleOf(r.style).name || r.style}`, () => (done?.(), open(r.id)), r.id === reel?.id, r.cover ? img(r.cover) : C.icon("video_clip", "sm")))
            : [h("p", { class: "hint", style: { padding: "8px 10px" } }, reels.length ? "No reel matches." : "No reels yet. Start one from a format or a style.")]));
        }
      };
      const box = h("div", { class: "stack", style: { gap: "10px" } },
        h("input", { class: "input", type: "search", placeholder: "Search", "aria-label": "Search formats, styles and reels", value: q, on: { input: (e) => ((q = e.target.value), fill()) } }),
        seg([["start", "Start from"], ["reels", `Reels ${reels.length}`]], tab, (v) => { tab = v; C.clear(box.parentNode === el.browse ? el.browse : box.parentNode, ...[browse(done)]); }, "List"), list);
      fill();
      return box;
    }

    const parts = {};
    let tp;
    const total = () => beats().reduce((a, x) => a + x.seconds, 0);
    const dur = () => (vid && isFinite(vid.duration) ? vid.duration : total());
    const playing = () => (vid ? !vid.paused : !!tick);
    const beatAt = (t) => Math.max(0, starts().findLastIndex((x) => x <= t + 0.001));
    function show(t) {
      if (!tp) return;
      const on = playing();
      tp.rng.max = dur() || 1; tp.rng.value = t; tp.tm.textContent = `${C.fmt.dur(t)} / ${C.fmt.dur(dur())}`;
      tp.bt.setAttribute("aria-label", on ? "Pause" : "Play"); tp.bt.replaceChildren(on ? h("span", { class: "mk-pause" }) : C.icon("play"));
    }
    function setT(t) { clock = t; show(t); const i = beatAt(t); if (i !== sel) { sel = i; preview(); beatsList(); } else timeline(t); }
    function seek(t) { if (vid) vid.currentTime = t; setT(t); }
    function jump(i, focus) { sel = i; clock = starts()[i] || 0; if (vid) vid.currentTime = clock; show(clock); preview(); beatsList(focus); }
    function toggle() {
      if (vid) return vid.paused ? vid.play() : vid.pause();
      if (tick) { clearInterval(tick); tick = 0; return show(clock); }
      if (clock >= total() - 0.05) clock = 0;
      tick = setInterval(() => { clock += 0.1; if (clock >= total()) { clearInterval(tick); tick = 0; clock = total(); } setT(clock); }, 100);
      show(clock);
    }
    // the first screen of Studio: three ways in, each one step
    function startPanel() {
      const url = h("input", { class: "input", type: "url", placeholder: "Paste a Twitch, Kick or YouTube link", "aria-label": "Clip link", autofocus: !!ctx.params.clip });
      const hook = h("input", { class: "input", type: "text", maxLength: 60, placeholder: "Hook on screen, 2-7 words (the AI writes one if empty)", "aria-label": "Hook" });
      const from = h("input", { class: "input", type: "number", min: 0, step: 1, placeholder: "Start s", "aria-label": "Start at second (YouTube)", style: { width: "92px" } });
      const out = h("div", { class: "mk-clipout" });
      const go = h("button", { class: "btn primary lg", type: "submit" }, C.icon("cut"), "Make clip reel");
      const clipForm = h("form", { class: "mk-way hero", on: { submit: async (e) => {
        e.preventDefault();
        if (!url.value.trim()) return url.focus();
        C.clear(out, h("p", { class: "hint" }, "Downloading and captioning the clip. This takes 20-60 seconds…"));
        const c = await C.act(go, () => C.tool("save_clip", { url: url.value.trim(), ...(from.value ? { start: +from.value } : {}) }));
        if (!c) return C.clear(out);
        C.clear(out, h("div", { class: "mk-frames" }, (c.frames || []).slice(0, 4).map((f) => h("img", { src: C.media(f.path || f), alt: "" }))),
          h("p", { class: "hint" }, `${c.streamer || "Clip"} · ${Math.round(c.seconds)} s · ${c.cam ? "webcam found, it goes on top" : "no webcam, full frame"}`));
        const r = await C.act(go, () => C.tool("make_clip_reel", { clip: c.clip, ...(hook.value.trim() ? { hook: hook.value.trim() } : {}) }));
        if (!r) return;
        C.sound("send");
        if (!r.started) return out.append(h("p", { class: "hint" }, "Saved. Add a hook in Library to render it."));
        // stay on this screen: count up while it renders, then play the reel right here
        const t0 = Date.now(), wait = h("p", { class: "hint" }, "Rendering your reel…");
        out.append(wait);
        go.disabled = true;
        for (;;) {
          await new Promise((ok) => setTimeout(ok, 3000));
          if (!document.body.contains(out)) return;
          const g = await C.tool("get_reel", { id: r.reel }).catch(() => null), st = g?.status || g?.reel?.status;
          const video = g?.video || g?.reel?.video;
          if (st === "rendered" && video) {
            go.disabled = false; wait.remove();
            out.append(h("div", { class: "mk-done" }, h("video", { src: C.media(video, Date.now()), controls: true, autoplay: true, loop: true, playsinline: true }),
              h("div", {}, h("h3", {}, "Your reel is ready"), h("p", { class: "muted" }, `${r.hook} · rendered in ${Math.round((Date.now() - t0) / 1000)} s`),
                h("div", { class: "row" }, window.cliprione && h("button", { class: "btn primary", type: "button", on: { click: () => window.cliprione.showFile(video) } }, C.icon("folder_open"), "Show the MP4"),
                  h("button", { class: "btn", type: "button", on: { click: () => C.go("library") } }, "Open in My reels"),
                  h("button", { class: "btn", type: "button", on: { click: () => C.go("accounts") } }, "Post it")))));
            return;
          }
          if (st && st !== "rendering" && st !== "queued") { go.disabled = false; wait.textContent = `Render stopped (${st}). Open it in My reels to see why.`; return; }
          wait.textContent = `Rendering your reel… ${Math.round((Date.now() - t0) / 1000)} s (usually about 90 s)`;
        }
      } } },
        h("div", { class: "mk-way-h" }, h("span", { class: "ico" }, C.icon("cut")), h("div", {}, h("h3", {}, "Clip a stream"), h("p", { class: "muted" }, "Webcam on top, gameplay below, word captions and a hook. The streamer is credited."))),
        h("div", { class: "row" }, url, from), hook, h("div", { class: "row" }, go), out);
      const fmt = h("div", { class: "mk-way" },
        h("div", { class: "mk-way-h" }, h("span", { class: "ico" }, C.icon("text_bullet_list_ltr")), h("div", {}, h("h3", {}, "Write a reel"), h("p", { class: "muted" }, "Pick a structure. Cliprione lays out the beats; you or the AI fill the lines."))),
        h("div", { class: "row wrap" }, cat.formats.slice(0, 6).map((f) => h("button", { class: "btn", on: { click: () => start({ format: f.id }) } }, f.name)),
          h("button", { class: "btn quiet", on: { click: () => C.sheet("Start from a format or style", (b, close) => b.append(browse(close)), { wide: true }) } }, "All formats and styles")));
      const ai = h("div", { class: "mk-way" },
        h("div", { class: "mk-way-h" }, h("span", { class: "ico" }, C.icon("sparkle")), h("div", {}, h("h3", {}, "Let the AI make it"), h("p", { class: "muted" }, "It reads your brief and today's trends, then makes, checks and queues reels."))),
        h("div", { class: "row wrap" }, h("button", { class: "btn", on: { click: () => C.go("assistant", { ask: "Make 2 reels from today's best stream clips and queue them" }) } }, "Make 2 clip reels"),
          h("button", { class: "btn", on: { click: () => C.go("trends") } }, "See what's trending")));
      return h("div", { class: "mk-start" }, h("h2", { class: "mk-start-t" }, "What are we making?"), clipForm, h("div", { class: "mk-start-2" }, fmt, ai));
    }
    function stage() {
      clearInterval(tick); tick = 0; vid = null; hush();
      ctx.root.firstChild.classList.toggle("blank", !reel);
      if (!reel) {
        return C.clear(el.stage, startPanel());
      }
      const st = styleOf(reel.style), modes = [];
      if (reel.video) modes.push(["video", "Video"]);
      if (frames.length) modes.push(["stills", "Stills"]);
      if (st.still) modes.push(["style", "Style"]);
      modes.push(["draft", "Draft"]);
      if (!modes.some((m) => m[0] === mode)) mode = modes[0][0];
      parts.frame = h("div", { class: "mk-frame", role: mode === "style" ? null : "button", tabindex: mode === "style" ? null : 0, "aria-label": "Play or pause the preview",
        on: { click: () => mode !== "style" && toggle(), keydown: (e) => { if (mode !== "style" && e.target === parts.frame && (e.key === " " || e.key === "Enter")) { e.preventDefault(); toggle(); } } } });
      parts.tl = h("div", { class: "mk-tl" });
      parts.info = h("div", { class: "hint", style: { textAlign: "center" } });
      parts.notes = h("div", { class: "stack", style: { width: "100%", gap: "8px" } });
      tp = { bt: h("button", { class: "mk-play", on: { click: toggle } }), rng: h("input", { type: "range", min: 0, max: 1, step: 0.05, value: 0, "aria-label": "Position", on: { input: (e) => seek(Number(e.target.value)) } }), tm: h("span", { class: "tc hint" }) };
      tp.node = h("div", { class: "mk-tr", hidden: mode === "style" }, tp.bt, tp.rng, tp.tm);
      C.clear(el.stage, h("div", { class: "mk-player" }, modes.length > 1 ? seg(modes, mode, (v) => { mode = v; stage(); }, "Preview") : null, parts.frame, tp.node, parts.tl, parts.info), parts.notes);
      if (mode === "video") {
        vid = h("video", { src: C.media(reel.video, reel.updated), preload: "metadata", playsInline: true, "aria-label": "Rendered reel" });
        ["timeupdate", "play", "pause", "ended", "loadedmetadata"].forEach((ev) => vid.addEventListener(ev, () => setT(vid.currentTime)));
        parts.frame.append(vid);
      }
      if (mode === "style") { const o = vis(poster(st), st.loop, st.name); parts.frame.append(o.box); o.go(); }
      preview();
    }
    function preview() {
      if (!reel || !parts.frame) return;
      const b = beats()[sel] || {}, s = starts();
      if (mode === "draft") C.clear(parts.frame, draft(b.text, { hook: sel === 0 && reel.hook && reel.hook !== b.text ? reel.hook : "", say: b.say, label: "Draft view" }));
      if (mode === "stills") {
        const mid = (s[sel] || 0) + (b.seconds || 0) / 2;
        const f = frames.some((x) => x.t != null) ? frames.reduce((a, x) => (Math.abs(x.t - mid) < Math.abs(a.t - mid) ? x : a)) : frames[Math.round((sel * (frames.length - 1)) / Math.max(1, beats().length - 1))];
        C.clear(parts.frame, h("img", { src: C.media(f.path), alt: `Still at beat ${sel + 1}` }));
      }
      timeline(playing() ? clock : undefined);
      show(clock);
      C.clear(parts.info, beats().length ? `Beat ${sel + 1} of ${beats().length} · ${C.fmt.tc(s[sel])} – ${C.fmt.tc((s[sel] || 0) + (b.seconds || 0))}` : "No beats yet");
      const ph = beats().filter((x) => /\[[^\]]+\]/.test(x.text)).length, st = styleOf(reel.style);
      C.clear(parts.notes,
        !can("render_reel") ? note("info", `${NO_RENDER} The draft view shows each beat's text; Preview frames and Render turn on once it is.`) : null,
        can("render_reel") && st.id && !st.installed ? note("warn", `No renderer has the ${st.name} style yet. Pick another style or wait for it.`) : null,
        reel.status === "needs_hook" ? note("warn", "This reel needs a hook: the first line people see.") : null,
        ph ? note("warn", `${ph} beat${ph > 1 ? "s" : ""} still hold [placeholders] from the format. Replace them before rendering.`) : null,
        stale() ? note("info", "Edited since the last render. Render again to update the video.") : null,
        reel.style === "clip" && !reel.credit ? note("warn", "Clips must name the streamer: add the credit.") : null,
        ...warns.map((w) => note("warn", w)));
    }
    function timeline(at) {
      const s = starts(), tot = Math.max(1, total());
      const tl = C.timeline(beats().map((b, i) => [s[i] + 0.04, s[i] + b.seconds - 0.04]), tot, { playhead: at ?? s[sel] ?? 0 });
      tl.querySelectorAll(".seg-cut").forEach((x, i) => {
        Object.assign(x, { tabIndex: 0, textContent: i + 1, title: beats()[i].text });
        x.setAttribute("role", "button"); x.setAttribute("aria-label", `Beat ${i + 1}: ${beats()[i].text}`);
        x.classList.toggle("on", i === sel);
        x.addEventListener("click", () => jump(i));
        x.addEventListener("keydown", (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), jump(i)));
      });
      tl.append(h("div", { class: "ticks" }, h("span", {}, "0:00"), h("span", {}, C.fmt.dur(tot))));
      C.clear(parts.tl, tl);
    }
    async function previewFrames(btn) {
      await flush();
      const out = await C.act(btn, () => C.tool("preview_reel", { id: reel.id }));
      if (!out) return;
      frames = stills(out);
      warns = (out.warnings || []).map((w) => (typeof w === "string" ? w : w.text || w.message || JSON.stringify(w)));
      if (frames.length) mode = "stills"; else C.toast("The preview gave no stills");
      stage();
    }

    function control(key, spec, value, set) {
      const t = spec.type || "text", label = spec.label || key.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
      const inp = (props) => h("input", { class: "input", value: value ?? "", ...props, on: { input: (e) => set(e.target.value), ...(props?.on || {}) } });
      if (t === "longtext") return fld(label, h("textarea", { class: "textarea", rows: 3, value: value ?? "", on: { input: (e) => set(e.target.value) } }), spec.help);
      if (t === "bool") return h("div", { class: "field" }, sw(value, label, set), spec.help ? h("small", {}, spec.help) : null);
      if (t === "select" && (spec.options || []).length <= 3 && (spec.options || []).every((o) => String(typeof o === "object" ? o.label : o).length < 14)) {
        const os = spec.options.map((o) => (typeof o === "object" ? [o.value, o.label] : [o, o[0].toUpperCase() + o.slice(1)]));
        return h("div", { class: "field" }, h("span", {}, label), seg(os, value, set, label), spec.help ? h("small", {}, spec.help) : null);
      }
      if (t === "select") return fld(label, h("select", { class: "select", on: { change: (e) => set(e.target.value) } },
        (spec.options || []).map((o) => { const [v, l] = typeof o === "object" ? [o.value, o.label] : [o, o]; return h("option", { value: v, selected: v === value }, l); })), spec.help);
      if (t === "color") {
        const hex = inp({ "aria-label": label + " hex", style: { width: "110px" }, on: { change: (e) => (pick.value = e.target.value) } });
        const pick = h("input", { type: "color", value: /^#[0-9a-f]{6}$/i.test(value) ? value : "#ffffff", "aria-label": label, on: { input: (e) => ((hex.value = e.target.value), set(e.target.value)) } });
        return h("div", { class: "field" }, h("span", {}, label), h("div", { class: "row" }, pick, hex), spec.help ? h("small", {}, spec.help) : null);
      }
      if (t === "number" && /^(start|end|length)$/.test(key) && srcFile()) {
        const rng = h("input", { type: "range", min: 0, max: 120, step: 0.5, value: value ?? 0, "aria-label": label }), num = h("input", { class: "input num", type: "number", step: "any", value: value ?? "", "aria-label": label + " in seconds" });
        ranges.push(rng);
        rng.addEventListener("input", () => { num.value = rng.value; set(Number(rng.value)); });
        num.addEventListener("input", () => { rng.value = num.value; set(num.value === "" ? null : Number(num.value)); });
        return h("div", { class: "field" }, h("span", {}, label), h("div", { class: "row", style: { flexWrap: "nowrap" } }, rng, num), spec.help ? h("small", {}, spec.help) : null);
      }
      if (t === "number" || t === "slider") {
        const num = (v) => (v === "" ? null : Number(v));
        if (t === "slider" || (spec.min != null && spec.max != null)) {
          const out = h("span", { class: "num" }, value ?? "");
          return h("div", { class: "field" }, h("span", {}, label, " ", out), h("input", { type: "range", min: spec.min ?? 0, max: spec.max ?? 100, step: spec.step ?? 1, value: value ?? spec.min ?? 0, "aria-label": label,
            on: { input: (e) => ((out.textContent = e.target.value), set(num(e.target.value))) } }), spec.help ? h("small", {}, spec.help) : null);
        }
        return fld(label, h("input", { class: "input", type: "number", step: spec.step ?? "any", value: value ?? "", on: { input: (e) => set(num(e.target.value)) } }), spec.help);
      }
      if (t === "file") {
        const box = inp({ placeholder: "Path to a file", "aria-label": label });
        const kind = spec.accept || (/(video|clip|source|gameplay)/.test(key) ? "video" : /(image|photo|logo|bg|background)/.test(key) ? "image" : /(audio|music|sound)/.test(key) ? "audio" : "");
        return h("div", { class: "field" }, h("span", {}, label), h("div", { class: "row", style: { flexWrap: "nowrap" } }, box,
          h("button", { class: "btn", disabled: !window.cliprione, title: window.cliprione ? "" : "Choosing files works in the Cliprione window; paste a path instead",
            on: { click: async () => { const p = await window.cliprione.pickFile(kind); if (p) { box.value = p; set(p); } } } }, "Choose…")), spec.help ? h("small", {}, spec.help) : null);
      }
      if (t === "box" || /(box|area)$/.test(key)) {
        const box = inp({ placeholder: "x,y,w,h", class: "input num", style: { width: "150px" }, "aria-label": label + " as x,y,w,h" });
        return h("div", { class: "field" }, h("span", {}, label), h("div", { class: "row" }, box,
          h("button", { class: "btn", on: { click: () => boxPicker(label, box.value, (v) => { box.value = v; set(v); }) } }, "Pick on frame")), h("small", {}, spec.help || "Pixels in the source video: left, top, width, height"));
      }
      return fld(label, inp({}), spec.help);
    }
    function boxPicker(label, value, done) {
      const src = Object.values(reel.fields || {}).find((v) => typeof v === "string" && /\.(mp4|mov|mkv|webm)$/i.test(v)) || reel.source?.file || reel.video;
      C.sheet(`Pick ${label.toLowerCase()}`, (b, close) => {
        const media = src ? h("video", { src: C.media(src) + "#t=1", muted: true, preload: "auto" }) : null;
        const area = h("div", { class: "mk-box", tabindex: 0, "aria-label": "Drag to draw the box" }, media, h("i"));
        const rect = area.querySelector("i"), out = h("span", { class: "num" });
        const W = () => media?.videoWidth || 1920, H = () => media?.videoHeight || 1080;
        let r = (value || "").split(",").map(Number); if (r.length !== 4 || r.some(isNaN)) r = [0, 0, Math.round(W() / 3), Math.round(H() / 3)];
        const show = () => { const sx = 100 / W(), sy = 100 / H(); Object.assign(rect.style, { left: r[0] * sx + "%", top: r[1] * sy + "%", width: r[2] * sx + "%", height: r[3] * sy + "%" }); out.textContent = r.join(","); };
        const at = (e) => { const b0 = area.getBoundingClientRect(); return [Math.max(0, Math.min(W(), ((e.clientX - b0.left) / b0.width) * W())), Math.max(0, Math.min(H(), ((e.clientY - b0.top) / b0.height) * H()))]; };
        let a0 = null;
        area.addEventListener("pointerdown", (e) => { a0 = at(e); area.setPointerCapture(e.pointerId); });
        area.addEventListener("pointermove", (e) => { if (!a0) return; const p = at(e); r = [Math.min(a0[0], p[0]), Math.min(a0[1], p[1]), Math.abs(p[0] - a0[0]), Math.abs(p[1] - a0[1])].map(Math.round); show(); });
        area.addEventListener("pointerup", () => (a0 = null));
        area.addEventListener("keydown", (e) => { const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (!d) return; e.preventDefault(); const k = e.shiftKey ? 2 : 0, st = Math.round(W() / 100); r[k] += d[0] * st; r[k + 1] += d[1] * st; show(); });
        media?.addEventListener("loadedmetadata", show);
        show();
        b.append(src ? null : h("p", { class: "hint" }, "No source video on this reel; the box is in 1920x1080 coordinates."), area,
          h("div", { class: "row" }, h("span", { class: "hint" }, "Drag on the frame. Arrow keys move it, Shift+arrows resize."), out,
            h("button", { class: "btn", style: { marginLeft: "auto" }, on: { click: close } }, "Cancel"),
            h("button", { class: "btn primary", on: { click: () => (done(r.join(",")), close()) } }, "Use this box")));
      }, { wide: true });
    }

    const ranges = [];
    const srcFile = () => Object.values(reel.fields || {}).find((v) => typeof v === "string" && /\.(mp4|mov|mkv|webm)$/i.test(v));
    function props() {
      if (!reel) return C.clear(el.props);
      const preset = cat.presets[reel.preset] || {}, spec = preset.fields || {};
      const set = (k) => (e) => { reel[k] = e.target.value; touch(k); };
      const text = (k, props) => h("input", { class: "input", value: reel[k] || "", ...props, on: { input: set(k) } });
      const area = (k, rows, props) => h("textarea", { class: "textarea", rows, value: reel[k] || "", ...props, on: { input: set(k) } });
      const styleSel = h("select", { class: "select", "aria-label": "Style", on: { change: (e) => { reel.style = e.target.value; reel.preset = styleOf(reel.style).preset; touch("style", "preset"); props(); stage(); } } },
        KIND.map(([k, l]) => { const ss = cat.styles.filter((s) => s.kind === k); return ss.length ? h("optgroup", { label: l }, ss.map((s) => h("option", { value: s.id, selected: s.id === reel.style }, s.name + (s.installed ? "" : " (not installed)")))) : null; }));
      const presetIds = [...new Set([...Object.keys(cat.presets), reel.preset].filter(Boolean))];
      const presetSel = h("select", { class: "select", "aria-label": "Preset", disabled: !Object.keys(cat.presets).length, on: { change: (e) => { reel.preset = e.target.value; touch("preset"); props(); } } },
        presetIds.map((p) => h("option", { value: p, selected: p === reel.preset }, (cat.presets[p]?.name || p) + (cat.presets[p] ? "" : " (not installed)"))));
      const fieldKeys = [...new Set([...Object.keys(spec), ...Object.keys(reel.fields || {})])];
      const hs = cat.hook_styles[reel.hook_style];
      const tagCount = h("small", {}, `${(reel.hashtags || []).length} tags; 3 to 5 that fit work best`), capCount = h("small", {}, `${(reel.caption || "").length} / 2,200`);
      const v = reel.voice || {}, speedOut = h("span", { class: "num" }, (v.speed || 1).toFixed(2));
      const setVoice = (k, x) => { reel.voice = { ...(reel.voice || {}), [k]: x }; if (!reel.voice.engine && !reel.voice.voice) reel.voice = null; touch("voice"); };
      const acc = (t, open, ...kids) => h("details", { class: "mk-sec", open }, h("summary", {}, t), h("div", { class: "bd" }, ...kids));
      const can2 = can("render_reel"), pf = srcFile();
      ranges.length = 0;
      if (pf) { const pv = h("video", { src: C.media(pf), preload: "metadata" }); pv.addEventListener("loadedmetadata", () => ranges.forEach((r) => (r.max = Math.ceil(pv.duration)))); }
      parts.beats = h("div");
      parts.prog = h("div", { class: "mk-prog", hidden: true }, h("div", { class: "meter" }, h("i")), parts.progText = h("span", { class: "hint", role: "status" }));
      C.clear(el.props,
        h("div", { class: "mk-go" },
          h("button", { class: "btn primary", disabled: !can2, title: can2 ? "" : NO_RENDER, on: { click: (e) => render(e.currentTarget, false) } }, C.icon("video_clip"), "Render MP4"),
          parts.prog,
          h("div", { class: "row" },
            h("button", { class: "btn sm", disabled: !can("preview_reel"), title: can("preview_reel") ? "A few stills from the reel" : NO_RENDER, on: { click: (e) => previewFrames(e.currentTarget) } }, "Preview frames"),
            h("button", { class: "btn sm", disabled: !can2, title: can2 ? "1080x1080 for X" : NO_RENDER, on: { click: (e) => render(e.currentTarget, true) } }, "Square for X"))),
        acc("Reel", true, fld("Title", text("title", { placeholder: reel.hook || "What this reel is" })), fld("Opening line", area("hook", 2, { placeholder: "The first line people see and hear" })),
          h("div", { class: "mk-2" }, fld("Style", styleSel), fld("Preset", presetSel)),
          cat.accounts.length ? fld("Account", h("select", { class: "select", on: { change: (e) => { reel.account = e.target.value || null; touch("account"); } } },
            h("option", { value: "" }, "No account yet"), cat.accounts.map((a) => h("option", { value: a.id, selected: a.id === reel.account }, a.handle || a.id)))) : null),
        acc("Source and framing", true, ...(fieldKeys.length ? fieldKeys.map((k) => control(k, spec[k] || {}, reel.fields?.[k] ?? spec[k]?.default, (x) => { reel.fields = { ...(reel.fields || {}), [k]: x }; touch("fields"); }))
          : [h("p", { class: "hint" }, cat.presets[reel.preset] ? "This style has no settings." : "Settings appear here once the renderer for this style is installed.")])),
        acc("Beats", true, h("div", { class: "row" }, h("button", { class: "btn sm", on: { click: () => { beats().splice(sel + 1, 0, { text: "", say: "", seconds: 2.5, visual: "", sfx: "" }); touch("beats"); jump(Math.min(sel + 1, beats().length - 1), true); } } }, C.icon("add", "sm"), "Add beat")),
          parts.beats, h("small", { class: "hint" }, "Up and down arrows pick a beat; Alt+Up and Alt+Down move it.")),
        acc("Caption and hashtags", false, h("label", { class: "field" }, h("span", {}, "Caption"), area("caption", 4, { on: { input: (e) => { reel.caption = e.target.value; capCount.textContent = `${e.target.value.length} / 2,200`; touch("caption"); } } }), capCount),
          h("label", { class: "field" }, h("span", {}, "Hashtags"), h("input", { class: "input", value: (reel.hashtags || []).join(" "), placeholder: "#gta6 #twitch",
            on: { input: (e) => { reel.hashtags = e.target.value.split(/[\s,]+/).filter(Boolean); tagCount.textContent = `${reel.hashtags.length} tags; 3 to 5 that fit work best`; touch("hashtags"); } } }), tagCount),
          fld("Cover text", text("cover_text", { placeholder: "2 to 4 big words; *word* in yellow" })),
          sw(reel.trial, "Post as a trial reel on Instagram", (x) => { reel.trial = x; touch("trial"); })),
        acc("Hook options", false, fld("Hook style", h("select", { class: "select", on: { change: (e) => { reel.hook_style = e.target.value; touch("hook_style"); props(); } } },
          Object.entries(cat.hook_styles).map(([k, x]) => h("option", { value: k, selected: k === reel.hook_style }, x.name))), hs?.how),
          h("button", { class: "btn sm", style: { justifySelf: "start" }, title: "Copies of this reel with other openings, to test which works", on: { click: (e) => variants(e.currentTarget) } }, "Try 3 other openings")),
        acc("Voice and music", false, h("div", { class: "mk-2" },
          fld("Voice", h("select", { class: "select", on: { change: (e) => setVoice("engine", e.target.value) } }, [["", "Default voice"], ["kokoro", "Kokoro"], ["edge", "Edge"], ["elevenlabs", "ElevenLabs"]].map(([k, l]) => h("option", { value: k, selected: k === (v.engine || "") }, l)))),
          fld("Music", h("select", { class: "select", on: { change: (e) => { reel.music = e.target.value; touch("music"); } } }, [["", "Style default"], ...cat.music.map((m) => [m, m === "none" ? "No music" : m[0].toUpperCase() + m.slice(1)])].map(([k, l]) => h("option", { value: k, selected: k === (reel.music || "") }, l))))),
          fld("Voice name", h("input", { class: "input", value: v.voice || "", placeholder: "Leave empty for the default", on: { input: (e) => setVoice("voice", e.target.value) } })),
          h("div", { class: "field" }, h("span", {}, "Speed ", speedOut), h("input", { type: "range", min: 0.7, max: 1.4, step: 0.05, value: v.speed || 1, "aria-label": "Voice speed",
            on: { input: (e) => { speedOut.textContent = Number(e.target.value).toFixed(2); setVoice("speed", Number(e.target.value)); } } }))),
        acc("Credit and notes", reel.style === "clip", fld("Credit", text("credit", { placeholder: "twitch.tv/streamer" }), reel.style === "clip" ? "Every clip names its streamer." : null), fld("Notes", area("notes", 2))));
      beatsList();
      progress();
    }
    function beatsList(focus) {
      if (!parts.beats || !reel) return;
      const bs = beats(), move = (d) => { const j = sel + d; if (j < 0 || j >= bs.length) return; [bs[sel], bs[j]] = [bs[j], bs[sel]]; sel = j; touch("beats"); beatsList(true); };
      const ol = h("ol", { class: "mk-beats", role: "listbox", "aria-label": "Beats" });
      bs.forEach((b, i) => {
        const li = h("li", { class: "mk-beat", role: "option", tabindex: i === sel ? 0 : -1, "aria-selected": String(i === sel),
          on: { click: () => { if (sel !== i) jump(i, true); },
            keydown: (e) => { if (e.target !== li) return; const d = { ArrowUp: -1, ArrowDown: 1 }[e.key]; if (!d) return; e.preventDefault(); if (e.altKey) move(d); else if (bs[i + d]) jump(i + d, true); } } },
          h("span", { class: "n" }, i + 1), h("span", { class: "ellipsis" }, b.text || b.say || "Empty beat"), h("span", { class: "num hint" }, `${b.seconds} s`));
        ol.append(li);
        if (i !== sel) return;
        const upd = (k, x) => { b[k] = x; touch("beats"); li.children[1].textContent = b.text || b.say || "Empty beat"; li.children[2].textContent = `${b.seconds} s`; };
        ol.append(h("li", { class: "mk-edit" },
          fld("On screen", h("textarea", { class: "textarea", rows: 2, value: b.text, on: { input: (e) => upd("text", e.target.value) } })),
          fld("Voice line", h("textarea", { class: "textarea", rows: 2, value: b.say, placeholder: "Leave empty for no voice", on: { input: (e) => upd("say", e.target.value) } })),
          h("div", { class: "mk-2" }, fld("Seconds", h("input", { class: "input", type: "number", min: 0.3, max: 60, step: 0.1, value: b.seconds, on: { change: (e) => { const x = Math.min(60, Math.max(0.3, Number(e.target.value) || 2.5)); e.target.value = x; upd("seconds", x); } } })),
            fld("Sound", h("select", { class: "select", on: { change: (e) => upd("sfx", e.target.value) } }, h("option", { value: "" }, "No sound"), cat.sfx.map((s) => h("option", { value: s, selected: s === b.sfx }, s))))),
          fld("Picture", h("input", { class: "input", value: b.visual || "", placeholder: "A clip, an image path or what to draw", on: { input: (e) => upd("visual", e.target.value) } })),
          h("div", { class: "row" },
            h("button", { class: "btn quiet icon", "aria-label": "Move beat up", disabled: i === 0, on: { click: () => move(-1) } }, C.icon("arrow_up")),
            h("button", { class: "btn quiet icon", "aria-label": "Move beat down", disabled: i === bs.length - 1, on: { click: () => move(1) } }, C.icon("arrow_down")),
            h("button", { class: "btn quiet danger sm", style: { marginLeft: "auto" }, on: { click: () => { bs.splice(i, 1); sel = Math.max(0, Math.min(sel, bs.length - 1)); touch("beats"); beatsList(true); } } }, C.icon("delete", "sm"), "Delete beat"))));
      });
      C.clear(parts.beats, bs.length ? ol : h("p", { class: "hint" }, "No beats. Add one to start."));
      if (focus) ol.querySelector('[aria-selected="true"]')?.focus();
    }
    async function variants(btn) {
      await flush();
      const made = await C.act(btn, () => C.api(`/api/make/reels/${reel.id}/variants`, { count: 3 }));
      if (!made) return;
      reels.unshift(...made);
      tab = "reels";
      C.clear(el.browse, browse());
      C.toast(`${made.length} openings made; they are under Reels`);
    }

    const id = ctx.params.id; // Studio opens on "What are we making?"; a reel opens from My reels or the list here
    if (id) await open(id); else draw();
  }

  // ---------- Styles ----------
  const styleCard = (s, head, body) => {
    const o = vis(poster(s), s.loop, s.name, { kids: [s.installed ? null : vbadge("", "Not installed")] });
    const tags = [kindName(s.kind), s.track === "proven" ? ["Proven", "ok"] : null, s.stats ? `${C.fmt.n(s.stats.avg_views)} avg views` : null, s.stats?.stayed != null ? `${stayed(s.stats.stayed)} stayed` : null].filter(Boolean);
    return hover(h("article", { class: "mk-card" + (s.enabled === false ? " off" : ""), "aria-label": s.name }, o.box,
      h("div", { class: "nm" }, h("b", { class: "ellipsis" }, s.name), head), h("div", { class: "ds clamp" }, s.description || (s.rules || []).join(" · ")),
      h("div", { class: "mk-tags" }, tags.map((t) => (Array.isArray(t) ? h("span", { class: "mk-tag " + t[1] }, t[0]) : h("span", { class: "mk-tag" }, t)))), body), o);
  };
  async function stylesPage(ctx) {
    css();
    let cat;
    ctx.bar.tools(h("button", { class: "btn primary", on: { click: () => newStyle() } }, C.icon("add"), "New style"));
    loading(ctx.root);
    const post = (body) => C.api("/api/make/styles", body);
    const MIX = [["proven", "Proven", "About 8 in 10 reels use styles that already worked; 2 in 10 try new ones."], ["balanced", "Balanced", "About 6 in 10 use proven styles; the rest try new ones."],
      ["experimental", "Experimental", "About 3 in 10 use proven styles; most try new looks to find the next winner."]];
    const draw = async () => {
      try { cat = await api.cat(); } catch (e) { return fail(ctx.root, e); }
      const st = cat.styles, canAcc = cat.tools.includes("save_account");
      const mix = h("div", { class: "mk-mix", role: "radiogroup", "aria-label": "Style mix" }, MIX.map(([k, t, d], i) => h("button", { class: "mk-mixc", role: "radio", "aria-checked": String(k === cat.mix), tabindex: k === cat.mix ? 0 : -1,
        on: { click: async () => { if (k === cat.mix || !(await C.act(null, () => post({ mix: k })))) return; cat.mix = k; [...mix.children].forEach((b, j) => { b.setAttribute("aria-checked", String(j === i)); b.tabIndex = j === i ? 0 : -1; }); },
          keydown: (e) => { const d2 = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d2) return; e.preventDefault(); const n = mix.children[(i + d2 + MIX.length) % MIX.length]; n.focus(); n.click(); } } }, h("b", {}, t), h("span", {}, d))));
      const card = (s) => {
        const lbl = h("small", { class: "hint" }, s.enabled ? "On" : "Off");
        const sw2 = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: !!s.enabled, "aria-label": `Use ${s.name}`, on: { change: async (e) => {
          const on = e.target.checked, c = e.target.closest(".mk-card");
          if (await C.act(null, () => post({ id: s.id, enabled: on }), `${s.name} ${on ? "on" : "off"}`)) { s.enabled = on; lbl.textContent = on ? "On" : "Off"; c.classList.toggle("off", !on); } else e.target.checked = !on;
        } } }), h("span", {}), lbl);
        return styleCard(s, s.custom ? h("button", { class: "btn quiet icon sm", "aria-label": `Delete ${s.name}`, on: { click: () => delStyle(s) } }, C.icon("delete", "sm")) : null, h("div", { class: "row", style: { justifyContent: "space-between" } }, sw2,
          h("button", { class: "btn sm", on: { click: (e) => C.act(e.currentTarget, async () => { const r = await api.create({ style: s.id }); C.go("studio", { id: r.id }); }) } }, "Use")));
      };
      const accRow = (a) => {
        let rng = a.clip_range || "day";
        const inp = h("input", { class: "input", value: (a.streamers || []).join(", "), placeholder: "twitch logins, comma separated", disabled: !canAcc, "aria-label": `Streamers for ${a.handle || a.id}` });
        return h("div", { class: "mk-acc" }, h("b", { class: "ellipsis" }, a.handle || a.id), inp, seg([["day", "Day"], ["week", "Week"]], rng, (v) => (rng = v), "Clip range"),
          h("button", { class: "btn sm", disabled: !canAcc, on: { click: (e) => C.act(e.currentTarget, () => C.api("/api/make/clip-accounts", { id: a.id, streamers: inp.value, clip_range: rng }), "Streamers saved") } }, "Save"));
      };
      C.clear(ctx.root, h("div", { class: "stack lg" },
        sect("Style mix", null, mix, h("p", { class: "hint" }, "The autopilot and idea cards follow this.")),
        ...KIND.map(([k, l]) => { const ss = st.filter((s) => s.kind === k); return ss.length ? sect(l, h("span", { class: "hint" }, `${ss.filter((s) => s.enabled).length} of ${ss.length} on`), h("div", { class: "mk-grid" }, ss.map(card))) : null; }),
        st.some((s) => s.custom) ? null : sect("Your styles", null, empty("paint_brush", "Make your own style", "Describe a look in words and pick the built-in style that renders it.", h("button", { class: "btn", on: { click: () => newStyle() } }, C.icon("add"), "New style"))),
        h("details", { class: "mk-sec", open: !!cat.accounts.length }, h("summary", {}, "Streamers for the clip style"), h("div", { class: "bd" }, canAcc ? null : note("info", "Accounts belong to Grow, which is not installed yet. Streamers can be set here once it is."),
          cat.accounts.length ? h("div", { class: "stack", style: { gap: "8px" } }, cat.accounts.map(accRow)) : h("p", { class: "hint" }, "No accounts yet. Add one on the Accounts page, then pick its streamers here.")))));
    };
    async function delStyle(s) {
      if (!(await C.confirm(`Delete ${s.name}?`, "Reels that used it keep their content.", "Delete style", true))) return;
      if (await C.act(null, () => C.api(`/api/make/styles/${s.id}`, {}, "DELETE"), "Style deleted")) draw();
    }
    function newStyle() {
      C.sheet("New style", (b, close) => {
        const name = h("input", { class: "input", required: true }), desc = h("textarea", { class: "textarea", rows: 3, placeholder: "How it looks and sounds: colours, pace, voice, captions" });
        const base = h("select", { class: "select" }, cat.styles.filter((s) => !s.custom).map((s) => h("option", { value: s.id }, s.name)));
        const rules = h("textarea", { class: "textarea", rows: 3, placeholder: "One rule per line, e.g. No profit claims" });
        b.append(fld("Name", name), fld("Description", desc), fld("Rendered by", base, "The built-in style it starts from"), fld("Rules", rules),
          h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"),
            h("button", { class: "btn primary", on: { click: async (e) => { if (await C.act(e.currentTarget, () => post({ name: name.value, description: desc.value, base: base.value, rules: rules.value }), "Style saved")) { close(); draw(); } } } }, "Save style")));
        name.focus();
      });
    }
    await draw();
  }

  // ---------- Examples ----------
  async function examplesPage(ctx) {
    css();
    let cat, filter = "all";
    loading(ctx.root);
    try { cat = await api.cat(); } catch (e) { return fail(ctx.root, e); }
    const draw = () => {
      ctx.bar.tools(h("div", { class: "chips", role: "group", "aria-label": "Filter styles" }, [["all", "All"], ...KIND].map(([k, l]) => h("button", { class: "chip", "aria-pressed": String(k === filter), on: { click: () => ((filter = k), draw()) } }, l))));
      const ss = cat.styles.filter((s) => filter === "all" || s.kind === filter);
      C.clear(ctx.root, ss.length ? h("div", { class: "mk-grid" }, ss.map((s) => styleCard(s, null,
        h("button", { class: "btn sm", style: { justifySelf: "start" }, on: { click: (e) => C.act(e.currentTarget, async () => { const r = await api.create({ style: s.id }); C.go("studio", { id: r.id }); }) } }, "Make one like this"))))
        : empty("content_view_gallery", "No styles of this kind", "Make your own on the Styles page with New style.", h("button", { class: "btn", on: { click: () => C.go("styles") } }, "Open Styles")));
    };
    draw();
  }

  // ---------- Library ----------
  async function libraryPage(ctx) {
    css();
    let cat, reels, status = ctx.params.status || "all", style = "", q = "";
    ctx.bar.tools(h("input", { class: "input", type: "search", placeholder: "Search reels", "aria-label": "Search reels", style: { width: "200px" }, on: { input: (e) => ((q = e.target.value.toLowerCase()), draw()) } }),
      h("button", { class: "btn primary", on: { click: () => C.go("studio") } }, C.icon("add"), "New reel"));
    loading(ctx.root);
    const load = async () => { [cat, reels] = await Promise.all([api.cat(), api.reels()]); draw(); };
    function draw() {
      const n = (s) => reels.filter((r) => r.status === s).length;
      const shown = reels.filter((r) => (status === "all" || r.status === status) && (!style || r.style === style) && (!q || (title(r) + (r.caption || "")).toLowerCase().includes(q)));
      const name = (id) => cat.styles.find((s) => s.id === id)?.name || id;
      const tile = (r) => {
        const o = vis(picture(r), r.video, title(r), { sound: false, kids: [vbadge((STATUS[r.status] || [0, ""])[1], (STATUS[r.status] || [r.status])[0]), r.queue ? h("span", { class: "mk-st r" }, `Queue ${r.queue}`) : null] });
        return hover(h("button", { class: "mk-card", on: { click: () => sheet(r) } }, o.box, h("span", { class: "t ellipsis" }, title(r)), h("span", { class: "m" }, `${name(r.style)} · ${C.fmt.dur(r.duration)} · ${C.fmt.ago(r.updated || r.created)}`)), o);
      };
      C.clear(ctx.root, h("div", { class: "stack" },
        reels.length ? h("div", { class: "row" }, seg([["all", `All ${reels.length}`], ["draft", `Drafts ${n("draft")}`], ["needs_hook", `Needs a hook ${n("needs_hook")}`], ["rendered", `Rendered ${n("rendered")}`], ["posted", `Posted ${n("posted")}`]], status, (v) => ((status = v), draw()), "Status"),
          h("select", { class: "select", style: { width: "180px" }, "aria-label": "Style", on: { change: (e) => ((style = e.target.value), draw()) } }, h("option", { value: "" }, "All styles"),
            [...new Set(reels.map((r) => r.style))].map((s) => h("option", { value: s, selected: s === style }, name(s))))) : null,
        !reels.length ? empty("library", "No reels yet", "Paste a stream link in Studio and your first reel lands here.", h("button", { class: "btn primary", on: { click: () => C.go("studio") } }, C.icon("add"), "Open Studio"))
          : !shown.length ? empty("search", "Nothing matches", "Change the filters or the search.") : h("div", { class: "mk-grid" }, shown.map(tile))));
    }
    function sheet(r) {
      C.sheet(title(r), (b, close) => {
        const dl = h("dl", { class: "mk-dl" });
        const add = (k, v) => v && dl.append(h("dt", {}, k), h("dd", {}, v));
        add("Status", badge(r.status)); add("Style", `${cat.styles.find((s) => s.id === r.style)?.name || r.style} · preset ${r.preset}`); add("Length", C.fmt.dur(r.duration));
        add("Hook", r.hook ? `${r.hook} (${cat.hook_styles[r.hook_style]?.name || r.hook_style})` : "None yet"); add("Caption", r.caption); add("Hashtags", (r.hashtags || []).join(" "));
        add("Credit", r.credit); add("Source", r.source?.url); add("Queue", r.queue ? `Number ${r.queue} to post` : null); add("Variant of", r.variants_of);
        add("Made", C.fmt.date(r.created)); add("Changed", C.fmt.date(r.updated)); add("File", r.video);
        const player = r.video ? h("video", { src: C.media(r.video, r.updated), controls: true, preload: "metadata", "aria-label": "Reel" }) : picture(r);
        const post = async (body, msg) => { if (await C.act(null, () => C.api("/api/make/queue", body), msg)) { close(); load(); } };
        // the rule check: pass / warn / fail per rule, with the fix; runs on the rendered file in about 2 s
        const checkBox = h("div", { class: "mk-check" });
        const drawCheck = (c) => C.clear(checkBox, !c ? null : h("div", { class: "stack" },
          h("div", { class: "row" }, h("b", {}, c.ready ? "Ready to post" : "Fix before posting"), h("span", { class: "hint" }, `${c.passed} of ${c.of} rules pass`)),
          h("ul", { class: "mk-rules" }, c.rules.map((x) => h("li", { class: x.result }, C.icon(x.result === "pass" ? "checkmark_circle" : x.result === "warn" ? "warning" : "error_circle", "sm"),
            h("div", {}, h("div", {}, x.rule, h("span", { class: "hint" }, " · " + x.measured)), x.fix ? h("div", { class: "hint" }, x.fix) : null))))));
        drawCheck(r.check);
        const checkBtn = h("button", { class: "btn", disabled: !r.video, title: r.video ? "" : "Render it first", on: { click: async () => {
          const c = await C.act(checkBtn, () => C.tool("check_reel", { id: r.id }));
          if (c) { r.check = c; drawCheck(c); C.sound(c.ready ? "ok" : "err"); }
        } } }, C.icon("checkmark_circle"), r.check ? "Check again" : "Check");
        b.append(h("div", { class: "mk-sheet" }, h("div", { class: "mk-frame" }, player), h("div", { class: "stack" }, dl, checkBox,
          h("div", { class: "row" }, h("button", { class: "btn primary", on: { click: () => (close(), C.go("studio", { id: r.id })) } }, C.icon("edit"), "Edit in Studio"),
            h("button", { class: "btn", disabled: r.status !== "rendered", title: r.status === "rendered" ? "" : "Render it first", on: { click: () => (close(), C.go("accounts", { reel: r.id })) } }, C.icon("send"), "Post"),
            r.status === "posted" ? null : h("button", { class: "btn", on: { click: () => post({ ids: [r.id], mode: r.queue ? "remove" : "append" }, r.queue ? "Taken off the queue" : "Queued for posting") } }, r.queue ? "Take off queue" : "Queue for posting"),
            checkBtn, h("button", { class: "btn", disabled: !r.video, on: { click: () => showFile(r.video) } }, C.icon("folder_open"), "Show file"),
            h("button", { class: "btn danger", on: { click: async () => { close(); if (await C.confirm("Delete this reel?", `"${title(r)}" is removed from Cliprione. Rendered files stay on disk.`, "Delete reel", true) && (await C.act(null, () => api.del(r.id), "Reel deleted"))) load(); } } }, C.icon("delete"), "Delete")))));
      }, { wide: true });
    }
    try { await load(); } catch (e) { fail(ctx.root, e); }
  }

  // ---------- Covers ----------
  async function coversPage(ctx) {
    css();
    loading(ctx.root);
    const load = async () => {
      let cat, reels;
      try { [cat, reels] = await Promise.all([api.cat(), api.reels()]); } catch (e) { return fail(ctx.root, e); }
      reels.sort((a, b) => !!b.video - !!a.video);
      const can = cat.tools.includes("render_cover");
      const make = async (btn, r, tool) => {
        const args = tool === "render_cover" ? { id: r.id } : { id: r.id, text: r.cover_text || r.hook || title(r), ...(r.cover ? { image: r.cover } : {}) };
        const out = await C.act(btn, () => C.tool(tool, args), tool === "render_cover" ? "Cover made" : "Thumbnail made");
        const p = outPath(out, tool === "render_cover" ? "cover" : "thumbnail", "path", "file");
        if (p && p !== r[tool === "render_cover" ? "cover" : "thumbnail"]) await api.save(r.id, tool === "render_cover" ? { cover: p } : { thumbnail: p });
        if (out) load();
      };
      const card = (r) => {
        const o = vis(picture(r), null, title(r), { sound: false, kids: [vbadge((STATUS[r.status] || [0, ""])[1], (STATUS[r.status] || [r.status])[0])] });
        return h("article", { class: "mk-card mk-cv", "aria-label": title(r) }, o.box, h("b", { class: "ellipsis" }, title(r)),
          h("input", { class: "input", value: r.cover_text || "", placeholder: "Cover text: 2 to 4 big words", "aria-label": `Cover text for ${title(r)}`, on: { change: (e) => C.act(null, () => api.save(r.id, { cover_text: e.target.value }), "Cover text saved") } }),
          r.thumbnail ? h("div", { class: "th" }, h("img", { src: C.media(r.thumbnail, r.updated), alt: `16:9 thumbnail of ${title(r)}` })) : null,
          h("div", { class: "row" }, h("button", { class: "btn sm", disabled: !can, on: { click: (e) => make(e.currentTarget, r, "render_cover") } }, r.cover ? "Redo cover" : "Make cover"),
            h("button", { class: "btn sm", disabled: !cat.tools.includes("render_thumbnail") || (!r.cover && !r.video), title: r.cover || r.video ? "1280x720 for YouTube" : "Render the reel or its cover first", on: { click: (e) => make(e.currentTarget, r, "render_thumbnail") } }, r.thumbnail ? "Redo thumbnail" : "Make thumbnail")));
      };
      C.clear(ctx.root, h("div", { class: "stack lg" },
        h("div", { class: "row" }, sw(cat.covers_custom, "Use custom covers on posts", (on) => C.act(null, () => C.api("/api/make/covers", { custom: on }), on ? "Custom covers on" : "Custom covers off")),
          h("span", { class: "hint" }, `${reels.filter((r) => r.cover).length} of ${reels.length} reels have a cover · ${reels.filter((r) => r.video && !r.cover).length} rendered without one`)),
        can ? null : note("info", `${NO_RENDER} Covers turn on once it is; thumbnails are made from a cover or a rendered video.`),
        reels.length ? h("div", { class: "mk-grid" }, reels.map(card))
          : empty("image", "No reels yet", "Covers are made per reel. Start a reel in Studio first.", h("button", { class: "btn primary", on: { click: () => C.go("studio") } }, "Open Studio"))));
    };
    await load();
  }

  // ---------- Campaigns ----------
  async function campaignsPage(ctx) {
    css();
    let data, cat;
    const money = (x) => "$" + (Number(x) || 0).toLocaleString(undefined, { maximumFractionDigits: 2 });
    ctx.bar.tools(h("button", { class: "btn", on: { click: () => subSheet() } }, "Record submission"), h("button", { class: "btn primary", on: { click: () => campSheet() } }, C.icon("add"), "Add campaign"));
    loading(ctx.root);
    const load = async () => {
      try { [data, cat] = await Promise.all([C.api("/api/make/campaigns"), api.cat()]); } catch (e) { return fail(ctx.root, e); }
      const cs = data.campaigns, ss = data.submissions;
      C.clear(ctx.root, h("div", { class: "stack lg" },
        h("div", { class: "readouts" }, [[cs.filter((c) => c.status === "active").length, "Active campaigns"], [ss.length, "Submissions"], [C.fmt.n(ss.reduce((a, s) => a + s.views, 0)), "Views"],
          [money(ss.reduce((a, s) => a + s.earned, 0)), "Earned, estimated"]].map(([v, k]) => h("div", { class: "readout" }, h("span", { class: "v" }, v), h("span", { class: "k" }, k)))),
        sect("Campaigns", null, cs.length ? h("table", { class: "table mk-table" }, h("thead", {}, h("tr", {}, ["Name", "Platform", "Rate", "Required tags", "Status", "Videos", "Views", "Earned"].map((t, i) => h("th", { class: i > 4 ? "n" : "" }, t)))),
          h("tbody", {}, cs.map((c) => h("tr", { tabindex: 0, on: { click: () => campSheet(c), keydown: (e) => e.key === "Enter" && campSheet(c) } },
            h("td", {}, h("b", {}, c.name)), h("td", {}, c.platform), h("td", { class: "num" }, `${money(c.rate)} / 1K`), h("td", { class: "ellipsis", style: { maxWidth: "200px" } }, c.tags.join(" ")),
            h("td", {}, h("span", { class: "badge " + (c.status === "active" ? "ok" : "") }, c.status)), h("td", { class: "n" }, c.submissions), h("td", { class: "n" }, C.fmt.n(c.views)), h("td", { class: "n" }, money(c.earned))))))
          : empty("megaphone", "No campaigns yet", "Add the Content Rewards or Whop campaigns you clip for: the link, the rate per 1,000 views and the tags they require.", h("button", { class: "btn primary", on: { click: () => campSheet() } }, C.icon("add"), "Add campaign"))),
        sect("Submissions", null, ss.length ? h("table", { class: "table mk-table" }, h("thead", {}, h("tr", {}, ["Video", "Campaign", "Sent", "Views", "Status", "Earned"].map((t, i) => h("th", { class: i === 3 || i === 5 ? "n" : "" }, t)))),
          h("tbody", {}, ss.map((s) => h("tr", { tabindex: 0, on: { click: () => subSheet(s), keydown: (e) => e.key === "Enter" && subSheet(s) } },
            h("td", { class: "ellipsis", style: { maxWidth: "260px" } }, s.url), h("td", {}, s.campaign_name), h("td", {}, C.fmt.date(s.at)), h("td", { class: "n" }, C.fmt.int(s.views)),
            h("td", {}, h("span", { class: "badge " + ({ paid: "ok", approved: "info", rejected: "bad" }[s.status] || "") }, s.status)), h("td", { class: "n" }, money(s.earned))))))
          : h("p", { class: "hint" }, cs.length ? "No submissions yet. Record one after you send a video to a campaign." : "Add a campaign first."))));
    };
    function campSheet(c = {}) {
      C.sheet(c.id ? "Edit campaign" : "Add campaign", (b, close) => {
        const f = { name: h("input", { class: "input", value: c.name || "" }), url: h("input", { class: "input", value: c.url || "", placeholder: "https://" }),
          platform: h("select", { class: "select" }, cat.platforms.map((p) => h("option", { value: p, selected: p === (c.platform || "any") }, p))),
          rate: h("input", { class: "input", type: "number", min: 0, step: 0.05, value: c.rate ?? "" }), tags: h("input", { class: "input", value: (c.tags || []).join(" "), placeholder: "#ad @brand" }),
          rules: h("textarea", { class: "textarea", rows: 3, value: c.rules || "" }),
          status: h("select", { class: "select" }, ["active", "paused", "ended"].map((s) => h("option", { value: s, selected: s === (c.status || "active") }, s))) };
        b.append(fld("Name", f.name), fld("Link", f.url), h("div", { class: "mk-2" }, fld("Platform", f.platform), fld("Rate, $ per 1,000 views", f.rate)), fld("Required tags", f.tags), fld("Rules", f.rules), fld("Status", f.status),
          h("div", { class: "row end" }, c.id ? h("button", { class: "btn danger", style: { marginRight: "auto" }, on: { click: async () => { close(); if (await C.confirm(`Delete ${c.name}?`, "Its submissions go with it.", "Delete campaign", true) && (await C.act(null, () => C.api(`/api/make/campaigns/${c.id}`, {}, "DELETE"), "Campaign deleted"))) load(); } } }, "Delete") : null,
            h("button", { class: "btn", on: { click: close } }, "Cancel"),
            h("button", { class: "btn primary", on: { click: async (e) => { const body = Object.fromEntries(Object.entries(f).map(([k, x]) => [k, x.value])); if (await C.act(e.currentTarget, () => C.api("/api/make/campaigns", { ...body, id: c.id }), "Campaign saved")) { close(); load(); } } } }, "Save campaign")));
        f.name.focus();
      });
    }
    function subSheet(s = {}) {
      if (!data.campaigns.length) return C.toast("Add a campaign first", "bad");
      C.sheet(s.id ? "Update submission" : "Record submission", (b, close) => {
        const f = { campaign: h("select", { class: "select", disabled: !!s.id }, data.campaigns.map((c) => h("option", { value: c.id, selected: c.id === s.campaign }, c.name))),
          url: h("input", { class: "input", value: s.url || "", placeholder: "https:// link to the posted video", disabled: !!s.id }), views: h("input", { class: "input", type: "number", min: 0, value: s.views ?? "" }),
          status: h("select", { class: "select" }, ["pending", "approved", "paid", "rejected"].map((x) => h("option", { value: x, selected: x === (s.status || "pending") }, x))) };
        b.append(fld("Campaign", f.campaign), fld("Video link", f.url), h("div", { class: "mk-2" }, fld("Views", f.views), fld("Status", f.status)),
          h("div", { class: "row end" }, s.id ? h("button", { class: "btn danger", style: { marginRight: "auto" }, on: { click: async () => { if (await C.act(null, () => C.api(`/api/make/submissions/${s.id}`, {}, "DELETE"), "Submission deleted")) { close(); load(); } } } }, "Delete") : null,
            h("button", { class: "btn", on: { click: close } }, "Cancel"),
            h("button", { class: "btn primary", on: { click: async (e) => { if (await C.act(e.currentTarget, () => C.api("/api/make/submissions", { campaign: f.campaign.value, url: f.url.value, views: f.views.value, status: f.status.value }), "Submission saved")) { close(); load(); } } } }, "Save")));
      });
    }
    await load();
  }

  C.mk = { vis, hover, vbadge, empty, css, seg };
  C.page({ id: "studio", group: "create", title: "Studio", icon: "movies_and_tv", order: 1, sub: "Make a reel from a format or a style", render: studio });
  C.page({ id: "styles", group: "create", title: "Styles", icon: "paint_brush", order: 2, sub: "Which looks the reels use, and how much to experiment", render: stylesPage });
  C.page({ id: "examples", group: "create", title: "Examples", icon: "content_view_gallery", order: 3, sub: "One example per style; make one like it", render: examplesPage });
  C.page({ id: "library", group: "library", title: "Library", icon: "library", order: 1, sub: "Every reel, its status and its file", render: libraryPage });
  C.page({ id: "covers", group: "create", title: "Covers", icon: "image", order: 5, sub: "Covers for reels and 16:9 thumbnails for YouTube", render: coversPage });
  C.page({ id: "campaigns", group: "discover", title: "Campaigns", icon: "megaphone", order: 2, sub: "Paid clipping campaigns and what you sent them", render: campaignsPage });
})();
