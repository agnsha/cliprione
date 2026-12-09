// The text-led styles. Each style folder's index.html loads this and calls S.run("<id>").
// A style = a background, the hook (big in frame 0, then a header), and one card per beat shown as "swap"
// (one at a time) or "stack" (they pile up). The camera always drifts and punches in on each beat.
(() => {
  const S = (window.S = {});
  const P = R.parts, M = R.mark, E = R.esc;
  const pct = (s) => { const n = R.num(s); return n ? n.value : 0; };

  const DEF = {
    story: { mode: "swap", bg: "#1a1210", acc: "#FF8A3D", card: (b, i) => `<div class="big-n">${String(i + 1).padStart(2, "0")}</div><div class="head">${M(b.text)}</div>` },
    list: { mode: "stack", bg: "#0f1622", acc: "#3AA6FF", card: (b, i) => `<div class="row"><b class="n">${i + 1}</b><div>${M(b.text)}</div></div>` },
    post: { mode: "stack", bg: "#0d1b2a", acc: "#3AA6FF", typed: true, card: (b, i, r) => `<div class="post"><div class="who"><i class="av">${E((r.fields.name || "A")[0])}</i><div><b>${E(r.fields.name || "Anon")}</b><span>${E(r.fields.handle || "@anon")}</span></div></div><div class="body typed"></div><div class="meta"><span>Reply</span><span class="lk" data-n="${E(r.fields.likes || "12.4K")}">0</span></div></div>` },
    stats: { mode: "swap", bg: "#eceef1", light: true, acc: "#2f6bff", card: (b, i, r) => { const [v, l] = P(b.text); return `<div class="stat">${r.fields.kicker ? `<div class="k mono">${E(r.fields.kicker)}</div>` : ""}<div class="v" data-count="${E(v)}">${E(v)}</div><div class="l">${M(l || "")}</div><div class="bar"><i style="width:${R.clamp(pct(v) / 100, .08, 1) * 100}%"></i></div></div>`; } },
    versus: { mode: "swap", bg: "#111", acc: "#FFD84D", card: (b) => { const [n, a, c, w] = P(b.text); return `<div class="vs ${(w || "").toUpperCase()}"><div class="rd">${M(n || "")}</div><div class="side a">${M(a || "")}</div><div class="mid">VS</div><div class="side b">${M(c || "")}</div></div>`; } },
    terminal: { mode: "stack", bg: "#05080a", acc: "#2BD67B", parts: true, card: (b) => P(b.text).map((l, k) => `<div class="tl ${k ? "out" : "cmd"}">${E(l)}</div>`).join("") },
    narrated: { mode: "stack", bg: "#1b1b1b", acc: "#FFD84D", runner: true, card: (b, i, r) => r.fields.mode === "greentext" ? `<div class="gt">&gt;${E(b.text)}</div>` : `<div class="rd-line">${M(b.text)}</div>` },
    meme: { mode: "swap", bg: "#000", acc: "#fff", shake: 5, card: (b) => { const [top, art, bot] = P(b.text), v = String(b.visual || "").trim(); const pic = /\.(png|jpe?g|webp|gif)$/i.test(v) ? `<img src="${E(R.url(v))}">` : `<span class="art emoji">${E(art || "😐")}</span>`; return `<div class="meme"><div class="mbar">${E(top || "")}</div><div class="mart">${pic}</div>${bot ? `<div class="mbot">${E(bot)}</div>` : ""}</div>`; } },
    slides: { mode: "swap", bg: "#efe9df", light: true, acc: "#111", slide: true, card: (b, i, r) => `<div class="sl"><div class="pg mono">${i + 1}/${r.beats.length}</div><div class="st">${M(b.text)}</div></div>` },
    chat: { mode: "stack", bg: "#0b0b0d", acc: "#3AA6FF", card: (b) => { const m = b.text.match(/^\s*([AB])\s*:\s*(.*)$/i) || [0, "A", b.text]; return `<div class="bub ${m[1].toUpperCase() === "B" ? "me" : ""}"><span class="dots">•••</span><span class="msg">${M(m[2])}</span></div>`; } },
    quiz: { mode: "swap", bg: "#101a2e", acc: "#FFD84D", card: (b) => { const [q, ...o] = P(b.text); return `<div class="quiz"><div class="q">${M(q)}</div>${o.map((x, k) => `<div class="opt ${x.startsWith("*") ? "ok" : ""}"><b>${"ABCD"[k]}</b>${E(R.plain(x))}</div>`).join("")}<div class="ring mono"></div></div>`; } },
    wyr: { mode: "swap", bg: "#111", acc: "#fff", card: (b) => { const [a, c, p] = P(b.text); const n = pct(p || "50"); return `<div class="wyr"><div class="h r"><div>${M(a || "")}</div><b class="mono" data-count="${n}%">${n}%</b></div><div class="or">OR</div><div class="h bl"><div>${M(c || "")}</div><b class="mono" data-count="${100 - n}%">${100 - n}%</b></div></div>`; } },
    tier: { mode: "tier", bg: "#141414", acc: "#FFD84D" },
    myth: { mode: "swap", bg: "#1a0f10", acc: "#FF4B3E", card: (b) => { const [s, v] = P(b.text); const ok = /true|fact/i.test(v || ""); return `<div class="myth"><div class="lab">${/^fact/i.test(s) ? "FACT" : "MYTH"}</div><div class="s">${M(s.replace(/^(myth|fact)\s*:\s*/i, ""))}</div>${v ? `<div class="stamp ${ok ? "ok" : ""}">${E(v)}</div>` : ""}</div>`; } },
    case: { mode: "stack", bg: "#2a2118", acc: "#FF4B3E", card: (b, i) => { const [l, d] = P(b.text); return `<div class="ev" style="--r:${(i % 2 ? 1.6 : -1.4)}deg"><b>EXHIBIT ${"ABCDEFGHIJ"[i] || i}</b><div class="el">${M(l)}</div><div class="ed">${M(d || "")}</div></div>`; } },
    tips: { mode: "swap", bg: "#0e1a1f", acc: "#2BD67B", card: (b, i, r) => `<div class="tip"><div class="pill">STEP ${i + 1}</div><div class="tt">${M(b.text)}</div><div class="checks">${r.beats.map((_, k) => `<i class="${k < i ? "done" : k === i ? "now" : ""}"></i>`).join("")}</div></div>` },
    top: { mode: "swap", bg: "#120d06", acc: "#FFD84D", card: (b, i, r) => { const [n, d] = P(b.text); const rank = r.beats.length - i; return `<div class="top ${rank === 1 ? "one" : ""}"><div class="rank">#${rank}</div><div class="nm">${M(n)}</div><div class="dt">${M(d || "")}</div></div>`; } },
    proof: { mode: "swap", bg: "#111", acc: "#2BD67B", card: (b) => { const [a, c] = P(b.text); return `<div class="proof"><div class="pa"><b>BEFORE</b><div>${M(a || "")}</div></div><div class="pb"><b>AFTER</b><div>${M(c || "")}</div></div><i class="wipe"></i></div>`; } },
    pov: { mode: "swap", bg: "#000", acc: "#fff", shake: 6, card: (b) => { const [s, art] = P(b.text); return `<div class="pov"><div class="art emoji">${E(art || "😳")}</div><div class="ps">${M(s)}</div></div>`; } },
    speed: { mode: "stack", bg: "#0a0f1c", acc: "#FFD84D", watch: true, card: (b) => `<div class="step"><i>✓</i><div>${M(b.text)}</div><span class="mono" data-t="${b.start}"></span></div>` },
    series: { mode: "stack", bg: "#071410", acc: "#2BD67B", card: (b) => { const [d, v, n] = P(b.text); return `<div class="log"><b class="mono">${E(d)}</b><span class="mono ${String(v).trim().startsWith("-") ? "neg" : "pos"}">${E(v || "")}</span><div>${M(n || "")}</div></div>`; } },
    vote: { mode: "stack", bg: "#14101c", acc: "#FFD84D", card: (b) => { const t = P(b.text); if (/^poll/i.test(t[0])) { const n = pct(t[3] || "50"); return `<div class="poll"><div class="pr"><i style="--w:${n}%"></i><span>${E(t[1] || "")}</span><b>${n}%</b></div><div class="pr"><i style="--w:${100 - n}%"></i><span>${E(t[2] || "")}</span><b>${100 - n}%</b></div></div>`; } return `<div class="cm"><i class="av">${E((t[0] || "u")[0])}</i><div><b>${E(t[0])}</b><div>${M(t[1] || "")}</div><span>♥ ${E(t[2] || "")}</span></div></div>`; } },
    ask: { mode: "stack", bg: "#0d0f14", acc: "#2BD67B", typed: true, card: (b) => { const q = /^\s*q\s*:/i.test(b.text); return `<div class="ask ${q ? "q" : "a"}">${q ? "" : '<i class="bot">✦</i>'}<div class="typed"></div></div>`; } },
    screen: { mode: "screen", bg: "#1d1236", acc: "#FFD84D" },
    uimotion: { mode: "morph", bg: "#170f33", acc: "#6d5dfc" },
    dumb: { mode: "swap", bg: "#ff3b30", acc: "#FFD84D", shake: 22, dumb: true, card: (b) => { const [s, art] = P(b.text); return `<div class="dumb"><div class="art emoji">${E(art || "🤯")}</div><div class="ds">${M(s)}</div></div>`; } },
  };

  S.run = (id) => {
    const D = DEF[id];
    let st, cam, box, cards = [], hook, hookTo, extra = {};
    R.boot({
      progress: D.mode !== "screen",
      captions: (r) => ({ y: r.h * 0.665, size: 78, look: id === "slides" ? "box" : "" }),
      build: async (r, stage) => {
        st = stage;
        document.documentElement.style.setProperty("--acc", D.acc);
        st.classList.add("s-" + id);
        const light = D.light;
        st.style.background = light ? D.bg : `radial-gradient(120% 80% at 50% 20%, ${D.bg} 0%, #050506 100%)`;
        if (light) document.documentElement.style.setProperty("--ink", "#15171B");
        const blobs = R.el("div", "blobs fill", '<i></i><i></i><i></i>', st);
        extra.blobs = [...blobs.children];
        if (D.runner) extra.runner = runner(st, r);
        cam = R.el("div", "cam fill", "", st);
        const top = R.tall ? 330 : r.h * 0.2, bottom = id === "narrated" && D.runner && R.tall ? r.h * 0.44 : R.tall ? r.h * 0.6 : r.h * 0.95;
        box = R.el("div", "box", "", cam);
        R.css(box, { top: top + "px", height: bottom - top + "px" });
        extra.rail = R.el("div", "rail", "", box);
        if (!["swap", "stack"].includes(D.mode)) extra.rail.remove();
        if (D.mode === "tier") buildTier(r);
        else if (D.mode === "screen") await buildScreen(r);
        else if (D.mode === "morph") buildMorph(r);
        else cards = r.beats.map((b, i) => { const c = R.el("div", "card", D.card(b, i, r), extra.rail); c.style.opacity = 0; return c; });
        if (D.mode === "swap") cards.forEach((c) => c.classList.add("one"));
        if (id === "narrated" && r.fields.mode !== "greentext") {
          extra.rail.prepend(R.el("div", "rd-head", `<i class="av"></i><div><b>${E(r.fields.sub || "r/AskReddit")}</b><span>u/${E(r.fields.user || "throwaway_22")} · 5h</span></div>`));
          extra.meta = R.el("div", "rd-meta", `<span>▲ <b data-n="${E(r.fields.upvotes || "18.4K")}">0</b> ▼</span><span>💬 ${E(r.fields.comments || "2,113")}</span>`, extra.rail);
        }
        if (D.watch) extra.watch = R.el("div", "watch mono", "0:00.0", cam);
        hook = R.hookCard(cam, r.hook || r.title, { size: R.plain(r.hook).length > 28 ? 64 : 76 });
        hookTo = top - 60;
      },
      draw: (t, r) => {
        const { i, b } = R.beat(t);
        // camera: slow drift + punch on every beat, plus the style's shake
        const pun = R.bump(t, R.starts(), 0.35) * (D.dumb ? 0.12 : 0.035);
        const [sx, sy] = D.shake ? R.shake(t, D.shake * R.bump(t, R.starts(), 0.45)) : [0, 0];
        R.tf(cam, sx, sy, 1.012 + 0.012 * R.wave(t, 0.13) + pun, D.dumb ? 2.5 * R.wave(t, 0.7) : 0);
        extra.blobs.forEach((e, k) => R.tf(e, 260 * R.wave(t, 0.05 + k * 0.03, k * 2), 300 * R.wave(t, 0.04 + k * 0.02, k), 1 + 0.15 * R.wave(t, 0.1, k)));
        extra.runner?.(t);
        if (extra.meta) { const n = extra.meta.querySelector("[data-n]"); n.textContent = R.count(n.dataset.n, t, 1.1, 3.2); }
        // the hook: big in frame 0, moves up to a header as the first beat lands
        const hp = R.in(t, 0.9, 0.5, "inOut");
        const hy = R.lerp(r.h * 0.4, hookTo, hp), hs = R.lerp(1.02 + 0.04 * R.wave(t, 1.5), 0.62, hp);
        hook.style.top = 0;
        R.tf(hook, -hook.offsetWidth / 2, hy - hook.offsetHeight / 2, hs, R.lerp(-2, 0, hp));
        const showFrom = (k) => Math.max(r.beats[k].start, k === 0 ? 1.1 : 0);
        if (D.mode === "tier") return drawTier(t, r);
        if (D.mode === "screen") return drawScreen(t, r, i);
        if (D.mode === "morph") return drawMorph(t, r, i);
        cards.forEach((c, k) => {
          const a = showFrom(k), p = R.in(t, a, 0.4, "back"), live = t >= a;
          if (D.mode === "swap") {
            const out = k < r.beats.length - 1 ? R.in(t, r.beats[k + 1].start - 0.05, 0.2) : 0;
            const vis = live && k === i;
            c.style.opacity = vis || (out > 0 && out < 1 && k === i - 1) ? (1 - out) * R.clamp(p * 3) : 0;
            const dx = D.slide ? (1 - p) * 700 - out * 700 : 0;
            R.tf(c, dx, (1 - p) * 80, D.slide ? 1 : 0.85 + 0.15 * p + 0.015 * R.wave(t - a, 0.4), D.dumb ? 6 * R.wave(t, 0.9, k) : 0);
          } else {
            c.style.opacity = live ? R.clamp(p * 2) * (k < i ? 0.55 : 1) : 0;
            c.style.display = live ? "" : "none";
            c.classList.toggle("now", k === i);
            R.tf(c, 0, (1 - p) * 60, 0.94 + 0.06 * p);
          }
          if (!live) return;
          inner(c, t, r.beats[k], k, a, r);
        });
        if (D.mode === "stack") { // keep the newest card in view
          const last = cards.filter((c) => c.style.display !== "none").at(-1);
          const over = last ? last.offsetTop + last.offsetHeight - box.clientHeight : 0;
          extra.rail.style.transform = `translateY(${-Math.max(0, over)}px)`;
        }
        if (extra.watch) extra.watch.textContent = `${Math.floor(Math.min(t, R.contentEnd()) / 60)}:${(Math.min(t, R.contentEnd()) % 60).toFixed(1).padStart(4, "0")}`;
      },
    });

    // per-card motion inside a beat
    function inner(c, t, b, k, a, r) {
      c.querySelectorAll("[data-count]").forEach((e) => (e.textContent = R.count(e.dataset.count, t, a + 0.1, a + 1.4)));
      const ty = c.querySelector(".typed");
      if (ty) ty.innerHTML = M(R.said(b, t).replace(/^\s*[qa]\s*:\s*/i, "")) + (t < b.end - 0.2 ? '<i class="caret"></i>' : "");
      const lk = c.querySelector(".lk");
      if (lk) lk.textContent = "♥ " + R.count(lk.dataset.n, t, a + 0.5, b.end);
      c.querySelectorAll(".tl").forEach((l, j, all) => {
        const at = R.partTimes(b, all.length)[j];
        if (j === 0) { const s = l.dataset.s ??= l.textContent; l.textContent = "$ " + s.slice(0, Math.ceil(s.length * R.prog(t, a, a + 0.9))) + (t < a + 1 ? "▌" : ""); }
        else l.style.opacity = t >= at + 0.3 ? 1 : 0;
      });
      const dots = c.querySelector(".dots");
      if (dots) { const typing = t < a + 0.45; dots.style.display = typing ? "" : "none"; c.querySelector(".msg").style.display = typing ? "none" : ""; }
      const ring = c.querySelector(".ring");
      if (ring) {
        const left = Math.ceil(Math.max(0, b.end - 0.6 - t)), rev = t >= b.end - 0.6;
        ring.textContent = rev ? "!" : left > 3 ? "" : left;
        c.classList.toggle("rev", rev);
      }
      if (c.querySelector(".wyr")) c.querySelectorAll("[data-count]").forEach((e) => (e.textContent = R.count(e.dataset.count, t, a + (b.end - a) * 0.5, b.end - 0.2)));
      const stamp = c.querySelector(".stamp");
      if (stamp) { const p = R.in(t, a + (b.end - a) * 0.55, 0.25, "back"); stamp.style.opacity = R.clamp(p * 3); stamp.style.transform = `rotate(-12deg) scale(${2.2 - 1.2 * p})`; }
      const wipe = c.querySelector(".wipe");
      if (wipe) { const p = R.in(t, a + 0.6, Math.max(0.6, (b.end - a) * 0.6), "inOut"); c.querySelector(".pb").style.clipPath = `inset(0 0 0 ${100 - p * 100}%)`; wipe.style.left = 100 - p * 100 + "%"; }
      const rank = c.querySelector(".rank");
      if (rank) rank.style.transform = `scale(${1 + 0.6 * (1 - R.in(t, a, 0.4, "back"))})`;
      const art = c.querySelector(".art");
      if (art) art.style.transform = `scale(${1 + 0.25 * R.bump(t, [a], 0.4) + 0.05 * R.wave(t, 0.8)}) rotate(${8 * R.wave(t, 0.5, k)}deg)`;
      const big = c.querySelector(".big-n");
      if (big) big.style.transform = `translateY(${-40 * R.prog(t, a, b.end)}px)`;
      c.querySelectorAll(".pr i").forEach((e) => (e.style.width = `calc(${e.style.getPropertyValue("--w")} * ${R.in(t, a + 0.4, 1.2)})`));
      const sp = c.querySelector("[data-t]");
      if (sp) sp.textContent = `+${(+sp.dataset.t).toFixed(1)}s`;
      if (D.dumb && Math.floor(t * 30) % 45 < 2) c.style.filter = "invert(1)"; else c.style.filter = "";
    }

    // ----- tier list -----
    function buildTier(r) {
      const tiers = (r.fields.tiers || "S,A,B,C,D").split(",").map((x) => x.trim());
      const cols = ["#FF4B3E", "#FF8A3D", "#FFD84D", "#2BD67B", "#3AA6FF"];
      extra.rows = {};
      tiers.forEach((tr, k) => { const row = R.el("div", "trow", `<b style="background:${cols[k % 5]}">${E(tr)}</b><div class="items"></div>`, box); extra.rows[tr.toUpperCase()] = row.lastChild; });
      cards = r.beats.map((b) => { const [n, tr] = P(b.text); const c = R.el("div", "titem", M(n), (extra.rows[(tr || "C").toUpperCase()] || Object.values(extra.rows).at(-1))); c.style.opacity = 0; return c; });
    }
    function drawTier(t, r) {
      cards.forEach((c, k) => { const a = Math.max(r.beats[k].start + 0.25, k ? 0 : 1.2), p = R.in(t, a, 0.45, "back"); c.style.opacity = t >= a ? 1 : 0; R.tf(c, 0, (1 - p) * -500, 1 + 0.6 * (1 - p), (1 - p) * 20); c.classList.toggle("now", R.beat(t).i === k); });
    }

    // ----- screen tutorial: a window with a recording (fields.recording) or a drawn app, a cursor that clicks -----
    async function buildScreen(r) {
      const win = R.el("div", "win", '<div class="wbar"><i></i><i></i><i></i><span></span></div><div class="wview"></div>', box);
      win.querySelector("span").textContent = r.fields.url || "app.example.com";
      const view = win.lastChild;
      extra.view = view;
      if (r.fields.recording && R.isVideo(r.fields.recording)) R.video(view, r.fields.recording, { fit: "cover" });
      else view.innerHTML = '<div class="mock"><div class="side"></div><div class="main"><div class="h1"></div>' + Array.from({ length: 6 }, (_, k) => `<div class="mrow"><i></i><b style="width:${40 + (k * 17) % 50}%"></b></div>`).join("") + '<div class="btnm">Save</div></div></div>';
      extra.cursor = R.el("div", "cursor", "➤", view);
      extra.ripple = R.el("div", "ripple", "", view);
      if (r.fields.product) R.el("div", "ppill", E(r.fields.product), box);
      extra.label = R.el("div", "slabel", "", box);
      extra.pts = r.beats.map((b, k) => { const m = String(b.visual || "").match(/(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)/); return m ? [+m[1], +m[2]] : [[0.3, 0.3], [0.7, 0.45], [0.5, 0.7], [0.78, 0.86]][k % 4]; });
    }
    function drawScreen(t, r, i) {
      const v = extra.view, W = v.clientWidth, H = v.clientHeight, b = r.beats[i];
      const from = extra.pts[Math.max(0, i - 1)], to = extra.pts[i], p = R.in(t, b.start, 0.8, "inOut");
      const x = R.lerp(from[0], to[0], p) * W, y = R.lerp(from[1], to[1], p) * H;
      R.tf(extra.cursor, x, y, 1 - 0.2 * R.bump(t, [b.start + 0.85], 0.2));
      const rp = R.prog(t, b.start + 0.85, b.start + 1.35);
      R.css(extra.ripple, { left: to[0] * W + "px", top: to[1] * H + "px", opacity: rp > 0 && rp < 1 ? 1 - rp : 0, transform: `translate(-50%,-50%) scale(${0.3 + 1.6 * rp})` });
      const z = 1 + 0.35 * R.in(t, b.start + 0.9, 0.5, "inOut") * (1 - R.in(t, b.end - 0.4, 0.4));
      v.style.transformOrigin = `${to[0] * 100}% ${to[1] * 100}%`;
      v.style.transform = `scale(${z})`;
      extra.label.innerHTML = `<b>${i + 1}</b>${M(b.text)}`;
      extra.label.style.opacity = R.in(t, Math.max(b.start, 1.1), 0.3);
    }

    // ----- UI motion: one shape that becomes a button, a loader, a toggle, a slider, a check or a card; a cursor drives it -----
    // beat text "label | kind" (kind: button, loading, toggle, slider, done, card); no kind = the next one in that order
    const SIZE = { button: [560, 150, 75], loading: [190, 190, 95], toggle: [250, 136, 68], slider: [700, 54, 27], done: [210, 210, 105], card: [760, 420, 44] };
    function buildMorph(r) {
      extra.m = R.el("div", "morph", "", box);
      extra.ml = R.el("div", "mlab", "", box);
      extra.cur = R.el("div", "mcur", '<svg viewBox="0 0 24 24" width="84" height="84"><path d="M4 2l16 10-7 1.5L9.5 21z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>', box);
      const order = ["button", "loading", "toggle", "slider", "done"];
      extra.st = r.beats.map((b, k) => { const [label, kind] = P(b.text), kd = String(kind || "").trim().toLowerCase(); const kk = SIZE[kd] ? kd : order[k % order.length]; return { kind: kk, s: SIZE[kk], label }; });
    }
    function drawMorph(t, r, i) {
      const s0 = Math.max(r.beats[i].start, i ? 0 : 1.1), C = extra.st[i], a = extra.st[Math.max(0, i - 1)].s, m = extra.m;
      const p = R.in(t, s0, 0.5, "back"), click = s0 + 0.55, act = R.in(t, click + 0.1, 0.45, "inOut"), shown = t >= 1.1;
      R.css(m, { width: R.lerp(a[0], C.s[0], p) + "px", height: R.lerp(a[1], C.s[1], p) + "px", borderRadius: R.lerp(a[2], C.s[2], p) + "px" });
      if (m.dataset.k !== C.kind + i) {
        m.dataset.k = C.kind + i;
        m.className = "morph k-" + C.kind;
        const txt = C.kind === "button" || C.kind === "card";
        m.innerHTML = txt ? `<span class="bt">${M(C.label)}</span>` : { loading: '<i class="spin"></i>', toggle: '<i class="knob"></i>', slider: '<i class="fill"></i><i class="knob"></i>' }[C.kind] || '<svg viewBox="0 0 24 24"><path class="ck" d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
        extra.ml.innerHTML = txt ? "" : M(C.label);
      }
      m.style.opacity = shown ? 1 : 0;
      m.style.transform = `translate(-50%,-50%) scale(${1 - 0.06 * R.bump(t, [click], 0.18)})`;
      const v = 0.15 + 0.6 * act;
      if (C.kind === "loading") m.firstChild.style.transform = `rotate(${t * 520}deg)`;
      m.style.background = C.kind === "toggle" && act > 0.5 ? "var(--acc)" : "";
      if (C.kind === "toggle") m.firstChild.style.transform = `translateX(${act * 114}px)`;
      if (C.kind === "slider") { m.children[0].style.width = v * 100 + "%"; m.children[1].style.left = `calc(${v * 100}% - 40px)`; }
      if (C.kind === "done") m.querySelector(".ck").style.strokeDashoffset = 30 * (1 - R.in(t, s0 + 0.3, 0.5));
      extra.ml.style.opacity = R.prog(t, s0 + 0.2, s0 + 0.5);
      // the cursor glides in, presses, and drags the toggle or slider with it
      const W = box.clientWidth, H = box.clientHeight * 0.46, cp = R.in(t, s0, 0.55, "inOut");
      const tx = W / 2 + (C.kind === "slider" ? (v - 0.5) * C.s[0] : C.kind === "toggle" ? (act - 0.5) * 114 : 30);
      R.tf(extra.cur, R.lerp(W * 0.82, tx, cp), R.lerp(H * 1.9, H + 10, cp), 1 - 0.15 * R.bump(t, [click], 0.18));
      extra.cur.style.opacity = shown ? 1 : 0;
    }

    // ----- narrated: an endless runner drawn on canvas, or the user's own background video -----
    function runner(st, r) {
      if (r.fields.background && R.isVideo(r.fields.background)) { R.video(st, r.fields.background, { cls: "fill bgv" }); return null; }
      const c = R.el("canvas", "fill", null, st);
      c.width = r.w / 2; c.height = r.h / 2; R.css(c, { width: "100%", height: "100%" });
      const g = c.getContext("2d");
      return (t) => { // a synthwave road: striped sun, neon edges, lines rushing in, cubes to dodge, a glowing cube that hops
        const w = c.width, h = c.height, hz = h * 0.56, cx = w / 2, road = (f) => 8 + (w * 0.65 - 8) * f;
        g.shadowBlur = 0; g.globalAlpha = 1;
        let gr = g.createLinearGradient(0, 0, 0, hz); gr.addColorStop(0, "#0b0620"); gr.addColorStop(1, "#3a0f4f"); g.fillStyle = gr; g.fillRect(0, 0, w, hz);
        const sr = w * 0.24, sy = hz - sr * 0.35;
        g.save(); g.beginPath(); g.rect(0, 0, w, hz); g.clip(); g.beginPath(); g.arc(cx, sy, sr, 0, Math.PI * 2); g.clip();
        gr = g.createLinearGradient(0, sy - sr, 0, sy + sr); gr.addColorStop(0, "#ffd25a"); gr.addColorStop(1, "#ff4f8b"); g.fillStyle = gr; g.fillRect(cx - sr, sy - sr, sr * 2, sr * 2);
        g.fillStyle = "#3a0f4f"; for (let k = 0; k < 6; k++) g.fillRect(cx - sr, sy + sr * (0.04 + k * 0.15), sr * 2, 3 + k * 2.4);
        g.restore();
        gr = g.createLinearGradient(0, hz, 0, h); gr.addColorStop(0, "#1a0833"); gr.addColorStop(1, "#05020c"); g.fillStyle = gr; g.fillRect(0, hz, w, h - hz);
        g.lineWidth = 2; g.strokeStyle = "#ff3fd1"; g.shadowColor = "#ff3fd1"; g.shadowBlur = 12;
        for (let k = 0; k < 10; k++) { const f = ((k + (t * 1.6) % 1) / 10) ** 2, y = hz + (h - hz) * f; g.globalAlpha = Math.min(1, f * 3); g.beginPath(); g.moveTo(cx - road(f), y); g.lineTo(cx + road(f), y); g.stroke(); }
        g.globalAlpha = 1; g.lineWidth = 4; g.strokeStyle = "#22e6ff"; g.shadowColor = "#22e6ff"; g.shadowBlur = 18;
        g.beginPath(); g.moveTo(cx - 8, hz); g.lineTo(cx - road(1), h); g.moveTo(cx + 8, hz); g.lineTo(cx + road(1), h); g.stroke();
        [-0.6, 0.6, 0.3].forEach((lane, k) => { const f = ((t * 0.45 + k / 3) % 1) ** 2, y = hz + (h - hz) * f, s = 6 + 90 * f; g.fillStyle = g.shadowColor = k === 1 ? "#ffd25a" : "#ff3b5c"; g.fillRect(cx + lane * road(f) * 0.6 - s / 2, y - s, s, s); });
        const ps = w * 0.14, px = cx - ps / 2, py = h * 0.84 - ps - Math.abs(Math.sin(t * 2.4)) * h * 0.06;
        g.fillStyle = "#8b5cf6"; g.shadowColor = "#a78bfa"; g.shadowBlur = 40; g.fillRect(px, py, ps, ps);
        g.shadowBlur = 0; g.strokeStyle = "#d8ccff"; g.lineWidth = 4; g.strokeRect(px, py, ps, ps);
      };
    }
  };
})();
