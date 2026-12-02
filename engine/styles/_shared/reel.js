// Shared runtime for style pages. A style calls R.boot({build, draw}) and gets window.setup / window.seek, the
// word-by-word captions, the end card, the progress line and grain. Everything is drawn from t alone: no timers.
(() => {
  const R = (window.R = {});

  // ---------- maths ----------
  R.clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  R.lerp = (a, b, p) => a + (b - a) * p;
  R.prog = (t, a, b) => (b <= a ? (t >= a ? 1 : 0) : R.clamp((t - a) / (b - a)));
  R.ease = {
    out: (p) => 1 - Math.pow(1 - p, 3),
    out5: (p) => 1 - Math.pow(1 - p, 5),
    in: (p) => p * p * p,
    inOut: (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    back: (p) => { const c = 1.70158, d = c + 1; return 1 + d * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); },
    elastic: (p) => (p === 0 || p === 1 ? p : Math.pow(2, -10 * p) * Math.sin((p * 10 - 0.75) * ((2 * Math.PI) / 3)) + 1),
  };
  // eased progress of t through [a, a + d]
  R.in = (t, a, d = 0.35, e = "out") => R.ease[e](R.prog(t, a, a + d));
  // a quick bump to 1 and back after each time in `ats` (punch-in zooms, flashes)
  R.bump = (t, ats, d = 0.3) => { let v = 0; for (const a of ats) if (t >= a && t < a + d) v = Math.max(v, 1 - R.ease.out(R.prog(t, a, a + d))); return v; };
  R.rng = (seed) => { let s = typeof seed === "number" ? seed : [...String(seed)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7); return () => { s = (s + 0x6d2b79f5) | 0; let x = Math.imul(s ^ (s >>> 15), 1 | s); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; }; };
  // smooth deterministic wobble in -1..1
  R.wave = (t, f = 1, ph = 0) => Math.sin(t * f * Math.PI * 2 + ph);
  R.shake = (t, amp, seed = 1) => [amp * (Math.sin(t * 47 + seed) * 0.6 + Math.sin(t * 83 + seed * 2) * 0.4), amp * (Math.sin(t * 59 + seed * 3) * 0.6 + Math.sin(t * 71 + seed) * 0.4)];

  // ---------- text ----------
  R.esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  // *word* -> caption yellow, | -> line break
  R.mark = (s, cls = "hl") => R.esc(s).replace(/\*([^*]+)\*/g, `<span class="${cls}">$1</span>`).replace(/\s*\|\s*/g, "<br>");
  R.plain = (s) => String(s ?? "").replace(/\*/g, "");
  R.parts = (s) => String(s ?? "").split("|").map((x) => x.trim()).filter(Boolean);
  R.lines = (s) => String(s ?? "").split("|").map((x) => x.trim());
  // "$4,000.50" -> {pre: "$", value: 4000.5, post: "", dec: 2, comma: true}
  R.num = (s) => {
    const m = String(s).match(/^(.*?)(-?\d[\d,]*\.?\d*)(.*)$/);
    if (!m) return null;
    const raw = m[2], dec = raw.includes(".") ? raw.split(".")[1].length : 0;
    return { pre: m[1], value: parseFloat(raw.replace(/,/g, "")), post: m[3], dec, comma: raw.includes(",") || Math.abs(parseFloat(raw.replace(/,/g, ""))) >= 10000 };
  };
  R.fmt = (n, v) => { const s = v.toFixed(n.dec); return n.pre + (n.comma ? Number(s).toLocaleString("en-US", { minimumFractionDigits: n.dec, maximumFractionDigits: n.dec }) : s) + n.post; };
  // a number counting up from 0 between a and b seconds
  R.count = (str, t, a, b) => { const n = R.num(str); return n ? R.fmt(n, n.value * R.ease.out(R.prog(t, a, b))) : str; };

  // ---------- DOM ----------
  R.el = (tag, cls, html, parent) => { const n = document.createElement(tag); if (cls) n.className = cls; if (html != null) n.innerHTML = html; if (parent) parent.append(n); return n; };
  R.isMedia = (s) => /\.(png|jpe?g|webp|gif|svg|mp4|webm|mov|m4v)$/i.test(String(s || "").trim());
  R.isVideo = (s) => /\.(mp4|webm|mov|m4v)$/i.test(String(s || "").trim());
  R.url = (p) => { p = String(p || "").trim(); return /^(file|https?|data):/i.test(p) ? p : /^[a-z]:[\\/]/i.test(p) || p.startsWith("/") ? "file:///" + p.replace(/\\/g, "/").replace(/^\/+/, "") : p; };
  R.img = (src) => new Promise((res) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = R.url(src); });
  // largest font size (px) at which el's content fits its own box
  R.fit = (el, max, min = 24) => {
    let lo = min, hi = max;
    el.style.fontSize = hi + "px";
    if (el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1) return hi;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; el.style.fontSize = mid + "px"; if (el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1) lo = mid; else hi = mid; }
    el.style.fontSize = lo + "px";
    return lo;
  };
  R.css = (el, o) => { for (const k in o) el.style[k] = o[k]; return el; };
  R.tf = (el, x = 0, y = 0, s = 1, r = 0, o) => { el.style.transform = `translate(${x}px,${y}px) scale(${s}) rotate(${r}deg)`; if (o != null) el.style.opacity = o; };

  // ---------- timeline ----------
  // the beat at t: {i, b, p: 0..1 through it, at: seconds into it}
  R.beat = (t) => {
    const bs = R.reel.beats;
    let i = bs.findIndex((b) => t < b.end);
    if (i < 0) i = bs.length - 1;
    const b = bs[i];
    return { i, b, p: R.prog(t, b.start, b.end), at: t - b.start };
  };
  R.starts = () => R.reel.beats.map((b) => b.start);
  R.contentEnd = () => R.reel.beats.at(-1).end;
  // the words of a beat said by t, as text (typing in sync with the voice)
  R.said = (b, t) => b.words.filter((w) => w.start <= t).map((w) => w.w).join(" ");
  R.saidCount = (b, t) => b.words.filter((w) => w.start <= t).length;
  // the time the k-th part of a "a | b | c" beat starts, spread over the voice of that beat
  R.partTimes = (b, n) => {
    if (n <= 1) return [b.start];
    const ws = b.words.length ? b.words : [{ start: b.start, end: b.end }];
    return Array.from({ length: n }, (_, k) => (k === 0 ? b.start : ws[Math.min(ws.length - 1, Math.floor((ws.length * k) / n))].start));
  };

  // ---------- captions ----------
  class Captions {
    constructor(parent, reel, o = {}) {
      this.o = { max: 3, chars: 16, y: reel.h * 0.63, size: 82, look: "", gap: 0.35, ...o };
      this.el = R.el("div", "cap " + this.o.look, "", parent);
      this.el.setAttribute("data-caption", "");
      this.el.style.top = this.o.y + "px";
      this.el.style.fontSize = this.o.size + "px";
      this.el.style.transform = "translateY(-50%)";
      this.chunks = [];
      for (const b of reel.beats) {
        let cur = [];
        const flush = () => { if (cur.length) this.chunks.push(cur); cur = []; };
        b.words.forEach((w, k) => {
          const prev = cur.at(-1);
          if (prev && (w.start - prev.end > this.o.gap || cur.length >= this.o.max || (cur.map((x) => x.w).join(" ") + " " + w.w).length > this.o.chars)) flush();
          cur.push(w);
          if (/[.!?;:,]$/.test(w.w) && cur.length > 1) flush();
        });
        flush();
      }
      this.chunks = this.chunks.map((c, k, all) => ({ words: c, start: c[0].start, end: Math.min(all[k + 1]?.[0].start ?? 1e9, c.at(-1).end + 0.55) }));
      this.shown = -1;
    }
    update(t) {
      const k = this.chunks.findIndex((c) => t >= c.start && t < c.end);
      if (k !== this.shown) {
        this.shown = k;
        this.el.innerHTML = k < 0 ? "" : this.chunks[k].words.map((w) => `<span>${R.esc(R.plain(w.w))}</span>`).join("");
      }
      if (k < 0) return;
      const c = this.chunks[k], spans = this.el.children;
      let on = -1;
      c.words.forEach((w, j) => { if (w.start <= t) on = j; });
      for (let j = 0; j < spans.length; j++) {
        spans[j].classList.toggle("on", j === on);
        const pop = j === on ? 1 + 0.1 * (1 - R.in(t, c.words[j].start, 0.16)) : 1;
        spans[j].style.transform = `scale(${pop})`;
      }
      const s = 0.82 + 0.18 * R.in(t, c.start, 0.14, "back");
      this.el.style.transform = `translateY(-50%) scale(${s})`;
    }
  }
  R.Captions = Captions;

  // ---------- pieces ----------
  // the hook as white boxes, one per line ("|" or auto split), starred word on yellow
  R.hookCard = (parent, text, o = {}) => {
    const el = R.el("div", "hook " + (o.cls || ""), "", parent);
    let parts = R.parts(text);
    if (parts.length === 1 && R.plain(text).length > (o.wrap || 16)) {
      const ws = parts[0].split(/\s+/), half = R.plain(parts[0]).length / 2;
      let acc = 0, k = 0;
      while (k < ws.length - 1 && acc + R.plain(ws[k]).length < half) acc += R.plain(ws[k++]).length + 1;
      parts = [ws.slice(0, Math.max(1, k)).join(" "), ws.slice(Math.max(1, k)).join(" ")];
    }
    parts.forEach((p, k) => { // a *starred phrase* split over two lines keeps its yellow on both
      if ((p.match(/\*/g) || []).length % 2) { p += "*"; if (parts[k + 1] != null) parts[k + 1] = "*" + parts[k + 1]; }
      R.el("div", "ln", R.mark(p), el);
    });
    if (o.size) el.querySelectorAll(".ln").forEach((l) => (l.style.fontSize = o.size + "px"));
    return el;
  };
  R.endCard = (parent, reel) => {
    const e = reel.end_card;
    const el = R.el("div", "endcard", "", parent);
    const name = (reel.brand && reel.brand.name) || "";
    R.el("div", "av", R.esc((name || e.title || "?").trim()[0] || "?").toUpperCase(), el);
    R.el("div", "t", R.mark(e.title), el);
    R.el("div", "cta", R.esc(e.cta), el);
    const a = reel.beats.at(-1).end;
    return (t) => {
      const p = R.in(t, a, 0.4);
      el.style.opacity = p;
      el.style.transform = `scale(${1.06 - 0.06 * p})`;
      el.children[2].style.transform = `scale(${1 + 0.05 * R.wave(t, 1.2)})`;
    };
  };
  R.grain = (parent) => {
    const c = document.createElement("canvas");
    c.width = c.height = 256;
    const g = c.getContext("2d"), d = g.createImageData(256, 256), rnd = R.rng(42);
    for (let i = 0; i < d.data.length; i += 4) { const v = rnd() * 255; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255; }
    g.putImageData(d, 0, 0);
    const el = R.el("div", "grain", "", parent);
    el.style.backgroundImage = `url(${c.toDataURL()})`;
    return (t) => { const f = Math.floor(t * 24), r = R.rng(f); el.style.backgroundPosition = `${Math.floor(r() * 256)}px ${Math.floor(r() * 256)}px`; };
  };

  // videos placed by a style (e.g. a background recording): seek() sets each one's time and waits for the frame
  const videos = [];
  R.video = (parent, src, o = {}) => {
    const v = R.el("video", o.cls || "fill", null, parent);
    v.muted = true; v.preload = "auto"; v.playsInline = true; v.src = R.url(src);
    v.style.objectFit = o.fit || "cover";
    const rec = { v, from: o.from || 0, loop: o.loop !== false, ready: new Promise((res) => { v.onloadeddata = res; v.onerror = res; }) };
    videos.push(rec);
    return v;
  };
  const seekVideo = (rec, t) => new Promise((res) => {
    const d = rec.v.duration || 0;
    if (!d) return res();
    let at = rec.from + t;
    at = rec.loop ? at % d : Math.min(at, d - 0.05);
    if (Math.abs(rec.v.currentTime - at) < 0.001) return res();
    const done = () => { rec.v.removeEventListener("seeked", done); res(); };
    rec.v.addEventListener("seeked", done);
    rec.v.currentTime = at;
    setTimeout(done, 1500);
  });

  // ---------- boot ----------
  // opts: {build(reel, stage), draw(t, reel), captions: {y, size, look, max} | false, progress: bool, grain: bool}
  R.boot = (opts) => {
    let draw = () => {}, caps = null, end = null, grain = null, bar = null;
    window.setup = async (reel) => {
      R.reel = reel;
      document.documentElement.dataset.theme = reel.theme || "dark";
      const st = (R.stage = document.getElementById("stage") || R.el("div", "", null, document.body));
      st.id = "stage";
      st.style.width = reel.w + "px";
      st.style.height = reel.h + "px";
      R.W = reel.w; R.H = reel.h; R.tall = reel.h / reel.w > 1.5;
      if (!R.tall) { // pictures (1080x1350, 1080x1080) and 16:9 have no app buttons over them
        const r = document.documentElement.style;
        r.setProperty("--safe-top", Math.round(reel.h * 0.06) + "px");
        r.setProperty("--safe-bottom", Math.round(reel.h * 0.06) + "px");
      }
      await Promise.all(["900 40px Inter", "700 40px 'Space Grotesk'", "500 40px 'JetBrains Mono'", "400 40px Inter"].map((f) => document.fonts.load(f)));
      draw = opts.draw || draw;
      const info = (await opts.build(reel, st)) || {};
      await Promise.all(videos.map((v) => v.ready));
      await document.fonts.ready;
      const capOpts = typeof opts.captions === "function" ? opts.captions(reel) : opts.captions;
      if (reel.captions && capOpts !== false) caps = new Captions(st, reel, capOpts || {});
      if (reel.end_card && opts.endCard !== false) end = R.endCard(st, reel);
      if (opts.grain !== false) grain = R.grain(st);
      if (opts.progress) bar = R.el("div", "progress", "", st);
      return { duration: info.duration || reel.duration };
    };
    window.seek = (t) => {
      draw(t, R.reel);
      caps?.update(t);
      end?.(t);
      grain?.(t);
      if (bar) bar.style.width = (100 * R.clamp(t / R.contentEnd())).toFixed(2) + "%";
      if (videos.length) return Promise.all(videos.map((v) => seekVideo(v, t)));
    };
  };
})();
