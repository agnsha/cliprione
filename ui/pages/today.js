// Today: the day at a glance. A hero with the big numbers, autopilot countdown, what needs you, a ring per platform,
// latest reels, charts, the day rail and the live feed. Data: GET /api/today (engine/features/system/today.py)
// and GET /api/grow/sessions for minutes per day.
(() => {
  const { h } = C;
  const icon = C.icon, bubble = (name) => h("span", { class: "bubble" }, icon(name));
  const SITE = { instagram: "Instagram", youtube: "YouTube", tiktok: "TikTok", x: "X", facebook: "Facebook", threads: "Threads", pinterest: "Pinterest" };
  const METERS = { likes: "Likes", follows: "Follows", comments: "Comments" };
  const FEED_ICON = { error: "error_circle", ok: "checkmark_circle", warn: "warning", tool: "bot", ai: "bot", job: "arrow_sync", post: "send", info: "info", grow: "people", research: "search" };
  const NEED_ICON = { approval: "checkmark_circle", signin: "person", post: "send", run: "bot", ai: "bot", hook: "video_clip", disk: "hard_drive" };
  const TRACKS = [
    { id: "run", label: "Autopilot", kinds: ["run", "plan"] },
    { id: "post", label: "Posts", kinds: ["post"] },
    { id: "research", label: "Research", kinds: ["research"] },
    { id: "error", label: "Failures", kinds: ["error"] },
  ];
  // times read in the engine's day (its local midnight and offset), so the rail, its ticks and every label agree
  let OFF = -new Date().getTimezoneOffset() * 60;
  const local = (ts) => new Date((ts + OFF) * 1000);
  const hm = (ts) => local(ts).toISOString().slice(11, 16);
  const has = (id) => C.pages.some((p) => p.id === id);
  const firstPage = (ids) => (ids || []).find(has);
  const clock = (s) => { s = Math.max(0, Math.floor(s)); return [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((x) => String(x).padStart(2, "0")).join(":"); };

  const css = `
.td-setup{display:grid;gap:var(--s-3)}.td-setup>header{display:flex;align-items:baseline;justify-content:space-between}
.td-setup .meter{height:6px}.td-setup .meter>i{background:var(--signal)}
.td-steps{list-style:none;margin:0;padding:0;display:grid;gap:2px}
.td-steps li{display:flex;align-items:center;gap:var(--s-3);padding:10px 12px;border-radius:12px}
.td-steps li.next{background:var(--signal-wash)}
.td-steps .n{flex:none;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font:600 13px var(--font);background:var(--surface-2);color:var(--ink-2)}
.td-steps li.ok .n{background:var(--ok);color:#fff}.td-steps li.ok b{color:var(--ink-2);text-decoration:line-through;text-decoration-color:var(--line-2)}
.td-steps li.next .n{background:var(--signal);color:var(--on-signal)}
  .td { display: grid; gap: var(--s-5); }
  .td h3.cap { margin: 0 0 calc(var(--s-3) * -1); font: 600 15px/1.3 var(--display); }
  .td-hero { display: grid; gap: var(--s-6); padding: var(--s-6); border-radius: var(--r-4); border: 1px solid var(--line);
    background: radial-gradient(120% 160% at 0% 0%, var(--signal-wash), var(--surface) 64%); box-shadow: var(--shadow-card); }
  .td-hero-top { display: flex; align-items: center; gap: var(--s-4); flex-wrap: wrap; }
  .td-hero h2 { margin: 0; font: 600 30px/1.15 var(--display); letter-spacing: -.02em; }
  .td-hero p { margin: 4px 0 0; color: var(--ink-2); }
  .td-hero .btn { margin-left: auto; }
  .td-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .td-stat { display: grid; gap: 6px; align-content: start; padding: 0 var(--s-5); border-left: 1px solid var(--line-2); min-width: 0; }
  .td-stat:first-child { padding-left: 0; border-left: 0; }
  .td-stat .v { font: 600 42px/1 var(--display); letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
  .td-stat .v small { font-size: 20px; color: var(--ink-2); letter-spacing: 0; }
  .td-stat .k { font-weight: 600; font-size: 13px; }
  .td-stat .d { font-size: 12.5px; color: var(--ink-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .td-stat .d.up { color: var(--ok); font-weight: 600; } .td-stat .d.down { color: var(--bad); font-weight: 600; }
  .td-two { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: var(--s-5); }
  .td-ap-big { display: grid; gap: 4px; padding: var(--s-2) 0; }
  .td-ap-big .lbl { font-size: 13px; color: var(--ink-2); }
  .td-count { font: 600 54px/1.05 var(--mono); letter-spacing: -.05em; font-variant-numeric: tabular-nums; }
  .td-count.off { color: var(--ink-3); font-family: var(--display); letter-spacing: -.02em; }
  .td-ap-big .at { font-size: 13px; color: var(--ink-2); }
  .td-ap-foot { display: flex; align-items: center; gap: var(--s-2); flex-wrap: wrap; }
  .td-plan-d { border-top: 1px solid var(--line); padding-top: var(--s-3); }
  .td-plan-d summary { cursor: pointer; font-size: 13px; font-weight: 600; color: var(--ink-2); }
  .td-plan { margin: var(--s-3) 0 0; padding-left: 22px; display: grid; gap: 6px; font-size: 13.5px; }
  .td-plan li::marker { font-family: var(--mono); color: var(--ink-3); font-size: 12px; }
  .td-plan .k { color: var(--ink-3); font-size: 12px; margin-left: 6px; }
  .td-needs > li { align-items: flex-start; }
  .td-needs > li .ic { color: var(--warn); margin-top: 2px; }
  .td-clear { display: grid; justify-items: center; gap: 4px; text-align: center; padding: var(--s-5) var(--s-3); }
  .td-clear .bubble { color: var(--ok); }
  .td-clear b { font: 600 15px var(--display); } .td-clear span { color: var(--ink-2); font-size: 13px; max-width: 34ch; }
  .td-plats { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: var(--s-4); }
  .td-plat { gap: var(--s-4); padding: var(--s-4) var(--s-5); }
  .td-plat-top { display: flex; align-items: center; gap: var(--s-4); }
  .td-plat .ring { width: 72px; height: 72px; }
  .td-plat .who { display: grid; gap: 2px; min-width: 0; }
  .td-plat .who b { font: 600 16px var(--display); }
  .td-plat .who small { color: var(--ink-2); font-size: 12.5px; }
  .td-plat .st { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--ink-2); }
  .td-ms { display: grid; gap: 8px; }
  .td-m { display: grid; grid-template-columns: 64px 1fr 44px; align-items: center; gap: var(--s-2); font-size: 12.5px; color: var(--ink-2); }
  .td-m .num { text-align: right; color: var(--ink); font-size: 12px; }
  .td-m .meter { height: 5px; }
  .td-main { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: var(--s-5); }
  .td-pair { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--s-5); }
  .td-reels { display: flex; gap: var(--s-4); overflow-x: auto; padding: 2px 2px var(--s-3); margin: -2px; scroll-snap-type: x proximity; }
  .td-reels .tile { width: 118px; flex: none; scroll-snap-align: start; }
  .td-reels .tile:focus-visible { outline-offset: 4px; }
  .td-feed { list-style: none; margin: 0; padding: 0; max-height: 300px; overflow-y: auto; }
  .td-feed li { display: grid; grid-template-columns: 30px minmax(0, 1fr); gap: 1px var(--s-3); padding: 10px 0; border-bottom: 1px solid var(--line); font-size: 13px; }
  .td-feed li:last-child { border-bottom: 0; }
  .td-feed .fi { grid-row: span 2; width: 30px; height: 30px; display: grid; place-items: center; border-radius: 50%; background: var(--surface-2); color: var(--ink-2); }
  .td-feed .fi .ic { width: 16px; height: 16px; }
  .td-feed li.error .fi { color: var(--bad); background: color-mix(in srgb, var(--bad) 14%, var(--surface)); }
  .td-feed li.ok .fi { color: var(--ok); background: color-mix(in srgb, var(--ok) 14%, var(--surface)); }
  .td-feed li.warn .fi { color: var(--warn); background: color-mix(in srgb, var(--warn) 14%, var(--surface)); }
  .td-feed li.post .fi { color: var(--info); background: color-mix(in srgb, var(--info) 14%, var(--surface)); }
  .td-feed .t { overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .td-feed .m { font-size: 12px; color: var(--ink-3); }
  .td-feed li.fresh { animation: td-in var(--dur-normal) var(--ease-enter); }
  .td-feed li.empty-row { display: block; padding: var(--s-4) 0; }
  @keyframes td-in { from { opacity: 0; transform: translateY(-4px); } }
  .td-live { font-size: 12px; font-weight: 500; color: var(--ink-2); display: inline-flex; align-items: center; gap: 6px; }
  .td-wk { font-size: 12.5px; color: var(--ink-2); }
  .td-day { display: grid; grid-template-columns: 96px minmax(0, 1fr); border: 1px solid var(--line); border-radius: var(--r-2); overflow: hidden; background: var(--surface); }
  .td-day .lab { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 0 10px; font-size: 12.5px; color: var(--ink-2); border-top: 1px solid var(--line); height: 30px; }
  .td-day .lab .num { color: var(--ink-3); font-size: 11.5px; }
  .td-day .lab.ruler { border-top: 0; height: 26px; }
  .td-rail { position: relative; border-left: 1px solid var(--line); }
  .td-ruler { position: relative; height: 26px; }
  .td-ruler i { position: absolute; bottom: 0; width: 1px; height: 5px; background: var(--line-2); }
  .td-ruler i.major { height: 9px; background: var(--ink-3); }
  .td-ruler span { position: absolute; top: 4px; transform: translateX(-50%); font: 10.5px/1 var(--mono); color: var(--ink-3); letter-spacing: -.02em; }
  .td-track { position: relative; height: 30px; border-top: 1px solid var(--line); }
  .td-past { position: absolute; top: 0; bottom: 0; left: 0; background: var(--surface-2); pointer-events: none; }
  .td-mk { position: absolute; top: 7px; height: 16px; min-width: 6px; padding: 0; border: 0; border-radius: 3px; cursor: pointer; background: var(--ink); }
  .td-mk:hover, .td-mk[aria-pressed="true"] { box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--ink-2); z-index: 2; }
  .td-mk.plan { background: transparent; border: 1.5px dashed var(--ink-3); }
  .td-mk.run.bad { background: var(--bad); }
  .td-mk.live { animation: pulse 1.6s ease-in-out infinite; }
  .td-mk.post { top: 9px; width: 12px; height: 12px; min-width: 12px; margin-left: -6px; border-radius: 50%; background: var(--info); }
  .td-mk.research { top: 10px; height: 10px; background: var(--ink-3); }
  .td-mk.error { top: 5px; width: 3px; min-width: 3px; height: 20px; margin-left: -1px; border-radius: 1px; background: var(--bad); }
  .td-head { position: absolute; top: 0; bottom: 0; width: 0; pointer-events: none; z-index: 3; }
  .td-head::before { content: ""; position: absolute; top: 18px; bottom: 0; left: -1px; width: 2px; background: var(--signal); box-shadow: 0 0 0 1px color-mix(in srgb, var(--on-signal) 35%, transparent); }
  .td-head b { position: absolute; top: 2px; left: 0; transform: translateX(-50%); padding: 1px 5px; border-radius: 4px; background: var(--signal); color: var(--on-signal); font: 600 11px/1.3 var(--mono); }
  .td-detail { display: flex; align-items: baseline; gap: 10px; min-height: 22px; font-size: 13px; color: var(--ink-2); }
  .td-detail .tc { color: var(--ink); }
  .td-legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--ink-2); }
  .td-legend i { display: inline-block; width: 12px; height: 8px; border-radius: 2px; margin-right: 6px; vertical-align: 0; background: var(--ink); }
  .td-legend i.plan { background: transparent; border: 1.5px dashed var(--ink-3); }
  .td-legend i.post { width: 9px; height: 9px; border-radius: 50%; background: var(--info); }
  .td-legend i.research { background: var(--ink-3); }
  .td-legend i.error { width: 3px; height: 12px; background: var(--bad); vertical-align: -2px; }
  @media (max-width: 1280px) { .td-pair { grid-template-columns: 1fr; } }
  @media (max-width: 1180px) { .td-two, .td-main { grid-template-columns: 1fr; } .td-stat .v { font-size: 34px; } .td-hero { padding: var(--s-5); } }
  @media (max-width: 760px) { .td-stats { grid-template-columns: 1fr; gap: var(--s-4); } .td-stat { padding: 0; border-left: 0; } }
  `;

  const dateLine = (d) => local(d.now).toLocaleDateString([], { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });

  function hero(d) {
    const hr = local(d.now).getUTCHours();
    const hello = hr < 5 ? "Up late" : hr < 12 ? "Good morning" : hr < 17 ? "Good afternoon" : "Good evening";
    const acc = d.accounts.find((a) => a.status === "active") || d.accounts[0];
    const who = acc ? "@" + acc.handle + (d.accounts.length > 1 ? ` and ${d.accounts.length - 1} more` : "") : d.brand || "no account yet";
    const f = d.followers, wk = f.week, sites = Object.entries(d.posts.by_site).map(([s, n]) => `${SITE[s] || s} ${n}`).join(" · ");
    const stat = (v, k, dl, cls) => h("div", { class: "td-stat" }, h("div", { class: "v" }, v), h("div", { class: "k" }, k), h("div", { class: "d " + (cls || ""), title: dl }, dl));
    return h("section", { class: "td-hero", "aria-label": "Today in numbers" },
      h("div", { class: "td-hero-top" }, h("div", {}, h("h2", {}, hello), h("p", {}, `${who} · workspace ${d.workspace}`)),
        h("button", { class: "btn primary lg", on: { click: () => C.go("studio") } }, icon("add"), "New reel")),
      h("div", { class: "td-stats" },
        stat(d.posts.target ? [String(d.posts.done), h("small", {}, ` / ${d.posts.target}`)] : String(d.posts.done), "Posts today", sites || (d.posts.target ? "none yet" : "no daily target set")),
        stat(f.total == null ? "–" : C.fmt.n(f.total), "Followers", wk == null ? "no numbers yet" : `${wk >= 0 ? "+" : ""}${C.fmt.n(wk)} this week`, wk > 0 ? "up" : wk < 0 ? "down" : ""),
        stat(String(d.reels.posted), "Reels posted", d.reels.in_works ? `${d.reels.in_works} in the works` : d.reels.posted_today ? `+${d.reels.posted_today} today` : "none today")));
  }

  // The signature: a 24 h edit-bay rail. One track per kind of work, a playhead at now, mono hour ticks.
  function dayTimeline(d, detail) {
    const P = (t) => Math.max(0, Math.min(100, ((t - d.day_start) / 864)));
    const nowP = P(d.now);
    const ruler = h("div", { class: "td-ruler", "aria-hidden": "true" });
    for (let i = 0; i <= 24; i++) {
      ruler.append(h("i", { class: i % 3 ? "" : "major", style: { left: `calc(${(i / 24) * 100}% - ${i === 24 ? 1 : 0}px)` } }));
      if (i % 3 === 0 && i > 0 && i < 24) ruler.append(h("span", { style: { left: (i / 24) * 100 + "%" } }, String(i).padStart(2, "0") + ":00"));
    }
    const rail = h("div", { class: "td-rail" }, ruler);
    const labels = [h("div", { class: "lab ruler", "aria-hidden": "true" }, h("span", { class: "num" }, "00:00"))];
    let selected = null;
    const pick = (btn, m) => {
      selected?.setAttribute("aria-pressed", "false");
      selected = btn; btn.setAttribute("aria-pressed", "true");
      detail.dataset.sel = "1";
      C.clear(detail, h("span", { class: "tc" }, m.end && m.end - m.at > 90 ? `${hm(m.at)}–${hm(m.end)}` : hm(m.at)), h("span", {}, m.label),
        m.url && /^https:\/\//.test(m.url) && window.cliprione ? h("button", { class: "btn quiet sm", on: { click: () => window.cliprione.openExternal(m.url) } }, "Open post") : null,
        m.kind === "run" && m.report && has("autopilot") ? h("button", { class: "btn quiet sm", on: { click: () => C.go("autopilot", { report: m.report }) } }, "Open report") : null);
    };
    for (const t of TRACKS) {
      const ms = d.timeline.filter((m) => t.kinds.includes(m.kind));
      const done = ms.filter((m) => m.kind !== "plan").length;
      labels.push(h("div", { class: "lab" }, h("span", {}, t.label), h("span", { class: "num" }, String(done))));
      const track = h("div", { class: "td-track", role: "group", "aria-label": `${t.label}: ${done} today` }, h("div", { class: "td-past", style: { width: nowP + "%" } }));
      for (const m of ms) {
        const span = m.end && m.end - m.at > 60 && m.kind !== "post" && m.kind !== "error";
        const cls = ["td-mk", m.kind, m.live ? "live" : "", m.kind === "run" && /fail|stop|error/i.test(m.status || "") ? "bad" : ""].join(" ");
        const b = h("button", { class: cls, "aria-pressed": "false", title: `${hm(m.at)} · ${m.label}`, "aria-label": `${hm(m.at)} ${m.label}`,
          style: { left: P(m.at) + "%", width: span ? Math.max(0.4, P(m.end) - P(m.at)) + "%" : null } });
        b.addEventListener("click", () => pick(b, m));
        track.append(b);
      }
      rail.append(track);
    }
    const flag = nowP > 96 ? "translateX(-100%)" : nowP < 4 ? "none" : null;  // keep the time flag inside the rail
    rail.append(h("div", { class: "td-head", style: { left: nowP + "%" }, "aria-hidden": "true" }, h("b", { style: { transform: flag } }, hm(d.now))));
    if (!d.timeline.length) C.clear(detail, h("span", { class: "hint" }, "Nothing on the rail yet today. Runs, posts and failures land here as they happen."));
    else if (!detail.dataset.sel) C.clear(detail, h("span", { class: "hint" }, "Pick a marker to see what happened."));
    return h("div", { class: "td-day", role: "img", "aria-label": `Today from 00:00 to 24:00, now ${hm(d.now)}: ${d.timeline.length} things on the rail` }, h("div", {}, labels), rail);
  }

  function autopilot(d, onRun, planBody) {
    const ap = d.autopilot;
    let big, at = "";
    if (ap.running) { big = h("div", { class: "td-count off" }, "Running"); at = h("span", { class: "badge info" }, h("span", { class: "dot live" }), "A run is going now"); }
    else if (ap.on && ap.next_at) {
      big = h("div", { class: "td-count", "data-count": ap.next_at, role: "timer", "aria-label": "Time until the next autopilot run" }, clock(ap.next_at - Date.now() / 1000));
      at = `At ${hm(ap.next_at)}${ap.next_at >= d.day_start + 86400 ? " tomorrow" : ""}${ap.runs_today != null ? ` · ${ap.runs_today} run${ap.runs_today === 1 ? "" : "s"} so far today` : ""}`;
    } else if (ap.on) { big = h("div", { class: "td-count off" }, "Done today"); at = "No run left until tomorrow."; }
    else { big = h("div", { class: "td-count off" }, "Off"); at = ap.source ? "Turn it on and the AI posts and engages on a schedule." : "Set it up and the AI runs your accounts on a schedule."; }
    return h("div", { class: "stack" },
      h("div", { class: "td-ap-big" }, h("span", { class: "lbl" }, ap.on && ap.next_at && !ap.running ? "Next run in" : "Status"), big, h("span", { class: "at" }, at)),
      h("div", { class: "td-ap-foot" },
        ap.on || ap.running ? h("button", { class: "btn", disabled: !!ap.running, on: { click: (e) => onRun(e.currentTarget) } }, icon("play", "sm"), "Run now")
          : has("autopilot") ? h("button", { class: "btn", on: { click: () => C.go("autopilot") } }, icon("airplane_take_off", "sm"), "Set up autopilot") : null,
        ap.on && has("autopilot") ? h("button", { class: "btn quiet", on: { click: () => C.go("autopilot", { view: "reports" }) } }, icon("document_text", "sm"), "Reports") : null),
      planBody);
  }

  function needs(d) {
    if (!d.needs.length) return h("div", { class: "td-clear" }, bubble("checkmark_circle"), h("b", {}, "All clear"), h("span", {}, "Approvals, lost sign-ins and failed posts show up here."));
    return h("div", { class: "stack" }, h("ul", { class: "list td-needs" }, d.needs.slice(0, 4).map((n) => {
      const page = firstPage(n.pages);
      return h("li", {}, icon(NEED_ICON[n.kind] || "warning"),
        h("div", { class: "grow" }, h("div", {}, n.text), n.detail ? h("div", { class: "hint ellipsis" }, n.detail) : null),
        page ? h("button", { class: "btn sm", on: { click: () => C.go(page, n.params) } }, "Open") : null);
    })), d.needs.length > 4 ? h("p", { class: "hint" }, `and ${d.needs.length - 4} more`) : null);
  }

  function plan(d) {
    const p = d.plan;
    if (p == null) return null;
    const steps = typeof p === "string" ? [] : (p.steps || []).slice(0, 8);
    if (!steps.length) return null;
    return h("details", { class: "td-plan-d" }, h("summary", {}, `Today's plan · ${steps.length} step${steps.length === 1 ? "" : "s"}`),
      h("ol", { class: "td-plan" }, steps.map((s) => h("li", {}, s.do || s.text || JSON.stringify(s), s.stage ? h("span", { class: "k" }, s.stage) : null))));
  }

  const ring = (done, limit) => {
    const R = 31, len = 2 * Math.PI * R, v = limit ? Math.min(1, done / limit) : 0, svg = C.svg("svg", { viewBox: "0 0 72 72", "aria-hidden": "true" });
    svg.append(C.svg("circle", { class: "trk", cx: 36, cy: 36, r: R }), C.svg("circle", { class: "val", cx: 36, cy: 36, r: R, "stroke-dasharray": len, "stroke-dashoffset": len * (1 - v) }));
    return h("div", { class: "ring" + (v >= 1 ? " done" : ""), role: "img", "aria-label": limit ? `${done} of ${limit} posts today` : `${done} posts today` }, svg, h("b", {}, limit ? `${done}/${limit}` : String(done)));
  };

  function platforms(d) {
    if (!d.rows.length) return h("div", { class: "card" }, h("div", { class: "empty" }, bubble("people"), h("h3", {}, d.accounts.length ? "No platform is switched on" : "Add your first account"),
      h("p", {}, d.accounts.length ? "Switch a platform on to see its posts and limits here." : "Its platforms, posts and daily limits show up here."),
      has("accounts") ? h("button", { class: "btn", on: { click: () => C.go("accounts") } }, icon("person_add", "sm"), d.accounts.length ? "Open Accounts" : "Add account") : null));
    return h("div", { class: "td-plats" }, d.rows.map((r) => {
      const st = r.signed_in === true ? ["ok", "Signed in"] : r.signed_in === false ? ["bad", "Signed out"] : ["", "Not checked"];
      return h("div", { class: "card td-plat" },
        h("div", { class: "td-plat-top" }, ring(r.posts.done, r.posts.limit),
          h("div", { class: "who" }, h("b", {}, SITE[r.site] || r.site), h("small", { class: "ellipsis" }, r.handle ? "@" + r.handle : "no handle"), h("span", { class: "st" }, h("span", { class: "dot " + st[0] }), st[1]))),
        h("div", { class: "td-ms" }, Object.entries(METERS).map(([k, label]) => {
          const a = r.actions.find((x) => x.key === k) || { done: 0, limit: null }, v = a.limit ? Math.min(1, a.done / a.limit) : 0;
          return h("div", { class: "td-m" }, h("span", {}, label),
            h("div", { class: "meter" + (v >= 1 ? " full" : ""), role: "meter", "aria-label": label, "aria-valuemin": 0, "aria-valuemax": a.limit || 0, "aria-valuenow": a.done, style: { "--v": v } }, h("i")),
            h("span", { class: "num" }, a.limit ? `${a.done}/${a.limit}` : a.done ? String(a.done) : "–"));
        })));
    }));
  }

  function reels(d) {
    const list = d.reels.latest;
    if (!list.length) return h("div", { class: "empty" }, bubble("movies_and_tv"), h("h3", {}, "No reels yet"), h("p", {}, "Studio starts you from a format."),
      h("button", { class: "btn", on: { click: () => C.go("studio") } }, icon("add", "sm"), "New reel"));
    const STATUS = { draft: "Draft", needs_hook: "Needs a hook", rendering: "Rendering", rendered: "Ready", posted: "Posted" };
    return h("div", { class: "td-reels" }, list.slice(0, 8).map((r) => h("button", { class: "tile", on: { click: () => C.go("studio", { id: r.id }) }, "aria-label": `Open ${r.title || r.hook || "reel"} in Studio` },
      h("div", { class: "frame" }, h("span", { class: "badge" + (r.status === "needs_hook" ? " signal" : "") }, STATUS[r.status] || r.status || "Draft"),
        r.cover ? h("img", { src: C.media(r.cover, r.updated), alt: "", loading: "lazy", on: { error: (e) => e.target.remove() } }) : null),
      h("span", { class: "t ellipsis" }, r.title || r.hook || "Untitled reel"),
      h("span", { class: "m ellipsis" }, [r.duration ? C.fmt.dur(r.duration) : null, r.updated ? C.fmt.ago(r.updated) : null].filter(Boolean).join(" · ")))));
  }

  function followers(d) {
    const s = d.followers.series;
    if (!s.length) return h("div", { class: "empty" }, bubble("data_trending"), h("h3", {}, "No follower numbers yet"), h("p", {}, "They appear once an account's stats are recorded."),
      has("results") ? h("button", { class: "btn", on: { click: () => C.go("results") } }, "Open Results") : null);
    const colours = ["var(--ink)", "#3aa6d8", "#f2765a", "#4cb782"];
    return h("div", { class: "stack" }, C.chart.line(s, { height: 190, width: 480, label: "Followers over time" }),
      h("div", { class: "legend" }, s.map((x, i) => h("span", {}, h("i", { style: { background: colours[i] } }), `${x.name} `, h("span", { class: "num" }, C.fmt.n(x.latest))))));
  }

  // the last 7 days of session minutes, in the engine's day
  function minutes(ses, d) {
    const days = Array.from({ length: 7 }, (_, i) => d.day_start - (6 - i) * 86400);
    const items = days.map((t0, i) => ({ label: local(t0 + 3600).toLocaleDateString([], { weekday: "short", timeZone: "UTC" }), hi: i === 6,
      value: Math.round((ses || []).filter((s) => s.started >= t0 && s.started < t0 + 86400).reduce((t, s) => t + (s.minutes || 0), 0)) }));
    const total = items.reduce((t, i) => t + i.value, 0);
    if (!total) return h("div", { class: "empty" }, bubble("timer"), h("h3", {}, "No sessions this week"), h("p", {}, "Time spent warming up and engaging adds up here."));
    return h("div", { class: "stack" }, C.chart.cols(items, { height: 190, width: 480, fmt: (v) => v + "m", label: "Minutes per day this week" }), h("p", { class: "td-wk" }, `${total} min this week`));
  }

  function feedItem(e, fresh) {
    return h("li", { class: (e.kind || "") + (fresh ? " fresh" : ""), "data-id": e.id },
      h("span", { class: "fi" }, icon(FEED_ICON[e.kind] || "info")), e.kind === "tool" && e.tool  // tool lines carry raw output: name the tool, keep the output on hover
        ? h("span", { class: "t", title: e.text }, `Used ${e.tool.replace(/_/g, " ")}`) : h("span", { class: "t" }, e.text),
      h("span", { class: "m" }, h("span", { class: "tc" }, hm(e.at)), ` · ${e.source || "Cliprione"}`));
  }

  const card = (title, body, tools) => h("section", { class: "card" }, h("header", {}, h("h2", {}, title), tools ? h("div", { class: "tools" }, tools) : null), body);

  // first run: five steps, each one click away; the card leaves once all are done
  async function setup(d) {
    const ai = await C.api("/api/ai/status").catch(() => ({}));
    const steps = [
      ["Make your first reel", "Paste a Twitch, Kick or YouTube link. About 90 seconds later you have a captioned 9:16 reel.", d.reels.total > 0, "studio", "Make a reel"],
      ["Say what you post", "Name, topics and voice: every caption and hook starts from this.", !!d.brand, "settings", "Open Settings"],
      ["Add an account", "Each account gets its own browser window; you sign in once.", d.accounts.length > 0, "accounts", "Add account"],
      ["Connect an AI app (optional)", "Claude Code, Codex or Cursor gets Cliprione's tools and does the work for you.", !!ai.ok, "connect", "Connect"],
      ["Turn on autopilot", "Runs a few times a day: makes, posts and engages within your limits.", !!d.autopilot?.on, "autopilot", "Set up"],
    ];
    const done = steps.filter((x) => x[2]).length;
    if (done === steps.length) return null;
    const next = steps.findIndex((x) => !x[2]);
    return h("section", { class: "card td-setup" }, h("header", {}, h("h2", {}, "Get set up"), h("span", { class: "hint" }, `${done} of ${steps.length} done`)),
      h("div", { class: "meter", style: { "--v": done / steps.length } }, h("i")),
      h("ol", { class: "td-steps" }, steps.map(([t, p, ok, go, label], i) => h("li", { class: ok ? "ok" : i === next ? "next" : "" },
        h("span", { class: "n", "aria-hidden": "true" }, ok ? C.icon("checkmark", "sm") : String(i + 1)),
        h("div", { style: { flex: "1", minWidth: "0" } }, h("b", {}, t), h("div", { class: "hint" }, p)),
        ok ? h("span", { class: "hint" }, "Done") : h("button", { class: "btn " + (i === next ? "primary" : "") + " sm", on: { click: () => C.go(go) } }, label)))));
  }

  C.page({
    id: "today", group: "home", title: "Today", icon: "home", order: 1, sub: "What happened today and what is next",
    async render(ctx) {
      if (!document.getElementById("css-today")) document.head.append(h("style", { id: "css-today" }, css));
      const root = ctx.root;
      C.clear(root, h("div", { class: "td" }, h("div", { class: "skeleton", style: { height: "190px", borderRadius: "18px" } }),
        h("div", { class: "td-two" }, h("div", { class: "skeleton", style: { height: "230px", borderRadius: "14px" } }), h("div", { class: "skeleton", style: { height: "230px", borderRadius: "14px" } })),
        h("div", { class: "skeleton", style: { height: "160px", borderRadius: "14px" } })));

      const detail = h("div", { class: "td-detail", "aria-live": "polite" });
      const slots = { setup: h("div"), hero: h("div"), rail: h("div"), ap: h("div"), needs: h("div"), platforms: h("div"), reels: h("div"), followers: h("div"), minutes: h("div") };
      const feed = h("ul", { class: "td-feed", "aria-label": "Live feed, newest first" });
      let data = null, built = false, busy = false, sessions = null;

      const runNow = (btn) => C.act(btn, async () => {
        const r = await C.api("/api/today/run-autopilot", {});
        const res = r.result || {};
        if (res.started === false) throw new Error(res.reason || "The run did not start.");
        C.toast("Autopilot run started");
        setTimeout(load, 1500);
      }).catch(() => {});

      const paint = (d) => {
        OFF = d.tz_offset ?? OFF;
        ctx.bar.sub(dateLine(d));
        C.clear(slots.hero, hero(d));
        setup(d).then((n) => C.clear(slots.setup, n));
        C.clear(slots.rail, dayTimeline(d, detail));
        C.clear(slots.ap, autopilot(d, runNow, plan(d)));
        C.clear(slots.needs, needs(d));
        C.clear(slots.platforms, platforms(d));
        C.clear(slots.reels, reels(d));
        C.clear(slots.followers, followers(d));
        C.clear(slots.minutes, minutes(sessions, d));
        needsCount.textContent = d.needs.length ? String(d.needs.length) : "";
        needsCount.hidden = !d.needs.length;
      };
      const needsCount = h("span", { class: "badge warn", hidden: true });

      const load = async () => {
        if (busy) return;
        busy = true;
        try {
          [data, sessions] = await Promise.all([C.api("/api/today"), C.api("/api/grow/sessions").then((r) => r.sessions).catch(() => null)]);
          if (!built) {
            built = true;
            C.clear(feed, ...data.feed.map((e) => feedItem(e)));
            if (!data.feed.length) feed.append(h("li", { class: "empty-row" }, h("span", { class: "muted" }, "Quiet so far. What Cliprione and the AI do shows up here as it happens.")));
            C.clear(root, h("div", { class: "td" },
              slots.setup, slots.hero,
              h("div", { class: "td-two" }, card("Autopilot", slots.ap), card("Needs you", slots.needs, needsCount)),
              h("h3", { class: "cap" }, "Platforms"), slots.platforms,
              h("div", { class: "td-main" },
                card("Latest reels", slots.reels, has("library") ? h("button", { class: "btn quiet sm", on: { click: () => C.go("library") } }, "All reels") : null),
                card("Live feed", feed, h("span", { class: "td-live" }, h("span", { class: "dot ok" }), "Live"))),
              h("div", { class: "td-pair" }, card("Followers", slots.followers), card("Minutes per day", slots.minutes)),
              card("The day", h("div", { class: "stack" }, slots.rail, detail,
                h("div", { class: "td-legend", "aria-hidden": "true" }, h("span", {}, h("i"), "Autopilot run"), h("span", {}, h("i", { class: "plan" }), "Planned run"),
                  h("span", {}, h("i", { class: "post" }), "Post"), h("span", {}, h("i", { class: "research" }), "Research"), h("span", {}, h("i", { class: "error" }), "Failure"))))));
          }
          paint(data);
        } catch (e) {
          if (!built) C.clear(root, h("div", { class: "notice bad" }, icon("error_circle"), h("div", { class: "stack" },
            h("div", {}, h("b", {}, "Today could not load. "), e.message, ". The engine may be restarting; this page tries again every 30 seconds."),
            h("div", {}, h("button", { class: "btn sm", on: { click: load } }, "Try again")))));
        } finally { busy = false; }
      };

      let soon = null;
      ctx.on((e) => {
        if (!e || !built) return;
        feed.querySelector(".empty-row")?.remove();
        if (!feed.querySelector(`[data-id="${e.id}"]`)) feed.prepend(feedItem(e, true));
        while (feed.children.length > 60) feed.lastElementChild.remove();
        if (["error", "ok", "ai", "warn", "post"].includes(e.kind) || e.tool) { clearTimeout(soon); soon = setTimeout(load, 1500); }
      });
      ctx.every(30000, load);
      ctx.every(1000, () => root.querySelectorAll("[data-count]").forEach((n) => (n.textContent = clock(Number(n.dataset.count) - Date.now() / 1000))));
      await load();
    },
  });
})();
