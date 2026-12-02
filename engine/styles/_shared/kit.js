// Cliprione drawn-style kit: timing, words, captions, easing, a painter with looks (flat, ink, sketch, line, gray),
// the 2D cast, props and places every drawn style shares, and a small flat-shaded 3D renderer.
// Each drawn style keeps its own copy next to its index.html, so one style folder stands on its own.
(() => {
  const K = (window.K = {});
  const TAU = Math.PI * 2;
  K.TAU = TAU;
  K.YELLOW = "#FFD84D";
  K.clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
  K.lerp = (a, b, k) => a + (b - a) * k;
  K.seg = (t, a, b) => K.clamp((t - a) / (b - a || 1e-6));
  K.ease = {
    in: (k) => k * k,
    out: (k) => 1 - (1 - k) * (1 - k),
    io: (k) => (k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2),
    back: (k) => 1 + 2.70158 * (k - 1) ** 3 + 1.70158 * (k - 1) ** 2,
    elastic: (k) => (k <= 0 ? 0 : k >= 1 ? 1 : 2 ** (-10 * k) * Math.sin(((k * 10 - 0.75) * TAU) / 3) + 1),
    bounce: (k) => {
      const n = 7.5625, d = 2.75;
      if (k < 1 / d) return n * k * k;
      if (k < 2 / d) return n * (k -= 1.5 / d) * k + 0.75;
      if (k < 2.5 / d) return n * (k -= 2.25 / d) * k + 0.9375;
      return n * (k -= 2.625 / d) * k + 0.984375;
    },
  };
  K.hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  K.noise = (x, seed = 0) => {
    const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
    return K.lerp(K.hash(i + seed * 57.3), K.hash(i + 1 + seed * 57.3), u) * 2 - 1;
  };
  K.wave = (t, hz = 1, ph = 0) => Math.sin((t * hz + ph) * TAU);
  K.hex = (c) => { c = c.replace("#", ""); if (c.length === 3) c = [...c].map((x) => x + x).join(""); const n = parseInt(c, 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
  K.rgb = (r, g, b, a = 1) => `rgba(${r | 0},${g | 0},${b | 0},${a})`;
  K.mixc = (c1, c2, k) => { const a = K.hex(c1), b = K.hex(c2); return K.rgb(K.lerp(a[0], b[0], k), K.lerp(a[1], b[1], k), K.lerp(a[2], b[2], k)); };
  K.shade = (c, k) => (k >= 0 ? K.mixc(c, "#ffffff", k) : K.mixc(c, "#000000", -k));
  K.luma = (c) => { const [r, g, b] = K.hex(c); return 0.299 * r + 0.587 * g + 0.114 * b; };

  // ---------- reel timing ----------
  const WORDS_RE = /\S+/g;
  K.init = (reel, opts = {}) => {
    const R = (K.R = reel || {});
    R.w = R.w || opts.w || 1080;
    R.h = R.h || opts.h || 1920;
    R.fields = R.fields || {};
    R.beats = (R.beats || []).filter((b) => b && (b.text || b.say));
    if (!R.beats.length) R.beats = [{ text: R.hook || R.title || "Add beats to this reel", say: "" }];
    let t = 0.15;
    for (const b of R.beats) {
      const said = (b.say || b.text || "").match(WORDS_RE) || [];
      if (!(b.end > b.start)) {
        const d = b.seconds || Math.max(1.6, said.length * 0.36 + 0.5);
        b.start = t; b.end = t + d;
      }
      t = b.end;
      if (!b.words || !b.words.length) {
        const a = b.start + 0.08, span = Math.max(0.3, b.end - b.start - 0.2), n = Math.max(1, said.length);
        b.words = said.map((w, i) => ({ w, start: a + (span * i) / n, end: a + (span * (i + 0.9)) / n }));
      }
      b.chunks = K.chunk(b.words, opts.chunk || 4);
    }
    const last = R.beats[R.beats.length - 1].end;
    R.tail = R.end_card ? 2.4 : 0.35;
    K.dur = Math.max(last + R.tail, Number(R.duration) || 0);
    R.endAt = K.dur - (R.end_card ? 2.4 : 0);
    if (!opts.noCanvas) {
      document.body.style.cssText = "margin:0;overflow:hidden;background:#000";
      const c = (K.canvas = document.createElement("canvas"));
      c.width = R.w; c.height = R.h;
      c.style.cssText = `display:block;width:${R.w}px;height:${R.h}px`;
      document.body.replaceChildren(c);
      K.ctx = c.getContext("2d");
    }
    R.beats.forEach((b, i) => (b.tags = K.parse(b, i)));
    return { duration: K.dur };
  };
  K.chunk = (words, max) => {
    const out = [];
    let cur = [];
    words.forEach((w, i) => {
      cur.push(i);
      if (cur.length >= max || /[.,!?;:]$/.test(w.w)) { out.push(cur); cur = []; }
    });
    if (cur.length) out.push(cur);
    return out;
  };
  K.beatAt = (t) => {
    const B = K.R.beats;
    let i = 0;
    while (i < B.length - 1 && t >= B[i + 1].start) i++;
    const b = B[i], d = b.end - b.start;
    return { i, b, lt: t - b.start, d, p: K.clamp((t - b.start) / d), n: B.length, prev: B[i - 1], next: B[i + 1] };
  };
  K.wordAt = (b, t) => { let k = -1; b.words.forEach((w, i) => { if (t >= w.start) k = i; }); return k; };
  // mouth openness 0..1 from the word timing: characters talk in sync with the voice
  K.mouth = (t, beat) => {
    const b = beat || K.beatAt(t).b;
    for (const w of b.words) {
      if (t >= w.start && t <= w.end + 0.03) {
        const k = (t - w.start) / Math.max(0.08, w.end - w.start);
        return 0.25 + 0.75 * Math.abs(Math.sin(k * Math.PI * Math.max(1, Math.round(w.w.length / 3))));
      }
    }
    return 0;
  };
  K.blink = (t, seed = 0) => { const p = (t + K.hash(seed) * 3) % 3.3; return p < 0.12 ? 1 - Math.abs(p - 0.06) / 0.06 : 0; };

  // ---------- reading the beat: places, props, moods, numbers ----------
  const DICT = {
    prop: {
      money: "money cash dollars dollar paid pay salary bucks rich million millions billion billions fortune earned profit $",
      coin: "coin coins penny cents crypto bitcoin", gold: "gold", phone: "phone call called text app",
      car: "car cars drive drove truck taxi", house: "house home apartment rent mansion", rocket: "rocket launch",
      planet: "planet earth world mars", fire: "fire burn burned burning flames hot", clock: "clock hour hours minute minutes late time years day days",
      laptop: "computer laptop code internet online website", chart: "stock stocks market chart grew grow growth crash invest invested shares",
      trophy: "win won winner champion trophy prize", burger: "burger food eat ate hungry meal", pizza: "pizza pizzas",
      bomb: "bomb explode exploded boom", heart: "love girlfriend boyfriend date heart wife husband", skull: "dead die died death killed",
      bolt: "power electric energy lightning", key: "key secret unlock", gift: "gift free bonus", diamond: "diamond diamonds jewel",
      crown: "king queen crown", bag: "bag sack", question: "why how what who", paperclip: "paperclip paperclips clip",
      can: "soda pepsi drink can cola", ticket: "ticket tickets", bill: "bill banknote note", letter: "letter mail email",
      book: "book books learn study", sword: "sword battle", tree: "tree trees", water: "water rain ocean", ice: "ice cold freeze frozen snow",
      shovel: "shovel dig digging", hammer: "build built hammer tool", jet: "jet plane flight fly flew airport", bread: "bread loaf",
    },
    place: {
      city: "city town downtown", street: "street road", office: "office boss job work company meeting", home: "home room bed bedroom kitchen",
      bank: "bank vault loan", shop: "store shop buy bought sold sell market", space: "space orbit moon stars galaxy",
      nature: "forest park woods camp mountain", desert: "desert sand", beach: "beach island sea", night: "night midnight",
      stage: "show stage crowd fans tv", school: "school class teacher", airport: "airport",
    },
    mood: {
      happy: "happy love great win won rich laugh best yes perfect free", sad: "sad lost broke cried poor alone nothing",
      shock: "shock suddenly insane crazy never realized wait actually", angry: "angry mad furious hate fired", think: "think why how what idea plan wonder",
    },
    action: { run: "run ran chase chased escape fled", walk: "walk walked went go came", jump: "jump jumped celebrate", point: "this look here", fall: "fall fell crash crashed", fight: "fight punch hit attack" },
  };
  const LOOK = {};
  for (const [cat, m] of Object.entries(DICT)) for (const [k, words] of Object.entries(m)) for (const w of words.split(" ")) (LOOK[w] ||= []).push([cat, k]);
  K.DICT = DICT;
  K.parse = (b, i) => {
    const tags = { place: null, props: [], mood: null, action: null, num: null, side: null, card: false, choice: null, words: [] };
    const vis = String(b.visual || "");
    for (const m of vis.matchAll(/(\w+):([^\s|]+)/g)) {
      const [, k, v] = m;
      if (k === "prop") tags.props.push(v);
      else if (k === "choice") tags.choice = v.split("/").map((s) => s.replace(/_/g, " "));
      else tags[k] = v.replace(/_/g, " ");
    }
    if (/\bcard\b/.test(vis)) tags.card = true;
    const text = `${vis.replace(/\w+:\S+/g, "")} ${b.text || ""} ${b.say || ""}`.toLowerCase();
    if (text.includes("$")) tags.props.push("money");
    for (const w of text.match(/[a-z$?!']+/g) || []) for (const [cat, k] of LOOK[w] || []) {
      if (cat === "prop" && !tags.props.includes(k)) tags.props.push(k);
      else if (cat !== "prop" && !tags[cat]) tags[cat] = k;
    }
    if (!tags.mood) tags.mood = /!/.test(b.text || "") ? "shock" : /\?/.test(b.text || "") ? "think" : null;
    const nm = (b.text || b.say || "").match(/\$?\d[\d,.]*\s*(k|m|bn|million|billion|trillion|thousand|%)?/i);
    if (nm) tags.num = K.number(nm[0]);
    tags.props = [...new Set(tags.props)];
    return tags;
  };
  K.number = (s) => {
    s = s.replace(/[,.\s]+$/, "");
    const cash = s.includes("$"), m = s.match(/([\d,.]+)\s*(k|m|bn|million|billion|trillion|thousand|%)?/i);
    let v = parseFloat(m[1].replace(/,/g, "")) || 0;
    const u = (m[2] || "").toLowerCase();
    const mult = { k: 1e3, thousand: 1e3, m: 1e6, million: 1e6, bn: 1e9, billion: 1e9, trillion: 1e12 }[u] || 1;
    const year = !cash && !u && /^\d{4}$/.test(m[1]) && v >= 1000 && v <= 2200;
    return { value: v * mult, cash, pct: u === "%", text: s.trim(), unit: u, year };
  };
  K.fmtNum = (v, n = {}) => {
    if (n.year) return String(Math.round(v));
    const a = Math.abs(v);
    let s = a >= 1e12 ? (v / 1e12).toFixed(a >= 1e13 ? 0 : 1) + " TRILLION" : a >= 1e9 ? (v / 1e9).toFixed(a >= 1e10 ? 0 : 1) + " BILLION"
      : a >= 1e6 ? (v / 1e6).toFixed(a >= 1e7 ? 0 : 1) + " MILLION" : Math.round(v).toLocaleString("en-US");
    s = s.replace(".0 ", " ");
    return (n.cash ? "$" : "") + s + (n.pct ? "%" : "");
  };

  // ---------- text ----------
  K.font = (size, family, weight = 900) => `${weight} ${Math.round(size)}px ${family}`;
  K.wrap = (ctx, text, maxW) => {
    const out = [];
    let line = "";
    for (const w of String(text).split(/\s+/)) {
      const tryL = line ? line + " " + w : w;
      if (ctx.measureText(tryL).width > maxW && line) { out.push(line); line = w; } else line = tryL;
    }
    if (line) out.push(line);
    return out;
  };
  // text with a thick outline, the way short-video captions are set
  K.text = (ctx, s, x, y, o = {}) => {
    ctx.save();
    ctx.font = o.font || K.font(o.size || 60, "'Arial Black', 'Segoe UI Black', sans-serif");
    ctx.textAlign = o.align || "center";
    ctx.textBaseline = o.base || "middle";
    ctx.lineJoin = "round";
    if (o.shadow) { ctx.shadowColor = o.shadow; ctx.shadowBlur = o.blur ?? 0; ctx.shadowOffsetY = o.sy ?? 8; }
    if (o.stroke) { ctx.strokeStyle = o.stroke; ctx.lineWidth = o.lw || 12; ctx.strokeText(s, x, y); ctx.shadowColor = "transparent"; }
    ctx.fillStyle = o.fill || "#fff";
    ctx.fillText(s, x, y);
    ctx.restore();
  };
  K.textBlock = (ctx, s, x, y, maxW, o = {}) => {
    ctx.save();
    ctx.font = o.font;
    const lines = K.wrap(ctx, s, maxW), lh = o.lh || 1.15 * (o.size || 60);
    ctx.restore();
    const y0 = y - ((lines.length - 1) * lh) / 2;
    lines.forEach((l, i) => K.text(ctx, l, x, y0 + i * lh, o));
    return lines.length * lh;
  };

  // ---------- captions: word by word, the spoken word in caption yellow ----------
  // o: {y, size, font, upper, maxW, fill, hi, stroke, lw, box, boxColor, pop, align, x, lh, shadow}
  K.caption = (ctx, t, o = {}) => {
    const R = K.R;
    if (R.captions === false || t > R.endAt) return;
    const { b } = K.beatAt(t);
    if (t > b.end + 0.25) return;
    const k = K.wordAt(b, t);
    const ci = Math.max(0, b.chunks.findIndex((c) => c.includes(Math.max(0, k))));
    const chunk = b.chunks[ci];
    if (!chunk) return;
    const size = o.size || R.w * 0.075, maxW = o.maxW || R.w * 0.82, up = o.upper !== false;
    ctx.save();
    ctx.font = o.font || K.font(size, "'Arial Black', 'Segoe UI Black', sans-serif");
    const words = chunk.map((i) => ({ i, s: up ? b.words[i].w.toUpperCase() : b.words[i].w }));
    const space = ctx.measureText(" ").width;
    const lines = [[]];
    let lw = 0;
    for (const w of words) {
      w.wd = ctx.measureText(w.s).width;
      if (lw + w.wd > maxW && lines[lines.length - 1].length) { lines.push([]); lw = 0; }
      lines[lines.length - 1].push(w);
      lw += w.wd + space;
    }
    const lh = o.lh || size * 1.12, y0 = (o.y ?? R.h * 0.7) - ((lines.length - 1) * lh) / 2, cx = o.x ?? R.w / 2;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.lineJoin = "round";
    lines.forEach((ln, li) => {
      const total = ln.reduce((a, w) => a + w.wd, 0) + space * (ln.length - 1);
      let x = o.align === "left" ? cx : cx - total / 2;
      const y = y0 + li * lh;
      if (o.box) {
        ctx.fillStyle = o.boxColor || "rgba(0,0,0,.72)";
        const pad = size * 0.28;
        ctx.beginPath();
        ctx.roundRect(x - pad, y - lh / 2 - pad * 0.2, total + pad * 2, lh + pad * 0.4, size * 0.18);
        ctx.fill();
      }
      for (const w of ln) {
        const on = w.i === k, said = w.i <= k;
        const pop = on && o.pop !== false ? 1 + 0.14 * (1 - K.ease.out(K.seg(t, b.words[w.i].start, b.words[w.i].start + 0.14))) : 1;
        ctx.save();
        ctx.translate(x + w.wd / 2, y);
        ctx.scale(pop, pop);
        if (o.shadow) { ctx.shadowColor = o.shadow; ctx.shadowOffsetY = size * 0.08; }
        if (o.stroke !== null) { ctx.strokeStyle = on && o.hiStroke ? o.hiStroke : o.stroke || "#14151a"; ctx.lineWidth = o.lw || size * 0.2; ctx.strokeText(w.s, -w.wd / 2, 0); }
        ctx.shadowColor = "transparent";
        ctx.fillStyle = on ? o.hi || K.YELLOW : said || !o.dim ? o.fill || "#fff" : o.dim;
        ctx.fillText(w.s, -w.wd / 2, 0);
        ctx.restore();
        x += w.wd + space;
      }
    });
    ctx.restore();
  };

  // end card: title and call to action over the last seconds
  K.endCard = (ctx, t, o = {}) => {
    const R = K.R;
    if (!R.end_card || t < R.endAt) return;
    const k = K.ease.out(K.seg(t, R.endAt, R.endAt + 0.45));
    ctx.save();
    ctx.globalAlpha = k;
    ctx.fillStyle = o.bg || "rgba(10,11,14,.86)";
    ctx.fillRect(0, 0, R.w, R.h);
    const s = R.w / 1080;
    ctx.translate(0, (1 - k) * 60 * s);
    K.textBlock(ctx, R.end_card.title || R.title || "", R.w / 2, R.h * 0.44, R.w * 0.8, { font: o.font || K.font(86 * s, "'Arial Black', sans-serif"), size: 86 * s, fill: o.fg || "#fff", stroke: o.stroke, lw: 14 * s });
    if (R.end_card.cta) {
      const y = R.h * 0.58, pulse = 1 + 0.04 * K.wave(t, 1.6);
      ctx.translate(R.w / 2, y);
      ctx.scale(pulse, pulse);
      ctx.font = o.ctaFont || K.font(52 * s, "'Arial Black', sans-serif");
      const wd = ctx.measureText(R.end_card.cta).width + 80 * s;
      ctx.fillStyle = o.ctaBg || K.YELLOW;
      ctx.beginPath(); ctx.roundRect(-wd / 2, -50 * s, wd, 100 * s, 50 * s); ctx.fill();
      K.text(ctx, R.end_card.cta, 0, 4 * s, { font: ctx.font, fill: o.ctaFg || "#16181d" });
    }
    ctx.restore();
  };

  // ---------- painter: one shape vocabulary, several looks ----------
  // look: flat (fill + outline), ink (fill + heavy outline), sketch (wobbly hand-drawn lines), line (glowing outline only), gray (1930s film)
  const P = (K.P = { look: "flat", pal: {}, ink: "#17171d", lw: 6, boil: 0, seed: 0, glow: "#7dffb2", alpha: 1 });
  K.PAL = {
    skin: "#f2c39b", skin2: "#8a5a3c", shirt: "#ef7d2d", shirt2: "#3f7fd6", pants: "#2c3446", hair: "#2a1d17", white: "#ffffff", dark: "#24252c",
    money: "#7cc46a", money2: "#4d9a45", gold: "#ffc531", gold2: "#d89611", metal: "#b8c2cc", metal2: "#7d8894", wood: "#c98a4b", wood2: "#94602f",
    leaf: "#58b85a", leaf2: "#3c8f45", sky: "#7cc6f5", sky2: "#d8f0ff", red: "#e8473c", blue: "#3f7fd6", green: "#4cb05a", orange: "#ef7d2d",
    yellow: "#ffd84d", pink: "#f58fb0", glass: "#bfe6ff", fire: "#ff8a1f", fire2: "#ffd23f", ground: "#e7c48b", road: "#5b5f68", wall: "#f4e6cf",
    wall2: "#e2cfb1", brick: "#c8664a", roof: "#d65b3f", water: "#3ea3e0", sand: "#f1d79c", night: "#1c2340", stone: "#a5a19a", paper: "#fbf6ea", black: "#1a1a1f",
  };
  K.col = (c) => {
    if (typeof c !== "string") return c;
    let v = P.pal[c] || K.PAL[c] || c;
    if (P.look === "gray" && v[0] === "#") { const l = K.luma(v); return K.rgb(l * 0.92 + 8, l * 0.9 + 8, l * 0.86 + 6); }
    if (P.wash && v[0] === "#") return K.mixc(v, P.wash, P.washK ?? 0.5);
    return v;
  };
  const jit = (i, a) => (K.hash(i * 12.9898 + P.seed * 7.13 + P.boil * 3.7) - 0.5) * a;
  const shapeLW = (o) => (o.lw ?? P.lw) * (P.look === "ink" ? 1.35 : 1);
  K.shape = (pts, o = {}) => {
    const ctx = K.ctx, close = o.close !== false;
    ctx.save();
    ctx.globalAlpha *= (o.alpha ?? 1) * P.alpha;
    const trace = (amp, off) => {
      ctx.beginPath();
      pts.forEach((p, i) => {
        const x = p[0] + (amp ? jit(i + off, amp) : 0), y = p[1] + (amp ? jit(i + off + 91, amp) : 0);
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      });
      if (close) ctx.closePath();
    };
    ctx.lineJoin = ctx.lineCap = "round";
    const fill = o.fill && close ? K.col(o.fill) : null;
    if (P.look === "line") {
      trace(0, 0);
      if (fill && o.solid) { ctx.fillStyle = "rgba(0,0,0,.85)"; ctx.fill(); }
      ctx.strokeStyle = o.glow || P.glow;
      ctx.shadowColor = o.glow || P.glow;
      ctx.shadowBlur = 18;
      ctx.lineWidth = (o.lw ?? P.lw) * 0.7;
      if (o.stroke !== false || !fill) ctx.stroke();
    } else if (P.look === "sketch") {
      if (fill) { trace(0, 0); ctx.fillStyle = fill; ctx.fill(); }
      if (o.stroke !== false) {
        ctx.strokeStyle = typeof o.stroke === "string" ? K.col(o.stroke) : P.ink;
        ctx.lineWidth = (o.lw ?? P.lw) * 0.75;
        trace(P.lw * 0.9, 0); ctx.stroke();
        ctx.globalAlpha *= 0.55; ctx.lineWidth *= 0.6;
        trace(P.lw * 1.1, 37); ctx.stroke();
      }
    } else {
      trace(0, 0);
      if (fill) { ctx.fillStyle = fill; ctx.fill(); }
      if (o.stroke !== false) { ctx.strokeStyle = typeof o.stroke === "string" ? K.col(o.stroke) : P.ink; ctx.lineWidth = shapeLW(o); ctx.stroke(); }
    }
    ctx.restore();
  };
  const dens = (len) => Math.max(2, Math.ceil(len / (P.look === "sketch" ? 26 : 400)));
  K.rectPts = (x, y, w, h, r = 0) => {
    const pts = [];
    r = Math.min(r, w / 2, h / 2);
    const edge = (x0, y0, x1, y1) => { const n = dens(Math.hypot(x1 - x0, y1 - y0)); for (let i = 0; i < n; i++) pts.push([K.lerp(x0, x1, i / n), K.lerp(y0, y1, i / n)]); };
    const arc = (cx, cy, a0) => { for (let i = 0; i < 6; i++) { const a = a0 + (i / 6) * (Math.PI / 2); pts.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); } };
    if (r > 0) {
      edge(x + r, y, x + w - r, y); arc(x + w - r, y + r, -Math.PI / 2);
      edge(x + w, y + r, x + w, y + h - r); arc(x + w - r, y + h - r, 0);
      edge(x + w - r, y + h, x + r, y + h); arc(x + r, y + h - r, Math.PI / 2);
      edge(x, y + h - r, x, y + r); arc(x + r, y + r, Math.PI);
    } else { edge(x, y, x + w, y); edge(x + w, y, x + w, y + h); edge(x + w, y + h, x, y + h); edge(x, y + h, x, y); }
    return pts;
  };
  K.ellPts = (x, y, rx, ry, a0 = 0, a1 = TAU, n) => {
    n = n || Math.max(20, Math.min(64, Math.round((rx + ry) / 4)));
    const pts = [];
    for (let i = 0; i <= n; i++) { const a = a0 + ((a1 - a0) * i) / n; pts.push([x + Math.cos(a) * rx, y + Math.sin(a) * ry]); }
    return pts;
  };
  K.rect = (x, y, w, h, o = {}) => K.shape(K.rectPts(x, y, w, h, o.r || 0), o);
  K.ell = (x, y, rx, ry, o = {}) => K.shape(K.ellPts(x, y, rx, ry), o);
  K.circ = (x, y, r, o = {}) => K.shape(K.ellPts(x, y, r, r), o);
  K.poly = (pts, o = {}) => K.shape(pts, o);
  K.line = (pts, o = {}) => K.shape(pts, { ...o, close: false, fill: null });
  K.bez = (p0, p1, p2, p3, n = 16) => { const out = []; for (let i = 0; i <= n; i++) { const k = i / n, u = 1 - k; out.push([u * u * u * p0[0] + 3 * u * u * k * p1[0] + 3 * u * k * k * p2[0] + k * k * k * p3[0], u * u * u * p0[1] + 3 * u * u * k * p1[1] + 3 * u * k * k * p2[1] + k * k * k * p3[1]]); } return out; };
  K.star = (x, y, r1, r2, n = 5, rot = -Math.PI / 2) => { const pts = []; for (let i = 0; i < n * 2; i++) { const r = i % 2 ? r2 : r1, a = rot + (i * Math.PI) / n; pts.push([x + Math.cos(a) * r, y + Math.sin(a) * r]); } return pts; };
  K.grad = (x0, y0, x1, y1, stops) => { const g = K.ctx.createLinearGradient(x0, y0, x1, y1); stops.forEach((c, i) => g.addColorStop(i / (stops.length - 1), K.col(c))); return g; };
  K.label = (s, x, y, size, o = {}) => {
    if (P.look === "line") return K.text(K.ctx, s, x, y, { font: K.font(size, o.family || "Consolas, monospace", 700), fill: P.glow, shadow: P.glow, blur: 12, sy: 0 });
    K.text(K.ctx, s, x, y, { font: K.font(size, o.family || "'Arial Black', sans-serif", o.weight || 900), fill: K.col(o.fill || "dark"), stroke: o.stroke, lw: o.lw });
  };
  K.with = (fn, tx = 0, ty = 0, rot = 0, sx = 1, sy = sx) => { const c = K.ctx; c.save(); c.translate(tx, ty); c.rotate(rot); c.scale(sx, sy); fn(); c.restore(); };

  // ---------- props: centered at x, sitting with their bottom near y + s/2, about s wide ----------
  const PR = (K.props = {});
  PR.money = (x, y, s, t = 0) => {
    for (let i = 0; i < 4; i++) {
      const yy = y + s * 0.18 - i * s * 0.11;
      K.rect(x - s * 0.5, yy - s * 0.13, s, s * 0.26, { fill: i % 2 ? "money2" : "money", r: s * 0.03, lw: P.lw * 0.8 });
    }
    K.rect(x - s * 0.08, y - s * 0.28, s * 0.16, s * 0.26, { fill: "paper", lw: P.lw * 0.6 });
    K.label("$", x, y - s * 0.15 - s * 0.03, s * 0.26, { fill: "money2" });
  };
  PR.bill = (x, y, s, t = 0) => {
    K.rect(x - s * 0.5, y - s * 0.24, s, s * 0.48, { fill: "money", r: s * 0.04 });
    K.rect(x - s * 0.42, y - s * 0.17, s * 0.84, s * 0.34, { fill: null, lw: P.lw * 0.5, r: s * 0.03 });
    K.ell(x, y, s * 0.13, s * 0.13, { fill: "money2", lw: P.lw * 0.5 });
    K.label("$", x, y + s * 0.01, s * 0.18, { fill: "paper" });
  };
  PR.coin = (x, y, s, t = 0) => {
    const sq = Math.abs(Math.cos(t * 3));
    K.ell(x, y, s * 0.42 * (0.25 + 0.75 * sq), s * 0.42, { fill: "gold" });
    if (sq > 0.4) { K.ell(x, y, s * 0.3 * sq, s * 0.3, { fill: "gold2", lw: P.lw * 0.5 }); K.label("$", x, y, s * 0.32 * sq + 1, { fill: "gold" }); }
  };
  PR.gold = (x, y, s) => {
    for (const [dx, dy] of [[-0.26, 0.12], [0.26, 0.12], [0, -0.12]]) {
      const cx = x + dx * s, cy = y + dy * s;
      K.poly([[cx - s * 0.3, cy + s * 0.12], [cx + s * 0.3, cy + s * 0.12], [cx + s * 0.22, cy - s * 0.1], [cx - s * 0.22, cy - s * 0.1]], { fill: "gold" });
      K.poly([[cx - s * 0.16, cy - s * 0.04], [cx + s * 0.16, cy - s * 0.04]], { stroke: "gold2", lw: P.lw * 0.5, close: false });
    }
  };
  PR.phone = (x, y, s, t = 0) => {
    K.rect(x - s * 0.26, y - s * 0.48, s * 0.52, s * 0.96, { fill: "dark", r: s * 0.08 });
    K.rect(x - s * 0.21, y - s * 0.4, s * 0.42, s * 0.76, { fill: "glass", r: s * 0.03, lw: P.lw * 0.5 });
    for (let i = 0; i < 3; i++) K.rect(x - s * 0.16 + (i % 2) * s * 0.08, y - s * 0.32 + i * s * 0.2, s * 0.24, s * 0.12, { fill: i % 2 ? "green" : "white", r: s * 0.04, lw: P.lw * 0.4, alpha: K.clamp(t * 2 - i * 0.6) });
  };
  PR.car = (x, y, s, t = 0, o = {}) => {
    const c = o.color || "red";
    K.poly([[x - s * 0.5, y + s * 0.12], [x - s * 0.5, y - s * 0.06], [x - s * 0.3, y - s * 0.1], [x - s * 0.16, y - s * 0.3], [x + s * 0.2, y - s * 0.3], [x + s * 0.34, y - s * 0.1], [x + s * 0.5, y - s * 0.06], [x + s * 0.5, y + s * 0.12]], { fill: c });
    K.poly([[x - s * 0.12, y - s * 0.12], [x - s * 0.06, y - s * 0.25], [x + s * 0.17, y - s * 0.25], [x + s * 0.26, y - s * 0.12]], { fill: "glass", lw: P.lw * 0.6 });
    const sp = t * 8;
    for (const wx of [-0.28, 0.3]) {
      K.circ(x + wx * s, y + s * 0.13, s * 0.11, { fill: "dark" });
      K.circ(x + wx * s, y + s * 0.13, s * 0.045, { fill: "metal", lw: P.lw * 0.4 });
      K.line([[x + wx * s, y + s * 0.13], [x + wx * s + Math.cos(sp) * s * 0.09, y + s * 0.13 + Math.sin(sp) * s * 0.09]], { lw: P.lw * 0.4 });
    }
  };
  PR.house = (x, y, s, t = 0, o = {}) => {
    K.rect(x - s * 0.4, y - s * 0.2, s * 0.8, s * 0.6, { fill: o.wall || "wall" });
    K.poly([[x - s * 0.5, y - s * 0.18], [x, y - s * 0.55], [x + s * 0.5, y - s * 0.18]], { fill: o.roof || "roof" });
    K.rect(x - s * 0.08, y + s * 0.1, s * 0.16, s * 0.3, { fill: "wood" });
    for (const wx of [-0.27, 0.13]) K.rect(x + wx * s, y - s * 0.08, s * 0.14, s * 0.14, { fill: "glass", lw: P.lw * 0.6 });
  };
  PR.rocket = (x, y, s, t = 0) => {
    const fl = 0.8 + 0.2 * K.wave(t, 9);
    K.poly([[x - s * 0.08, y + s * 0.28], [x, y + s * 0.28 + s * 0.3 * fl], [x + s * 0.08, y + s * 0.28]], { fill: "fire", stroke: false });
    K.poly([[x - s * 0.16, y + s * 0.3], [x - s * 0.16, y - s * 0.2], [x, y - s * 0.5], [x + s * 0.16, y - s * 0.2], [x + s * 0.16, y + s * 0.3]], { fill: "white" });
    K.poly([[x - s * 0.16, y + s * 0.05], [x - s * 0.32, y + s * 0.32], [x - s * 0.16, y + s * 0.28]], { fill: "red" });
    K.poly([[x + s * 0.16, y + s * 0.05], [x + s * 0.32, y + s * 0.32], [x + s * 0.16, y + s * 0.28]], { fill: "red" });
    K.circ(x, y - s * 0.12, s * 0.07, { fill: "glass", lw: P.lw * 0.6 });
  };
  PR.planet = (x, y, s, t = 0, o = {}) => {
    K.circ(x, y, s * 0.42, { fill: o.color || "water" });
    const sp = t * 0.15;
    K.with(() => {
      K.ctx.beginPath(); K.ctx.arc(0, 0, s * 0.42, 0, TAU); K.ctx.clip();
      for (let i = 0; i < 4; i++) { const px = (((i * 0.37 + sp) % 1) * 1.6 - 0.8) * s, py = (K.hash(i) - 0.5) * s * 0.6; K.ell(px, py, s * 0.16, s * 0.1, { fill: o.land || "leaf", lw: P.lw * 0.5 }); }
    }, x, y);
    K.circ(x, y, s * 0.42, { fill: null });
  };
  PR.fire = (x, y, s, t = 0) => {
    for (let i = 0; i < 3; i++) {
      const f = 1 + 0.12 * K.wave(t, 3 + i, i * 0.3), w = s * (0.45 - i * 0.12), h = s * (0.9 - i * 0.22) * f;
      const sway = K.noise(t * 2 + i, 3) * s * 0.06;
      K.poly(K.bez([x - w, y + s * 0.4], [x - w * 1.1, y - h * 0.4], [x + sway - w * 0.2, y - h * 0.6], [x + sway, y + s * 0.4 - h]).concat(K.bez([x + sway, y + s * 0.4 - h], [x + w * 0.3, y - h * 0.5], [x + w * 1.1, y - h * 0.3], [x + w, y + s * 0.4])), { fill: ["red", "fire", "fire2"][i], stroke: i === 0 ? undefined : false });
    }
  };
  PR.clock = (x, y, s, t = 0) => {
    K.circ(x, y, s * 0.44, { fill: "white" });
    for (let i = 0; i < 12; i++) { const a = (i / 12) * TAU; K.line([[x + Math.cos(a) * s * 0.34, y + Math.sin(a) * s * 0.34], [x + Math.cos(a) * s * 0.39, y + Math.sin(a) * s * 0.39]], { lw: P.lw * 0.5 }); }
    const a1 = t * 2.2 - Math.PI / 2, a2 = t * 0.18 - Math.PI / 2;
    K.line([[x, y], [x + Math.cos(a1) * s * 0.32, y + Math.sin(a1) * s * 0.32]], { lw: P.lw * 0.7 });
    K.line([[x, y], [x + Math.cos(a2) * s * 0.2, y + Math.sin(a2) * s * 0.2]], { lw: P.lw });
  };
  PR.laptop = (x, y, s, t = 0) => {
    K.poly([[x - s * 0.36, y + s * 0.05], [x - s * 0.3, y - s * 0.42], [x + s * 0.3, y - s * 0.42], [x + s * 0.36, y + s * 0.05]], { fill: "dark" });
    K.poly([[x - s * 0.3, y], [x - s * 0.25, y - s * 0.36], [x + s * 0.25, y - s * 0.36], [x + s * 0.3, y]], { fill: "glass", lw: P.lw * 0.5 });
    for (let i = 0; i < 4; i++) K.line([[x - s * 0.2, y - s * 0.28 + i * s * 0.07], [x - s * 0.2 + s * (0.18 + 0.2 * K.hash(i + Math.floor(t * 3))), y - s * 0.28 + i * s * 0.07]], { lw: P.lw * 0.5, stroke: "blue" });
    K.poly([[x - s * 0.5, y + s * 0.05], [x + s * 0.5, y + s * 0.05], [x + s * 0.44, y + s * 0.14], [x - s * 0.44, y + s * 0.14]], { fill: "metal" });
  };
  PR.chart = (x, y, s, t = 0, o = {}) => {
    const down = o.down;
    K.rect(x - s * 0.5, y - s * 0.4, s, s * 0.8, { fill: "white", r: s * 0.04 });
    const n = 6, k = K.clamp(t * 1.2);
    const pts = [];
    for (let i = 0; i <= n * k; i++) { const v = down ? 1 - i / n : i / n; pts.push([x - s * 0.4 + (i / n) * s * 0.8, y + s * 0.28 - (v * 0.55 + 0.12 * Math.sin(i * 2.1)) * s]); }
    if (pts.length > 1) K.line(pts, { stroke: down ? "red" : "green", lw: P.lw * 1.3 });
    const e = pts[pts.length - 1];
    if (e) K.poly([[e[0], e[1] - s * 0.07], [e[0] + s * 0.07, e[1] + (down ? -0.02 : 0.04) * s], [e[0] - s * 0.05, e[1] + s * 0.05]], { fill: down ? "red" : "green", lw: P.lw * 0.6 });
  };
  PR.trophy = (x, y, s) => {
    K.poly([[x - s * 0.3, y - s * 0.4], [x + s * 0.3, y - s * 0.4], [x + s * 0.24, y - s * 0.05], [x, y + s * 0.08], [x - s * 0.24, y - s * 0.05]], { fill: "gold" });
    K.ell(x - s * 0.33, y - s * 0.25, s * 0.09, s * 0.12, { fill: null });
    K.ell(x + s * 0.33, y - s * 0.25, s * 0.09, s * 0.12, { fill: null });
    K.rect(x - s * 0.05, y + s * 0.06, s * 0.1, s * 0.18, { fill: "gold2" });
    K.rect(x - s * 0.22, y + s * 0.24, s * 0.44, s * 0.14, { fill: "wood", r: s * 0.02 });
    K.poly(K.star(x, y - s * 0.22, s * 0.1, s * 0.045), { fill: "white", lw: P.lw * 0.5 });
  };
  PR.burger = (x, y, s) => {
    K.ell(x, y - s * 0.12, s * 0.42, s * 0.22, { fill: "wood" });
    K.rect(x - s * 0.44, y - s * 0.06, s * 0.88, s * 0.08, { fill: "leaf", r: s * 0.04 });
    K.rect(x - s * 0.42, y + s * 0.02, s * 0.84, s * 0.12, { fill: "skin2", r: s * 0.05 });
    K.rect(x - s * 0.42, y + s * 0.13, s * 0.84, s * 0.12, { fill: "wood", r: s * 0.06 });
  };
  PR.pizza = (x, y, s) => {
    K.poly([[x - s * 0.42, y - s * 0.3], [x + s * 0.42, y - s * 0.3], [x, y + s * 0.42]], { fill: "gold" });
    K.poly([[x - s * 0.46, y - s * 0.36], [x + s * 0.46, y - s * 0.36], [x + s * 0.42, y - s * 0.26], [x - s * 0.42, y - s * 0.26]], { fill: "wood" });
    for (const [a, b] of [[-0.15, -0.12], [0.14, -0.1], [0, 0.12]]) K.circ(x + a * s, y + b * s, s * 0.07, { fill: "red", lw: P.lw * 0.5 });
  };
  PR.bread = (x, y, s) => {
    K.poly(K.ellPts(x, y, s * 0.48, s * 0.3, Math.PI, TAU).concat([[x + s * 0.46, y + s * 0.18], [x - s * 0.46, y + s * 0.18]]), { fill: "wood" });
    for (let i = -1; i <= 1; i++) K.line([[x + i * s * 0.18 - s * 0.05, y - s * 0.12], [x + i * s * 0.18 + s * 0.05, y - s * 0.22]], { lw: P.lw * 0.6, stroke: "wood2" });
  };
  PR.bomb = (x, y, s, t = 0) => {
    K.circ(x, y + s * 0.06, s * 0.36, { fill: "dark" });
    K.rect(x + s * 0.12, y - s * 0.36, s * 0.14, s * 0.14, { fill: "metal" });
    K.line(K.bez([x + s * 0.19, y - s * 0.36], [x + s * 0.22, y - s * 0.5], [x + s * 0.36, y - s * 0.46], [x + s * 0.38, y - s * 0.55]), { lw: P.lw * 0.6 });
    K.poly(K.star(x + s * 0.38, y - s * 0.57, s * (0.1 + 0.03 * K.wave(t, 8)), s * 0.04, 6), { fill: "fire2", stroke: "fire", lw: P.lw * 0.4 });
    K.circ(x - s * 0.12, y - s * 0.06, s * 0.07, { fill: "white", stroke: false, alpha: 0.5 });
  };
  PR.heart = (x, y, s, t = 0) => {
    const b = 1 + 0.08 * Math.max(0, K.wave(t, 1.6));
    const pts = [];
    for (let i = 0; i <= 40; i++) { const a = (i / 40) * TAU, hx = 16 * Math.sin(a) ** 3, hy = -(13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a)); pts.push([x + hx * s * 0.028 * b, y + hy * s * 0.028 * b]); }
    K.poly(pts, { fill: "red" });
  };
  PR.skull = (x, y, s) => {
    K.poly(K.ellPts(x, y - s * 0.08, s * 0.34, s * 0.32, Math.PI * 0.8, Math.PI * 2.2).concat([[x + s * 0.16, y + s * 0.38], [x - s * 0.16, y + s * 0.38]]), { fill: "white" });
    K.circ(x - s * 0.13, y - s * 0.04, s * 0.09, { fill: "dark" });
    K.circ(x + s * 0.13, y - s * 0.04, s * 0.09, { fill: "dark" });
    K.poly([[x, y + s * 0.06], [x - s * 0.04, y + s * 0.14], [x + s * 0.04, y + s * 0.14]], { fill: "dark", lw: P.lw * 0.4 });
  };
  PR.bolt = (x, y, s) => K.poly([[x + s * 0.1, y - s * 0.5], [x - s * 0.24, y + s * 0.05], [x - s * 0.02, y + s * 0.05], [x - s * 0.12, y + s * 0.5], [x + s * 0.26, y - s * 0.08], [x + s * 0.03, y - s * 0.08]], { fill: "yellow" });
  PR.key = (x, y, s) => {
    K.circ(x - s * 0.24, y, s * 0.18, { fill: "gold" }); K.circ(x - s * 0.24, y, s * 0.07, { fill: "paper", lw: P.lw * 0.5 });
    K.poly([[x - s * 0.08, y - s * 0.05], [x + s * 0.44, y - s * 0.05], [x + s * 0.44, y + s * 0.15], [x + s * 0.36, y + s * 0.15], [x + s * 0.36, y + s * 0.05], [x + s * 0.28, y + s * 0.05], [x + s * 0.28, y + s * 0.13], [x + s * 0.2, y + s * 0.13], [x + s * 0.2, y + s * 0.05], [x - s * 0.08, y + s * 0.05]], { fill: "gold" });
  };
  PR.gift = (x, y, s) => {
    K.rect(x - s * 0.38, y - s * 0.16, s * 0.76, s * 0.54, { fill: "red" });
    K.rect(x - s * 0.44, y - s * 0.32, s * 0.88, s * 0.18, { fill: "red" });
    K.rect(x - s * 0.06, y - s * 0.32, s * 0.12, s * 0.7, { fill: "gold", lw: P.lw * 0.6 });
    K.ell(x - s * 0.14, y - s * 0.4, s * 0.13, s * 0.08, { fill: "gold" }); K.ell(x + s * 0.14, y - s * 0.4, s * 0.13, s * 0.08, { fill: "gold" });
  };
  PR.diamond = (x, y, s, t = 0) => {
    K.poly([[x - s * 0.4, y - s * 0.14], [x - s * 0.2, y - s * 0.36], [x + s * 0.2, y - s * 0.36], [x + s * 0.4, y - s * 0.14], [x, y + s * 0.42]], { fill: "glass" });
    K.line([[x - s * 0.4, y - s * 0.14], [x + s * 0.4, y - s * 0.14]], { lw: P.lw * 0.5 });
    K.line([[x - s * 0.12, y - s * 0.14], [x, y + s * 0.42], [x + s * 0.12, y - s * 0.14]], { lw: P.lw * 0.5 });
    const g = K.clamp(1 - Math.abs(((t * 0.7) % 1.4) - 0.3) * 4);
    if (g > 0) K.poly(K.star(x + s * 0.22, y - s * 0.3, s * 0.16 * g, s * 0.04 * g, 4), { fill: "white", stroke: false });
  };
  PR.crown = (x, y, s) => {
    K.poly([[x - s * 0.42, y + s * 0.2], [x - s * 0.46, y - s * 0.26], [x - s * 0.22, y - s * 0.02], [x, y - s * 0.36], [x + s * 0.22, y - s * 0.02], [x + s * 0.46, y - s * 0.26], [x + s * 0.42, y + s * 0.2]], { fill: "gold" });
    for (const dx of [-0.2, 0, 0.2]) K.circ(x + dx * s, y + s * 0.08, s * 0.05, { fill: dx ? "blue" : "red", lw: P.lw * 0.4 });
  };
  PR.bag = (x, y, s) => {
    K.poly(K.ellPts(x, y + s * 0.1, s * 0.38, s * 0.32).slice(0), { fill: "wood" });
    K.poly([[x - s * 0.12, y - s * 0.2], [x - s * 0.18, y - s * 0.36], [x + s * 0.18, y - s * 0.36], [x + s * 0.12, y - s * 0.2]], { fill: "wood2" });
    K.label("$", x, y + s * 0.12, s * 0.32, { fill: "money2" });
  };
  PR.question = (x, y, s, t = 0) => K.label("?", x, y + K.wave(t, 1.2) * s * 0.04, s * 0.9, { fill: "yellow", stroke: P.ink, lw: s * 0.06 });
  PR.paperclip = (x, y, s) => {
    const r = s * 0.12;
    K.line([[x + r, y + s * 0.1], [x + r, y - s * 0.3]].concat(K.ellPts(x, y - s * 0.3, r, r, 0, -Math.PI, 10)).concat([[x - r, y + s * 0.3]]).concat(K.ellPts(x - r * 0.25, y + s * 0.3, r * 0.75, r * 0.75, Math.PI, 0, 8)).concat([[x + r * 0.5, y - s * 0.22]]), { lw: P.lw * 1.6, stroke: "metal2" });
  };
  PR.can = (x, y, s) => {
    K.rect(x - s * 0.2, y - s * 0.38, s * 0.4, s * 0.78, { fill: "blue", r: s * 0.05 });
    K.rect(x - s * 0.2, y - s * 0.1, s * 0.4, s * 0.16, { fill: "white", lw: P.lw * 0.5 });
    K.rect(x - s * 0.18, y - s * 0.44, s * 0.36, s * 0.07, { fill: "metal", r: s * 0.02, lw: P.lw * 0.5 });
  };
  PR.ticket = (x, y, s) => {
    K.rect(x - s * 0.46, y - s * 0.22, s * 0.92, s * 0.44, { fill: "orange", r: s * 0.04 });
    K.line([[x + s * 0.2, y - s * 0.2], [x + s * 0.2, y + s * 0.2]], { lw: P.lw * 0.5 });
    K.label("TICKET", x - s * 0.12, y, s * 0.12, { fill: "white" });
  };
  PR.letter = (x, y, s) => {
    K.rect(x - s * 0.44, y - s * 0.28, s * 0.88, s * 0.56, { fill: "white", r: s * 0.03 });
    K.line([[x - s * 0.44, y - s * 0.28], [x, y + s * 0.04], [x + s * 0.44, y - s * 0.28]], { lw: P.lw * 0.7 });
  };
  PR.book = (x, y, s) => {
    K.rect(x - s * 0.36, y - s * 0.3, s * 0.72, s * 0.6, { fill: "blue", r: s * 0.03 });
    K.rect(x - s * 0.3, y - s * 0.24, s * 0.6, s * 0.48, { fill: "paper", lw: P.lw * 0.5 });
    K.line([[x, y - s * 0.24], [x, y + s * 0.24]], { lw: P.lw * 0.6 });
  };
  PR.sword = (x, y, s) => {
    K.poly([[x - s * 0.04, y + s * 0.18], [x - s * 0.04, y - s * 0.42], [x, y - s * 0.5], [x + s * 0.04, y - s * 0.42], [x + s * 0.04, y + s * 0.18]], { fill: "metal" });
    K.rect(x - s * 0.18, y + s * 0.16, s * 0.36, s * 0.07, { fill: "gold", r: s * 0.02 });
    K.rect(x - s * 0.035, y + s * 0.23, s * 0.07, s * 0.2, { fill: "wood2" });
  };
  PR.tree = (x, y, s, t = 0) => {
    K.rect(x - s * 0.07, y, s * 0.14, s * 0.45, { fill: "wood2" });
    const sw = K.wave(t, 0.4) * s * 0.02;
    K.circ(x - s * 0.18 + sw, y - s * 0.05, s * 0.22, { fill: "leaf2" });
    K.circ(x + s * 0.18 + sw, y - s * 0.02, s * 0.22, { fill: "leaf2" });
    K.circ(x + sw, y - s * 0.24, s * 0.28, { fill: "leaf" });
  };
  PR.water = (x, y, s, t = 0) => {
    K.poly([[x, y - s * 0.45]].concat(K.ellPts(x, y + s * 0.1, s * 0.3, s * 0.3, -Math.PI * 0.15, Math.PI * 1.15)), { fill: "water" });
    K.ell(x - s * 0.1, y + s * 0.04, s * 0.06, s * 0.1, { fill: "white", stroke: false, alpha: 0.7 });
  };
  PR.ice = (x, y, s) => {
    for (let i = 0; i < 3; i++) { const a = (i / 3) * Math.PI; K.line([[x - Math.cos(a) * s * 0.42, y - Math.sin(a) * s * 0.42], [x + Math.cos(a) * s * 0.42, y + Math.sin(a) * s * 0.42]], { lw: P.lw * 1.2, stroke: "water" }); }
    K.circ(x, y, s * 0.08, { fill: "glass" });
  };
  PR.shovel = (x, y, s) => {
    K.rect(x - s * 0.03, y - s * 0.5, s * 0.06, s * 0.62, { fill: "wood" });
    K.poly([[x - s * 0.16, y + s * 0.1], [x + s * 0.16, y + s * 0.1], [x + s * 0.14, y + s * 0.36], [x, y + s * 0.48], [x - s * 0.14, y + s * 0.36]], { fill: "metal" });
  };
  PR.hammer = (x, y, s) => {
    K.rect(x - s * 0.04, y - s * 0.24, s * 0.08, s * 0.68, { fill: "wood" });
    K.rect(x - s * 0.26, y - s * 0.4, s * 0.52, s * 0.18, { fill: "metal", r: s * 0.03 });
  };
  PR.jet = (x, y, s) => {
    K.poly([[x - s * 0.5, y], [x - s * 0.4, y - s * 0.08], [x + s * 0.36, y - s * 0.08], [x + s * 0.5, y], [x + s * 0.36, y + s * 0.07], [x - s * 0.4, y + s * 0.07]], { fill: "white" });
    K.poly([[x - s * 0.05, y - s * 0.04], [x - s * 0.22, y - s * 0.4], [x - s * 0.1, y - s * 0.4], [x + s * 0.14, y - s * 0.04]], { fill: "metal" });
    K.poly([[x - s * 0.36, y - s * 0.06], [x - s * 0.48, y - s * 0.28], [x - s * 0.4, y - s * 0.28], [x - s * 0.26, y - s * 0.06]], { fill: "red" });
    for (let i = 0; i < 5; i++) K.circ(x - s * 0.15 + i * s * 0.09, y - s * 0.02, s * 0.018, { fill: "glass", lw: P.lw * 0.3 });
  };
  PR.star = (x, y, s, t = 0) => K.poly(K.star(x, y, s * 0.45, s * 0.2, 5, -Math.PI / 2 + K.wave(t, 0.3) * 0.1), { fill: "yellow" });
  K.prop = (name, x, y, s, t = 0, o) => (PR[name] || PR.star)(x, y, s, t, o || {});
  K.hasProp = (n) => !!PR[n];

  // ---------- 2D places: full backgrounds with parallax (pan in px shifts the far layers less) ----------
  const PL = (K.places = {});
  const W = () => K.R.w, H = () => K.R.h;
  PL.sky = (o) => {
    K.rect(-20, -20, W() + 40, H() + 40, { fill: K.grad(0, 0, 0, H() * 0.7, [o.night ? "night" : "sky", o.night ? "#33406b" : "sky2"]), stroke: false });
    if (!o.night) {
      for (let i = 0; i < 3; i++) {
        const cx = ((i * 0.41 + o.t * 0.008 + 0.1) % 1.3) * W() * 1.1 - W() * 0.1 - o.pan * 0.1, cy = H() * (0.08 + 0.07 * i), r = W() * (0.07 + 0.02 * (i % 2));
        for (const [dx, dy, k] of [[-1, 0.2, 0.7], [0, 0, 1], [1.1, 0.25, 0.75]]) K.circ(cx + dx * r, cy + dy * r, r * k, { fill: "white", stroke: false });
      }
    } else for (let i = 0; i < 40; i++) K.circ(K.hash(i) * W(), K.hash(i + 9) * H() * 0.5, 2 + 2 * K.hash(i + 3), { fill: "white", stroke: false, alpha: 0.5 + 0.5 * K.wave(o.t, 0.5, K.hash(i)) });
  };
  PL.street = (o) => {
    PL.sky(o);
    const hy = H() * 0.52, pan = o.pan * 0.6;
    for (let i = -1; i < 7; i++) {
      const bx = i * W() * 0.36 - (pan % (W() * 0.36)), bw = W() * 0.32, bh = H() * (0.13 + 0.05 * K.hash(i + Math.floor(pan / (W() * 0.36))));
      PR.house(bx + bw / 2, hy - bh * 0.35, bw, o.t, { wall: ["wall", "#f3d27a", "#cfe3f2", "#f2b8a0"][(i + 8 + Math.floor(pan / (W() * 0.36))) % 4] });
    }
    K.rect(-20, hy + H() * 0.05, W() + 40, H(), { fill: "ground", stroke: false });
    K.poly([[W() * 0.3, hy + H() * 0.05], [W() * 0.7, hy + H() * 0.05], [W() * 1.3, H() + 10], [-W() * 0.3, H() + 10]], { fill: "sand", stroke: false });
  };
  PL.city = (o) => {
    PL.sky(o);
    const hy = H() * 0.58;
    for (let layer = 0; layer < 2; layer++) {
      const pan = o.pan * (0.3 + layer * 0.4), bw = W() * (0.16 + layer * 0.05);
      for (let i = -1; i < 9; i++) {
        const idx = i + Math.floor(pan / bw), bx = i * bw - (pan % bw), bh = H() * (0.18 + 0.22 * K.hash(idx * 3.1 + layer));
        K.rect(bx, hy - bh - layer * 10, bw * 0.9, bh + H(), { fill: layer ? ["#6d7c96", "#7f8fa8", "#5f6d86"][idx % 3 + (idx % 3 < 0 ? 3 : 0)] || "#6d7c96" : "#a9b8cf", lw: P.lw * 0.6 });
        if (layer) for (let wy = 0; wy < 6; wy++) for (let wx = 0; wx < 3; wx++) if (K.hash(idx * 7 + wy * 3 + wx) > 0.35) K.rect(bx + bw * (0.12 + wx * 0.26), hy - bh + 20 + wy * bh * 0.14, bw * 0.14, bh * 0.07, { fill: o.night ? "#ffd56a" : "glass", stroke: false });
      }
    }
    K.rect(-20, hy, W() + 40, H(), { fill: "road", stroke: false });
    for (let i = -1; i < 6; i++) K.rect(i * W() * 0.3 - ((o.pan * 1.0) % (W() * 0.3)), hy + H() * 0.12, W() * 0.14, H() * 0.012, { fill: "white", stroke: false });
    K.rect(-20, hy + H() * 0.2, W() + 40, H(), { fill: "#b9bcc4", stroke: false });
  };
  PL.night = (o) => PL.city({ ...o, night: true });
  const room = (o, wall, floor) => {
    K.rect(-20, -20, W() + 40, H() + 40, { fill: wall, stroke: false });
    const fy = H() * 0.66;
    K.rect(-20, fy, W() + 40, H(), { fill: floor, stroke: false });
    K.line([[-20, fy], [W() + 20, fy]], { lw: P.lw * 0.8 });
    return fy;
  };
  PL.office = (o) => {
    const fy = room(o, "#dfe6ee", "#9aa3b0"), pan = o.pan * 0.4;
    K.rect(W() * 0.08 - pan, H() * 0.12, W() * 0.5, H() * 0.32, { fill: "sky", lw: P.lw });
    for (let i = 0; i < 5; i++) K.rect(W() * 0.1 - pan + i * W() * 0.1, H() * (0.3 - 0.1 * K.hash(i)), W() * 0.08, H() * 0.2, { fill: "#a9b8cf", lw: P.lw * 0.4 });
    K.line([[W() * 0.33 - pan, H() * 0.12], [W() * 0.33 - pan, H() * 0.44]], { lw: P.lw });
    PR.clock(W() * 0.8 - pan, H() * 0.2, W() * 0.16, o.t);
    K.rect(W() * 0.66 - pan * 1.4, fy - H() * 0.14, W() * 0.08, H() * 0.14, { fill: "#7d8894" });
    PR.tree(W() * 0.7 - pan * 1.4, fy - H() * 0.2, W() * 0.18, o.t);
  };
  PL.home = (o) => {
    const fy = room(o, "#f4dcc0", "#c98a4b"), pan = o.pan * 0.4;
    K.rect(W() * 0.58 - pan, H() * 0.14, W() * 0.3, H() * 0.24, { fill: "sky", lw: P.lw });
    K.line([[W() * 0.73 - pan, H() * 0.14], [W() * 0.73 - pan, H() * 0.38]], { lw: P.lw * 0.7 });
    K.rect(W() * 0.1 - pan, H() * 0.16, W() * 0.22, H() * 0.12, { fill: "#f7f0e0", lw: P.lw });
    PR.tree(W() * 0.21 - pan, H() * 0.24, W() * 0.12, 0);
    K.rect(W() * 0.04 - pan * 1.3, fy - H() * 0.1, W() * 0.5, H() * 0.1, { fill: "#5b7fbf", r: 20 });
    K.rect(W() * 0.02 - pan * 1.3, fy - H() * 0.16, W() * 0.54, H() * 0.08, { fill: "#4a6aa5", r: 26 });
  };
  PL.bank = (o) => {
    const fy = room(o, "#ece4d2", "#b9ad96"), pan = o.pan * 0.4;
    for (let i = 0; i < 4; i++) K.rect(W() * (0.06 + i * 0.26) - pan, H() * 0.1, W() * 0.08, fy - H() * 0.1, { fill: "#f8f3e6" });
    const vx = W() * 0.5 - pan, vy = H() * 0.36;
    K.circ(vx, vy, W() * 0.2, { fill: "metal" });
    K.circ(vx, vy, W() * 0.15, { fill: "metal2" });
    for (let i = 0; i < 6; i++) { const a = (i / 6) * TAU + o.t * 0.4; K.line([[vx, vy], [vx + Math.cos(a) * W() * 0.12, vy + Math.sin(a) * W() * 0.12]], { lw: P.lw * 1.4 }); }
    K.circ(vx, vy, W() * 0.04, { fill: "gold" });
  };
  PL.shop = (o) => {
    const fy = room(o, "#f3efe4", "#d8cdb7"), pan = o.pan * 0.4;
    for (let r = 0; r < 3; r++) {
      K.rect(W() * 0.05 - pan, H() * (0.12 + r * 0.15), W() * 0.9, H() * 0.012, { fill: "wood2" });
      for (let i = 0; i < 7; i++) K.rect(W() * (0.08 + i * 0.12) - pan, H() * (0.06 + r * 0.15), W() * 0.08, H() * 0.06, { fill: ["red", "blue", "gold", "green", "orange", "pink"][(i + r) % 6], r: 6, lw: P.lw * 0.6 });
    }
    K.rect(W() * 0.1 - pan * 1.3, fy - H() * 0.1, W() * 0.8, H() * 0.12, { fill: "wood" });
  };
  PL.nature = (o) => {
    PL.sky(o);
    K.circ(W() * 0.8 - o.pan * 0.05, H() * 0.14, W() * 0.08, { fill: "gold", stroke: false });
    for (let l = 0; l < 2; l++) {
      const pan = o.pan * (0.3 + 0.4 * l), base = H() * (0.5 + l * 0.06);
      const pts = [[-20, H() + 20]];
      for (let i = 0; i <= 24; i++) { const x = (i / 24) * (W() + 40) - 20; pts.push([x, base - H() * 0.06 * (1 + Math.sin((x + pan) * 0.006 + l * 2))]); }
      pts.push([W() + 20, H() + 20]);
      K.poly(pts, { fill: l ? "leaf" : "#9fd09a", lw: P.lw * 0.6 });
      if (l) for (let i = -1; i < 6; i++) PR.tree(i * W() * 0.28 - (pan % (W() * 0.28)) + W() * 0.1, base - H() * 0.08, W() * 0.2, o.t + i);
    }
  };
  PL.desert = (o) => {
    K.rect(-20, -20, W() + 40, H() + 40, { fill: K.grad(0, 0, 0, H() * 0.6, ["#f6b26b", "#fde3a7"]), stroke: false });
    K.circ(W() * 0.5, H() * 0.3, W() * 0.16, { fill: "#fff1c1", stroke: false });
    for (let l = 0; l < 2; l++) {
      const pan = o.pan * (0.3 + 0.4 * l), base = H() * (0.55 + l * 0.08), pts = [[-20, H() + 20]];
      for (let i = 0; i <= 24; i++) { const x = (i / 24) * (W() + 40) - 20; pts.push([x, base - H() * 0.04 * Math.sin((x + pan) * 0.004 + l)]); }
      pts.push([W() + 20, H() + 20]);
      K.poly(pts, { fill: l ? "sand" : "#e9bd73", lw: P.lw * 0.6 });
    }
  };
  PL.beach = (o) => {
    PL.sky(o);
    const hy = H() * 0.48;
    K.rect(-20, hy, W() + 40, H(), { fill: "water", stroke: false });
    for (let i = 0; i < 8; i++) K.line([[K.hash(i) * W() - 40 + K.wave(o.t, 0.3, i * 0.1) * 20, hy + 30 + i * 28], [K.hash(i) * W() + 40 + K.wave(o.t, 0.3, i * 0.1) * 20, hy + 30 + i * 28]], { stroke: "white", lw: P.lw * 0.6 });
    const pts = [[-20, H() + 20], [-20, H() * 0.66]];
    for (let i = 0; i <= 20; i++) pts.push([(i / 20) * (W() + 40) - 20, H() * 0.66 + Math.sin(i * 0.7 + o.t * 0.8) * 8]);
    pts.push([W() + 20, H() + 20]);
    K.poly(pts, { fill: "sand", lw: P.lw * 0.6 });
    const px = W() * 0.82 - o.pan * 0.8;
    K.line(K.bez([px, H() * 0.7], [px - 10, H() * 0.6], [px + 30, H() * 0.5], [px + 10, H() * 0.42]), { lw: P.lw * 3, stroke: "wood2" });
    for (let i = 0; i < 5; i++) { const a = -Math.PI + (i / 4) * Math.PI + K.wave(o.t, 0.4) * 0.05; K.line(K.bez([px + 10, H() * 0.42], [px + 10 + Math.cos(a) * 80, H() * 0.42 + Math.sin(a) * 60 - 30], [px + 10 + Math.cos(a) * 150, H() * 0.42 + Math.sin(a) * 40], [px + 10 + Math.cos(a) * 190, H() * 0.42 + 60]), { lw: P.lw * 2.2, stroke: "leaf" }); }
  };
  PL.space = (o) => {
    K.rect(-20, -20, W() + 40, H() + 40, { fill: K.grad(0, 0, 0, H(), ["#0b1230", "#152454"]), stroke: false });
    for (let i = 0; i < 90; i++) K.circ(((K.hash(i) * W() - o.pan * 0.1 * (1 + K.hash(i + 5))) % W() + W()) % W(), K.hash(i + 9) * H(), 1.5 + 2.5 * K.hash(i + 3), { fill: "white", stroke: false, alpha: 0.4 + 0.6 * Math.abs(K.wave(o.t, 0.3, K.hash(i))) });
    PR.planet(W() * 0.8 - o.pan * 0.15, H() * 0.18, W() * 0.3, o.t, { color: "#e48b5a", land: "#c4643f" });
  };
  PL.stage = (o) => {
    K.rect(-20, -20, W() + 40, H() + 40, { fill: "#2b1a2e", stroke: false });
    for (let i = 0; i < 2; i++) { const s = i ? -1 : 1, x0 = i ? W() : 0; K.poly([[x0, -10], [x0 + s * W() * 0.28, -10], [x0 + s * W() * 0.18, H() * 0.5], [x0 + s * W() * 0.24, H() * 0.75], [x0, H() * 0.75]], { fill: "red" }); }
    K.poly([[W() * 0.5 - 60, -10], [W() * 0.5 + 60, -10], [W() * 0.85, H() * 0.75], [W() * 0.15, H() * 0.75]], { fill: "#fff6c8", stroke: false, alpha: 0.18 + 0.05 * K.wave(o.t, 0.5) });
    K.rect(-20, H() * 0.72, W() + 40, H(), { fill: "wood", stroke: false });
  };
  PL.school = (o) => {
    const fy = room(o, "#e8efe2", "#b99a72"), pan = o.pan * 0.4;
    K.rect(W() * 0.08 - pan, H() * 0.12, W() * 0.84, H() * 0.3, { fill: "#2f5d46", lw: P.lw * 1.2 });
    K.rect(W() * 0.06 - pan, H() * 0.12, W() * 0.88, H() * 0.32, { fill: null, stroke: "wood2", lw: P.lw * 2 });
  };
  PL.airport = (o) => {
    PL.sky(o);
    K.rect(-20, H() * 0.55, W() + 40, H(), { fill: "road", stroke: false });
    PR.jet(W() * 0.5 - o.pan * 0.5 + ((o.t * 40) % W()) * 0.2, H() * 0.5, W() * 0.8, o.t);
  };
  K.place = (name, o = {}) => (PL[name] || PL.street)({ t: 0, pan: 0, ...o });

  // ---------- the 2D cast ----------
  // pose: angles from straight down, positive = toward where the figure faces. arm: [upper, lower bend], leg: [upper, lower bend]
  const POSES = (K.POSES = {
    idle: { lean: 0, head: 0, aF: [0.18, 0.25], aB: [-0.12, 0.2], lF: [0.07, 0], lB: [-0.07, 0] },
    talk: { lean: 0.03, head: 0.05, aF: [0.75, 1.0], aB: [-0.15, 0.3], lF: [0.07, 0], lB: [-0.07, 0] },
    point: { lean: 0.05, head: 0.05, aF: [1.6, 0.05], aB: [-0.1, 0.2], lF: [0.12, 0], lB: [-0.08, 0] },
    cheer: { lean: -0.04, head: -0.12, aF: [2.75, 0.2], aB: [-2.75, -0.2], lF: [0.2, 0], lB: [-0.2, 0] },
    shock: { lean: -0.08, head: -0.1, aF: [2.45, 2.2], aB: [-2.45, -2.2], lF: [0.14, 0], lB: [-0.14, 0] },
    shrug: { lean: 0, head: 0.12, aF: [0.55, 1.7], aB: [-0.55, -1.7], lF: [0.07, 0], lB: [-0.07, 0] },
    think: { lean: 0.02, head: 0.14, aF: [0.5, 2.5], aB: [0.35, 1.3], lF: [0.05, 0], lB: [-0.05, 0] },
    sad: { lean: 0.16, head: 0.35, aF: [0.04, 0.05], aB: [-0.04, 0.05], lF: [0.04, 0], lB: [-0.04, 0] },
    angry: { lean: 0.1, head: 0.05, aF: [0.5, 1.9], aB: [-0.5, -1.9], lF: [0.25, 0], lB: [-0.25, 0] },
    hold: { lean: 0, head: 0.08, aF: [0.9, 0.7], aB: [0.6, 1.0], lF: [0.07, 0], lB: [-0.07, 0] },
    wave: { lean: 0, head: -0.05, aF: [2.6, 0.5], aB: [-0.12, 0.2], lF: [0.07, 0], lB: [-0.07, 0] },
    punch: { lean: 0.2, head: 0.1, aF: [1.65, 0], aB: [0.6, 2.0], lF: [0.5, -0.2], lB: [-0.45, 0.3] },
    sit: { lean: -0.05, head: 0, aF: [0.7, 0.6], aB: [0.5, 0.7], lF: [1.5, -1.5], lB: [1.4, -1.45] },
  });
  K.moodPose = { happy: "cheer", sad: "sad", shock: "shock", angry: "angry", think: "think" };
  const lerpPose = (a, b, k) => {
    const o = {};
    for (const key of Object.keys(POSES.idle)) {
      const x = a[key] ?? POSES.idle[key], y = b[key] ?? POSES.idle[key];
      o[key] = Array.isArray(x) ? [K.lerp(x[0], y[0], k), K.lerp(x[1], y[1], k)] : K.lerp(x, y, k);
    }
    return o;
  };
  K.lerpPose = lerpPose;
  // a pose for time t: blends from the previous beat's pose into this one, adds walking, talking hands and breathing
  K.pose = (name, t, o = {}) => {
    let p = typeof name === "string" ? POSES[name] || POSES.idle : name;
    if (o.from && o.k < 1) p = lerpPose(typeof o.from === "string" ? POSES[o.from] || POSES.idle : o.from, p, K.ease.io(o.k));
    p = { ...p, aF: [...p.aF], aB: [...p.aB], lF: [...p.lF], lB: [...p.lB] };
    if (o.walk) {
      const ph = t * (o.run ? 2.6 : 1.8) * TAU, sw = o.run ? 0.85 : 0.5;
      p.lF = [Math.sin(ph) * sw, Math.max(0, -Math.cos(ph)) * sw * 1.2];
      p.lB = [-Math.sin(ph) * sw, Math.max(0, Math.cos(ph)) * sw * 1.2];
      p.aF = [-Math.sin(ph) * sw * 0.8, 0.4 + (o.run ? 0.9 : 0)];
      p.aB = [Math.sin(ph) * sw * 0.8, 0.4 + (o.run ? 0.9 : 0)];
      p.lean += o.run ? 0.18 : 0.05;
      p.bob = Math.abs(Math.cos(ph)) * 0.03;
    }
    if (o.talk > 0) { p.aF[0] += o.talk * 0.25 * K.wave(t, 1.3); p.aF[1] += o.talk * 0.3 * K.wave(t, 1.7); p.head += 0.04 * K.wave(t, 0.9) * o.talk; }
    p.breath = 0.012 * K.wave(t, 0.4);
    return p;
  };

  // face: eyes, brows and a mouth that opens with the voice
  K.face = (x, y, r, o = {}) => {
    const mood = o.mood || "idle", f = o.dir || 1, lk = (o.look ?? 0.25) * f, bl = o.blink || 0, m = o.mouth || 0;
    const ex = r * 0.36, ey = y - r * 0.08, er = r * (o.eye || 0.13);
    for (const s of [-1, 1]) {
      const cx = x + s * ex + lk * r * 0.2;
      if (o.big) { K.ell(cx, ey, er * 1.5, er * 1.7 * (1 - bl * 0.9), { fill: "white", lw: P.lw * 0.6 }); if (bl < 0.6) { const px = cx + lk * er * 0.6, py = ey + er * 0.2; K.ell(px, py, er * 0.75, er * (o.pie ? 1.1 : 0.75), { fill: "dark", stroke: false }); if (o.pie) K.poly([[px + er * 0.1, py - er * 0.15], [px + er * 0.8, py - er * 0.75], [px + er * 0.8, py - er * 0.05]], { fill: "white", stroke: false }); } }
      else if (mood === "happy" && !m) K.line(K.ellPts(cx, ey + er * 0.6, er * 1.1, er * 1.1, Math.PI * 1.15, Math.PI * 1.85, 8), { lw: P.lw * 0.7 });
      else K.ell(cx, ey, er * 0.8, er * (mood === "shock" ? 1.4 : 1.05) * (1 - bl * 0.92), { fill: "dark", stroke: false });
      const by = ey - er * (mood === "shock" ? 2.6 : 1.9), tilt = mood === "angry" ? 0.35 : mood === "sad" ? -0.3 : mood === "think" && s === 1 ? -0.25 : 0;
      if (o.brows !== false) K.line([[cx - er * 1.2, by - s * tilt * er], [cx + er * 1.2, by + s * tilt * er]], { lw: P.lw * 0.7 });
    }
    const my = y + r * 0.42, mw = r * 0.34;
    if (m > 0.05 || mood === "shock") {
      const open = Math.max(m, mood === "shock" ? 0.7 : 0);
      K.ell(x + lk * r * 0.15, my, mw * (mood === "shock" ? 0.55 : 0.75), r * 0.06 + r * 0.2 * open, { fill: "#5a1f22", lw: P.lw * 0.6 });
    } else if (mood === "sad" || mood === "angry") K.line(K.ellPts(x, my + r * 0.12, mw, r * 0.14, Math.PI * 1.2, Math.PI * 1.8, 8), { lw: P.lw * 0.7 });
    else if (mood === "think") K.line([[x - mw * 0.6, my], [x + mw * 0.7, my - r * 0.04]], { lw: P.lw * 0.7 });
    else K.line(K.ellPts(x, my - r * 0.12, mw, r * 0.17, Math.PI * 0.2, Math.PI * 0.8, 8), { lw: P.lw * 0.7 });
  };

  // a figure standing on (x, y). kind: stick | bean | hose | ink. h = height in px. returns hand and head points.
  K.figure = (x, y, h, o = {}) => {
    const kind = o.kind || "stick", f = o.dir || 1, p = o.pose || POSES.idle;
    const bob = (p.bob || 0) * h + (o.hop || 0);
    const pr = {
      stick: { leg: 0.36, body: 0.3, head: 0.12, arm: 0.17 }, bean: { leg: 0.3, body: 0.38, head: 0.15, arm: 0.17 },
      hose: { leg: 0.3, body: 0.3, head: 0.17, arm: 0.2 }, ink: { leg: 0.27, body: 0.3, head: 0.21, arm: 0.15 },
    }[kind];
    const hip = [x, y - pr.leg * h - bob];
    const lean = p.lean * f, len = pr.body * h * (1 + (p.breath || 0));
    const neck = [hip[0] + Math.sin(lean) * len, hip[1] - Math.cos(lean) * len];
    const sh = [neck[0], neck[1] + h * (kind === "bean" ? 0.09 : 0.03)];
    const limb = (root, a, l, ang) => {
      const a1 = ang[0] * f, k1 = [root[0] + Math.sin(a1) * l, root[1] + Math.cos(a1) * l];
      const a2 = (ang[0] + ang[1]) * f, k2 = [k1[0] + Math.sin(a2) * l, k1[1] + Math.cos(a2) * l];
      return [root, k1, k2];
    };
    const legL = pr.leg * h * 0.5, armL = pr.arm * h;
    const lF = limb([hip[0] + 4 * f, hip[1]], 0, legL, p.lF), lB = limb([hip[0] - 4 * f, hip[1]], 0, legL, p.lB);
    const sw = h * ({ stick: 0, bean: 0.07, hose: 0.11, ink: 0.1 }[kind] || 0); // shoulders sit at the body's sides
    const aF = limb([sh[0] + f * sw, sh[1] + sw * 0.4], 0, armL, p.aF), aB = limb([sh[0] - f * sw, sh[1] + sw * 0.4], 0, armL, p.aB);
    const hr = pr.head * h, ha = lean + (p.head || 0) * f;
    const head = [neck[0] + Math.sin(ha) * hr * 0.9, neck[1] - Math.cos(ha) * hr * 0.9 - (kind === "bean" ? hr * 0.1 : 0)];
    const lw = o.lw || Math.max(3, h * (kind === "stick" ? 0.03 : 0.022));
    const limbs = (pts, col, w) => K.line(kind === "hose" ? K.bez(pts[0], pts[1], pts[1], pts[2], 10) : pts, { lw: w, stroke: col });
    const c = o.colors || {};
    const dark = P.look === "line" ? P.glow : P.ink;
    // back limbs first
    limbs(lB, c.legs || dark, kind === "hose" ? lw * 1.6 : lw);
    limbs(aB, c.arms || dark, kind === "hose" ? lw * 1.4 : lw * 0.9);
    const shoe = (pt) => (kind === "hose" ? K.ell(pt[2][0] + f * lw * 1.6, pt[2][1] - lw * 0.6, lw * 2.6, lw * 1.4, { fill: "dark" }) : kind === "ink" || kind === "bean" ? K.ell(pt[2][0] + f * lw * 0.8, pt[2][1] - lw * 0.3, lw * 1.5, lw * 0.8, { fill: c.shoes || "dark", lw: lw * 0.5 }) : null);
    shoe(lB);
    if (kind === "stick") K.line([hip, neck], { lw, stroke: c.body || dark });
    else if (kind === "bean") {
      const bw = h * 0.2, top = neck[1] - h * 0.02;
      K.with(() => K.rect(-bw / 2, 0, bw, hip[1] - top + h * 0.06, { fill: c.shirt || "shirt", r: bw / 2, lw: lw * 0.9 }), hip[0] + (neck[0] - hip[0]) * 0.5 - (neck[0] - hip[0]) * 0.5, top, lean);
      for (let i = 0; i < 3; i++) K.circ(neck[0] - Math.sin(lean) * (h * 0.08 + i * h * 0.075) + f * bw * 0.18, top + h * 0.08 + i * h * 0.075, h * 0.009, { fill: "dark", stroke: false, alpha: 0.6 });
    } else if (kind === "hose") {
      K.with(() => K.ell(0, 0, h * 0.13, len * 0.62, { fill: c.shirt || "black" }), (hip[0] + neck[0]) / 2, (hip[1] + neck[1]) / 2 + len * 0.08, lean);
      K.rect(hip[0] - h * 0.12, hip[1] - h * 0.07, h * 0.24, h * 0.1, { fill: c.pants || "white", r: h * 0.04 });
    } else {
      K.with(() => K.rect(-h * 0.12, 0, h * 0.24, len * 1.05, { fill: c.shirt || "shirt", r: h * 0.06, lw: lw * 1.1 }), neck[0], neck[1], lean);
      if (o.hatch !== false) for (let i = 0; i < 5; i++) K.line([[neck[0] - f * h * 0.1, neck[1] + len * (0.3 + i * 0.13)], [neck[0] - f * h * 0.02, neck[1] + len * (0.24 + i * 0.13)]], { lw: lw * 0.35 });
    }
    // head
    if (kind === "hose") {
      K.circ(head[0], head[1], hr, { fill: "black" });
      K.ell(head[0] + f * hr * 0.15, head[1] + hr * 0.2, hr * 0.78, hr * 0.62, { fill: "skin", lw: lw * 0.5 });
      for (let s = -1; s <= 1; s++) K.line(K.bez([head[0] + s * hr * 0.2, head[1] - hr * 0.95], [head[0] + s * hr * 0.5, head[1] - hr * 1.5], [head[0] + s * hr * 0.9, head[1] - hr * 1.3], [head[0] + s * hr * 0.6, head[1] - hr * 1.15], 8), { lw: lw * 0.8 });
    } else K.circ(head[0], head[1], hr, { fill: kind === "stick" ? c.head || (P.look === "line" ? null : "white") : c.skin || "skin", lw: lw * (kind === "ink" ? 1.1 : 0.9) });
    if (o.hair && kind !== "hose") K.poly(K.ellPts(head[0], head[1] - hr * 0.15, hr * 1.02, hr * 0.92, Math.PI * 1.02, Math.PI * 1.98, 14).concat([[head[0] + hr, head[1] - hr * 0.1], [head[0] - hr, head[1] - hr * 0.1]]), { fill: c.hair || "hair", lw: lw * 0.6 });
    if (o.hat === "cap") {
      K.poly(K.ellPts(head[0], head[1] - hr * 0.25, hr * 1.02, hr * 0.85, Math.PI, TAU, 14), { fill: c.hat || "green", lw: lw * 0.7 });
      K.ell(head[0] + f * hr * 0.75, head[1] - hr * 0.28, hr * 0.55, hr * 0.12, { fill: c.hat || "green", lw: lw * 0.6 });
    } else if (o.hat === "top") {
      K.rect(head[0] - hr * 0.65, head[1] - hr * 1.9, hr * 1.3, hr * 1.2, { fill: "dark", lw: lw * 0.6 });
      K.rect(head[0] - hr * 1.05, head[1] - hr * 0.8, hr * 2.1, hr * 0.18, { fill: "dark", lw: lw * 0.6, r: hr * 0.08 });
    } else if (o.hat === "helmet") K.circ(head[0], head[1], hr * 1.25, { fill: "glass", alpha: 0.35, lw: lw * 0.6 });
    if (kind === "ink" && o.nose !== false) K.ell(head[0] + f * hr * 0.32, head[1] + hr * 0.12, hr * 0.22, hr * 0.16, { fill: c.skin || "skin", lw: lw * 0.6 });
    const hoseNose = () => kind === "hose" && o.face !== false && K.ell(head[0] + f * hr * 0.32, head[1] + hr * 0.24, hr * 0.2, hr * 0.15, { fill: "black", stroke: false });
    if (o.face !== false) K.face(head[0], head[1] + (kind === "hose" ? hr * 0.02 : 0), hr, { mood: o.mood, dir: f, mouth: o.mouth, blink: o.blink, look: o.look, big: kind === "hose" || o.bigEyes, pie: kind === "hose", eye: kind === "hose" ? 0.14 : 0.13 });
    hoseNose();
    // front limbs
    limbs(lF, c.legs || dark, kind === "hose" ? lw * 1.6 : lw);
    shoe(lF);
    if (o.holdBack) o.holdBack(aB[2]);
    limbs(aF, c.arms || dark, kind === "hose" ? lw * 1.4 : lw * 0.9);
    const hand = (pt) => (kind === "hose" ? K.circ(pt[2][0], pt[2][1], lw * 2, { fill: "white", lw: lw * 0.5 }) : kind !== "stick" ? K.circ(pt[2][0], pt[2][1], lw * 1.05, { fill: c.hand || (kind === "ink" ? "skin" : "dark"), lw: lw * 0.4 }) : null);
    hand(aB); hand(aF);
    if (o.hold) o.hold(aF[2]);
    return { handF: aF[2], handB: aB[2], head, hr, neck, hip };
  };

  // ---------- particles and film ----------
  // n deterministic particles; fn(i, k (0..1 life), rand(j)) draws one
  K.particles = (n, t, life, fn, seed = 0) => {
    for (let i = 0; i < n; i++) { const off = K.hash(i + seed * 31) * life, k = ((t + off) % life) / life; fn(i, k, (j) => K.hash(i * 7.31 + j * 3.17 + seed)); }
  };
  K.grain = (amount = 0.08, t = 0, cell = 3) => {
    const ctx = K.ctx, R = K.R;
    if (!K._grain) {
      const g = document.createElement("canvas");
      g.width = 256; g.height = 256;
      const gx = g.getContext("2d"), im = gx.createImageData(256, 256);
      for (let i = 0; i < im.data.length; i += 4) { const v = K.hash(i * 0.37) * 255; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; }
      gx.putImageData(im, 0, 0);
      K._grain = g;
    }
    ctx.save();
    ctx.globalAlpha = amount;
    ctx.globalCompositeOperation = "overlay";
    const ox = Math.floor(K.hash(Math.floor(t * 24)) * 256), oy = Math.floor(K.hash(Math.floor(t * 24) + 5) * 256);
    ctx.translate(-ox * cell, -oy * cell);
    ctx.scale(cell, cell);
    ctx.fillStyle = ctx.createPattern(K._grain, "repeat");
    ctx.fillRect(ox, oy, R.w / cell + 256, R.h / cell + 256);
    ctx.restore();
  };
  K.vignette = (k = 0.5, color = "0,0,0") => {
    const ctx = K.ctx, R = K.R, g = ctx.createRadialGradient(R.w / 2, R.h / 2, R.h * 0.25, R.w / 2, R.h / 2, R.h * 0.75);
    g.addColorStop(0, `rgba(${color},0)`);
    g.addColorStop(1, `rgba(${color},${k})`);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, R.w, R.h);
  };
  // camera: per-beat push in, drift and a kick on the cut; returns {zoom, x, y, rot}
  K.camera = (t, o = {}) => {
    const B = K.beatAt(t), seed = B.i * 3.7;
    const kick = 1 - K.ease.out(K.seg(B.lt, 0, o.kickTime ?? 0.35));
    const zoom = (o.base || 1.04) + (o.push ?? 0.08) * K.ease.io(B.p) + (o.kick ?? 0.06) * kick;
    const x = K.noise(t * 0.35, seed) * (o.drift ?? 18) + (K.hash(seed) - 0.5) * (o.offset ?? 40);
    const y = K.noise(t * 0.3, seed + 4) * (o.drift ?? 18);
    const shake = o.shake ? o.shake * (K.noise(t * 22, 9) * 1) : 0;
    return { zoom, x: x + shake, y: y + shake * 0.6, rot: (o.roll ?? 0.006) * K.noise(t * 0.2, 2), B };
  };
  K.applyCam = (cam, fx = 0.5, fy = 0.5) => {
    const c = K.ctx, R = K.R;
    c.translate(R.w * fx + cam.x, R.h * fy + cam.y);
    c.rotate(cam.rot);
    c.scale(cam.zoom, cam.zoom);
    c.translate(-R.w * fx, -R.h * fy);
  };
  // cast picker: a stable pose per beat from its mood and action
  K.beatPose = (tags, i) => tags.action === "point" ? "point" : tags.action === "fight" ? "punch" : K.moodPose[tags.mood] || ["talk", "point", "shrug", "hold", "talk", "wave"][i % 6];

  // ---------- small 3D: flat shading, painter's sort, fog ----------
  const V = {
    sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
    mul: (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
    cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
    norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  };
  K.V = V;
  const T3 = (K.T3 = {
    faces: [], under: [], stack: [], m: null, cam: null, light: V.norm([-0.5, 0.9, 0.4]), amb: 0.42, fog: null, outline: null, view: null,
  });
  const I = () => [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];
  const mm = (a, b) => [ // a * b, 3x3 + translation
    a[0] * b[0] + a[1] * b[3] + a[2] * b[6], a[0] * b[1] + a[1] * b[4] + a[2] * b[7], a[0] * b[2] + a[1] * b[5] + a[2] * b[8],
    a[3] * b[0] + a[4] * b[3] + a[5] * b[6], a[3] * b[1] + a[4] * b[4] + a[5] * b[7], a[3] * b[2] + a[4] * b[5] + a[5] * b[8],
    a[6] * b[0] + a[7] * b[3] + a[8] * b[6], a[6] * b[1] + a[7] * b[4] + a[8] * b[7], a[6] * b[2] + a[7] * b[5] + a[8] * b[8],
    a[0] * b[9] + a[1] * b[10] + a[2] * b[11] + a[9], a[3] * b[9] + a[4] * b[10] + a[5] * b[11] + a[10], a[6] * b[9] + a[7] * b[10] + a[8] * b[11] + a[11],
  ];
  const tp = (m, p) => [m[0] * p[0] + m[1] * p[1] + m[2] * p[2] + m[9], m[3] * p[0] + m[4] * p[1] + m[5] * p[2] + m[10], m[6] * p[0] + m[7] * p[1] + m[8] * p[2] + m[11]];
  K.d3 = {
    begin(cam, o = {}) {
      T3.faces = []; T3.under = []; T3.stack = []; T3.m = I();
      T3.fog = o.fog || null; T3.amb = o.amb ?? 0.42; T3.light = V.norm(o.light || [-0.5, 0.9, 0.4]); T3.outline = o.outline ?? null;
      T3.view = o.view || { w: K.R.w, h: K.R.h };
      const f = V.norm(V.sub(cam.target, cam.pos)), r = V.norm(V.cross(f, [0, 1, 0])), u = V.cross(r, f);
      T3.cam = { ...cam, f, r, u, fl: T3.view.h / 2 / Math.tan(((cam.fov || 50) * Math.PI) / 360) };
    },
    push() { T3.stack.push(T3.m); }, pop() { T3.m = T3.stack.pop(); },
    move(x, y, z) { T3.m = mm(T3.m, [1, 0, 0, 0, 1, 0, 0, 0, 1, x, y, z]); },
    rotY(a) { const c = Math.cos(a), s = Math.sin(a); T3.m = mm(T3.m, [c, 0, s, 0, 1, 0, -s, 0, c, 0, 0, 0]); },
    rotX(a) { const c = Math.cos(a), s = Math.sin(a); T3.m = mm(T3.m, [1, 0, 0, 0, c, -s, 0, s, c, 0, 0, 0]); },
    rotZ(a) { const c = Math.cos(a), s = Math.sin(a); T3.m = mm(T3.m, [c, -s, 0, s, c, 0, 0, 0, 1, 0, 0, 0]); },
    scale(x, y = x, z = x) { T3.m = mm(T3.m, [x, 0, 0, 0, y, 0, 0, 0, z, 0, 0, 0]); },
    // one face from local points (counter-clockwise seen from outside)
    face(pts, color, o = {}) {
      const w = pts.map((p) => tp(T3.m, p));
      (o.under ? T3.under : T3.faces).push({ w, color, o });
    },
    box(w, h, d, color, o = {}) { // bottom centered at the origin
      const x = w / 2, z = d / 2, c = (i) => (Array.isArray(color) ? color[i] : color);
      const v = [[-x, 0, -z], [x, 0, -z], [x, h, -z], [-x, h, -z], [-x, 0, z], [x, 0, z], [x, h, z], [-x, h, z]];
      const F = [[4, 5, 6, 7, "front"], [1, 0, 3, 2, "back"], [5, 1, 2, 6, "right"], [0, 4, 7, 3, "left"], [7, 6, 2, 3, "top"], [0, 1, 5, 4, "bottom"]];
      F.forEach((q, i) => { if (o.skip?.includes(q[4])) return; K.d3.face(q.slice(0, 4).map((k) => v[k]), c(i), { ...o, name: q[4], decal: o.decals?.[q[4]] }); });
    },
    cyl(r, h, color, n = 8, o = {}) {
      const ring = (y) => Array.from({ length: n }, (_, i) => [Math.cos((i / n) * TAU) * r, y, Math.sin((i / n) * TAU) * r]);
      const a = ring(0), b = ring(h), r2 = o.top ?? r;
      const b2 = b.map((p) => [(p[0] * r2) / r, p[1], (p[2] * r2) / r]);
      for (let i = 0; i < n; i++) { const j = (i + 1) % n; K.d3.face([a[j], a[i], b2[i], b2[j]], color, o); }
      if (r2 > 0.001) K.d3.face([...b2].reverse(), o.cap || color, o);
      if (!o.noBottom) K.d3.face(a, color, o);
    },
    cone(r, h, color, n = 8, o = {}) { K.d3.cyl(r, h, color, n, { ...o, top: 0.0001 }); },
    sphere(r, color, nu = 8, nv = 6, o = {}) {
      const P3 = (i, j) => { const th = (i / nu) * TAU, ph = (j / nv) * Math.PI; return [Math.cos(th) * Math.sin(ph) * r * (o.sx || 1), Math.cos(ph) * r * (o.sy || 1), Math.sin(th) * Math.sin(ph) * r * (o.sz || 1)]; };
      for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) K.d3.face([P3(i, j), P3(i + 1, j), P3(i + 1, j + 1), P3(i, j + 1)].reverse(), Array.isArray(color) ? color[j % color.length] : color, o);
    },
    prism(w, h, d, color, o = {}) { // a roof: triangle along z
      const x = w / 2, z = d / 2;
      K.d3.face([[-x, 0, z], [x, 0, z], [0, h, z]], color, o);
      K.d3.face([[x, 0, -z], [-x, 0, -z], [0, h, -z]], color, o);
      K.d3.face([[x, 0, z], [x, 0, -z], [0, h, -z], [0, h, z]], o.roof || color, o);
      K.d3.face([[-x, 0, -z], [-x, 0, z], [0, h, z], [0, h, -z]], o.roof || color, o);
    },
    ground(x0, z0, x1, z1, color, n = 6, o = {}) {
      const dx = (x1 - x0) / n, dz = (z1 - z0) / n;
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
        const c = typeof color === "function" ? color(i, j) : color;
        K.d3.face([[x0 + i * dx, 0, z0 + (j + 1) * dz], [x0 + (i + 1) * dx, 0, z0 + (j + 1) * dz], [x0 + (i + 1) * dx, 0, z0 + j * dz], [x0 + i * dx, 0, z0 + j * dz]], c, { under: true, ...o });
      }
    },
    project(p) {
      const c = T3.cam, d = V.sub(p, c.pos), z = V.dot(d, c.f);
      if (z < 0.05) return null;
      return [T3.view.w / 2 + (V.dot(d, c.r) * c.fl) / z, T3.view.h / 2 - (V.dot(d, c.u) * c.fl) / z, z];
    },
    end(ctx) {
      ctx = ctx || K.ctx;
      const c = T3.cam, draw = [];
      for (const list of [T3.under, T3.faces]) {
        const out = [];
        for (const F of list) {
          const n = V.norm(V.cross(V.sub(F.w[1], F.w[0]), V.sub(F.w[2], F.w[0])));
          const ctr = V.mul(F.w.reduce((a, p) => V.add(a, p), [0, 0, 0]), 1 / F.w.length);
          if (!F.o.both && V.dot(n, V.sub(c.pos, ctr)) <= 0) continue;
          const s = F.w.map((p) => K.d3.project(p));
          if (s.some((p) => !p)) continue;
          const z = V.dot(V.sub(ctr, c.pos), c.f);
          out.push({ F, s, n, z: F.o.z ?? z });
        }
        if (list === T3.faces) out.sort((a, b) => b.z - a.z);
        draw.push(...out);
      }
      ctx.save();
      ctx.lineJoin = "round";
      for (const { F, s, n, z } of draw) {
        let col = typeof F.color === "string" ? F.color : "#888";
        if (!F.o.flat) { const k = T3.amb + (1 - T3.amb) * Math.max(0, V.dot(n, T3.light)); col = K.mixc(col, "#000000", 1 - Math.min(1.15, k)); if (k > 1) col = K.mixc(col, "#ffffff", k - 1); }
        if (F.o.glow) col = F.color;
        if (T3.fog) col = K.mixc(col.startsWith("rgb") ? rgbHex(col) : col, T3.fog.color, K.clamp((z - T3.fog.near) / (T3.fog.far - T3.fog.near)));
        const fill = col.startsWith("rgb") ? col : col;
        ctx.beginPath();
        s.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
        ctx.strokeStyle = T3.outline || fill;
        ctx.lineWidth = T3.outline ? (F.o.lw || 2.5) : 1;
        ctx.stroke();
        if (F.o.decal) { // paint a 2D drawing onto the face: unit square (0..1) mapped on its corners
          const [a, b, , d] = s;
          ctx.save();
          ctx.setTransform(b[0] - a[0], b[1] - a[1], d[0] - a[0], d[1] - a[1], a[0], a[1]);
          F.o.decal(ctx);
          ctx.restore();
        }
      }
      ctx.restore();
    },
  };
  const rgbHex = (c) => { const m = c.match(/[\d.]+/g).map(Number); return "#" + m.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, "0")).join(""); };
  const _mixc = K.mixc;
  K.mixc = (c1, c2, k) => _mixc(c1.startsWith("rgb") ? rgbHex(c1) : c1, c2.startsWith("rgb") ? rgbHex(c2) : c2, k);
})();
