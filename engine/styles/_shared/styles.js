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
    stats: { mode: "swap", bg: "#0c1410", acc: "#2BD67B", card: (b) => { const [v, l] = P(b.text); return `<div class="stat"><div class="v mono" data-count="${E(v)}">${E(v)}</div><div class="l">${M(l || "")}</div><div class="bar"><i style="width:${R.clamp(pct(v) / 100, .08, 1) * 100}%"></i></div></div>`; } },
    versus: { mode: "swap", bg: "#111", acc: "#FFD84D", card: (b) => { const [n, a, c, w] = P(b.text); return `<div class="vs ${(w || "").toUpperCase()}"><div class="rd">${M(n || "")}</div><div class="side a">${M(a || "")}</div><div class="mid">VS</div><div class="side b">${M(c || "")}</div></div>`; } },
    terminal: { mode: "stack", bg: "#05080a", acc: "#2BD67B", parts: true, card: (b) => P(b.text).map((l, k) => `<div class="tl ${k ? "out" : "cmd"}">${E(l)}</div>`).join("") },
    narrated: { mode: "stack", bg: "#1b1b1b", acc: "#FFD84D", runner: true, card: (b, i, r) => r.fields.mode === "greentext" ? `<div class="gt">&gt;${E(b.text)}</div>` : `<div class="rd-line">${M(b.text)}</div>` },
    meme: { mode: "swap", bg: "#000", acc: "#fff", shake: 14, card: (b) => { const [top, art, bot] = P(b.text); return `<div class="meme"><div class="mt">${E(top || "")}</div><div class="art emoji">${E(art || "😐")}</div><div class="mt">${E(bot || "")}</div></div>`; } },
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
    screen: { mode: "screen", bg: "#16181d", acc: "#FFD84D" },
    uimotion: { mode: "morph", bg: "#0b0c10", acc: "#3AA6FF" },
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
        st.style.background = D.light ? D.bg : `radial-gradient(120% 80% at 50% 20%, ${D.bg} 0%, #050506 100%)`;
        if (D.light) document.documentElement.style.setProperty("--ink", "#15171B");
        const blobs = R.el("div", "blobs fill", '<i></i><i></i><i></i>', st);
        extra.blobs = [...blobs.children];
        if (D.runner) extra.runner = runner(st, r);
        cam = R.el("div", "cam fill", "", st);
        const top = R.tall ? 330 : r.h * 0.2, bottom = R.tall ? r.h * 0.6 : r.h * 0.95;
        box = R.el("div", "box", "", cam);
        R.css(box, { top: top + "px", height: bottom - top + "px" });
        extra.rail = R.el("div", "rail", "", box);
        if (!["swap", "stack"].includes(D.mode)) extra.rail.remove();
        if (D.mode === "tier") buildTier(r);
        else if (D.mode === "screen") await buildScreen(r);
        else if (D.mode === "morph") buildMorph(r);
        else cards = r.beats.map((b, i) => { const c = R.el("div", "card", D.card(b, i, r), extra.rail); c.style.opacity = 0; return c; });
        if (D.mode === "swap") cards.forEach((c) => c.classList.add("one"));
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

    // ----- UI motion: one shape morphing between states -----
    function buildMorph(r) {
      extra.m = R.el("div", "morph", '<div class="mi emoji"></div><div class="mt"></div>', box);
      const shapes = [[520, 150, 75, "#3AA6FF"], [180, 180, 90, "#FFD84D"], [760, 420, 40, "#1E2127"], [300, 300, 150, "#2BD67B"], [880, 220, 28, "#FF8A3D"]];
      extra.st = r.beats.map((b, k) => { const [label, icon] = P(b.text); return { s: shapes[k % shapes.length], label, icon: icon || "" }; });
    }
    function drawMorph(t, r, i) {
      const a = extra.st[Math.max(0, i - 1)].s, c = extra.st[i].s, p = R.in(t, Math.max(r.beats[i].start, i ? 0 : 1.1), 0.55, "back");
      const m = extra.m;
      R.css(m, { width: R.lerp(a[0], c[0], p) + "px", height: R.lerp(a[1], c[1], p) + "px", borderRadius: R.lerp(a[2], c[2], p) + "px", background: p > 0.5 ? c[3] : a[3] });
      m.style.transform = `translate(-50%,-50%) rotate(${4 * R.wave(t, 0.3)}deg) scale(${t < 1.1 ? 0 : 1})`;
      m.firstChild.textContent = extra.st[i].icon;
      m.lastChild.innerHTML = M(extra.st[i].label);
      m.lastChild.style.opacity = R.prog(t, r.beats[i].start + 0.25, r.beats[i].start + 0.5);
    }

    // ----- narrated: an endless runner drawn on canvas, or the user's own background video -----
    function runner(st, r) {
      if (r.fields.background && R.isVideo(r.fields.background)) { R.video(st, r.fields.background, { cls: "fill bgv" }); return null; }
      const c = R.el("canvas", "fill", null, st);
      c.width = r.w / 2; c.height = r.h / 2;
      const g = c.getContext("2d");
      return (t) => {
        const w = c.width, h = c.height, sp = 260 * t;
        g.fillStyle = "#58b6ff"; g.fillRect(0, 0, w, h);
        for (let k = 0; k < 5; k++) { g.fillStyle = `hsl(${120 + k * 8} 45% ${30 + k * 6}%)`; const off = (sp * (0.2 + k * 0.2)) % 160; for (let x = -160; x < w + 160; x += 160) g.fillRect(x - off, h * (0.42 + k * 0.1), 120, h); }
        g.fillStyle = "#6b4b2a"; g.fillRect(0, h * 0.84, w, h);
        for (let x = -(sp % 90); x < w; x += 90) { g.fillStyle = "#7fd04c"; g.fillRect(x, h * 0.83, 70, 14); }
        const jy = Math.abs(Math.sin(t * 3.1)) * 90;
        g.fillStyle = "#fff"; g.fillRect(w * 0.3, h * 0.83 - 60 - jy, 34, 60);
      };
    }
  };
})();
