// Learn: what the AI works from. Brief, ratings, hooks, topics, rules, playbook, references.
(() => {
  const h = C.h;
  const SITES = { instagram: "Instagram", youtube: "YouTube Shorts", tiktok: "TikTok", x: "X", facebook: "Facebook", threads: "Threads", pinterest: "Pinterest" };
  const HOOKS = { outcome: "Outcome", pain: "Pain", mistake: "Mistake", gap: "Gap", callout: "Callout", myth: "Myth", test: "Test", number: "Number" };

  const css = () => document.getElementById("css-learn") || document.head.append(h("style", { id: "css-learn" }, `
.ln-brief { display: grid; gap: 6px; padding: var(--s-3) var(--s-4); border: 1px solid var(--line); border-radius: var(--r-2); background: var(--surface-2); }
.ln-brief .head { display: flex; align-items: center; gap: var(--s-2); }
.ln-brief .head b { font: 600 13px var(--display); }
.ln-brief .head .tools { margin-left: auto; display: flex; gap: var(--s-2); }
.ln-brief p { margin: 0; white-space: pre-wrap; max-width: 90ch; }
.ln-brief p.clamp3 { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.ln-brief-full { white-space: pre-wrap; font-size: 15px; line-height: 1.6; max-width: 72ch; margin: 0; }
.ln-cover { width: 54px; aspect-ratio: 9/16; border-radius: var(--r-1); background: var(--surface-3); overflow: hidden; flex: none; display: grid; place-items: center; color: var(--ink-3); }
.ln-cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.ln-reel { align-items: flex-start !important; }
.ln-reel .grow { display: grid; gap: 6px; }
.ln-reel .meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12.5px; color: var(--ink-2); }
.ln-stars { display: inline-flex; gap: 2px; border: 0; margin: 0; padding: 0; }
.ln-stars legend { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.ln-stars input { position: absolute; opacity: 0; width: 1px; height: 1px; }
.ln-stars label { width: 26px; height: 26px; display: grid; place-items: center; cursor: pointer; border-radius: var(--r-1); }
.ln-stars label i { width: 18px; height: 18px; background: var(--surface-3); box-shadow: inset 0 0 0 1px var(--line-2);
  clip-path: polygon(50% 0, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%); }
.ln-stars label.on i { background: var(--ink); }
.ln-stars label:hover i { background: var(--ink-2); }
.ln-stars input:focus-visible + label { outline: 2px solid var(--signal); outline-offset: 1px; }
.ln-note { max-width: 520px; min-height: 30px; padding: 4px 10px; font-size: 13px; }
.ln-thumbs { display: inline-flex; gap: 4px; }
.ln-thumbs .btn[aria-pressed="true"] { background: var(--ink); color: var(--surface); border-color: transparent; }
.ln-pb { display: grid; grid-template-columns: 230px minmax(0, 1fr); gap: var(--s-5); align-items: start; }
.ln-pb nav { display: grid; gap: 2px; position: sticky; top: 80px; }
.ln-pb nav .g { font-size: 12px; font-weight: 600; color: var(--ink-3); padding: 10px 10px 4px; }
.ln-pb nav button { text-align: left; border: 0; background: transparent; padding: 6px 10px; border-radius: var(--r-1); cursor: pointer; color: var(--ink-2); min-height: 32px; }
.ln-pb nav button:hover { background: var(--line); color: var(--ink); }
.ln-pb nav button[aria-current="true"] { background: var(--surface-2); color: var(--ink); font-weight: 600; }
.ln-doc { max-width: 76ch; display: grid; gap: 10px; }
.ln-doc h1 { font: 600 22px/1.2 var(--display); margin: 0 0 4px; letter-spacing: -0.015em; }
.ln-doc h2 { font: 600 16px/1.3 var(--display); margin: 14px 0 0; }
.ln-doc h3 { font-size: 14px; margin: 8px 0 0; }
.ln-doc p, .ln-doc ul, .ln-doc ol { margin: 0; }
.ln-doc ul, .ln-doc ol { padding-left: 22px; display: grid; gap: 4px; }
.ln-doc li.task { list-style: none; margin-left: -22px; display: flex; gap: 8px; }
.ln-doc li.task::before { content: ""; width: 14px; height: 14px; border: 1.5px solid var(--ink-3); border-radius: 3px; flex: none; margin-top: 3px; }
.ln-doc code { font: 12.5px var(--mono); background: var(--surface-2); padding: 1px 5px; border-radius: 4px; }
.ln-doc .table { font-size: 13px; }
.ln-swatch { display: inline-block; width: 16px; height: 16px; border-radius: 4px; border: 1px solid var(--line-2); vertical-align: middle; }
.ln-test { display: grid; grid-template-columns: 130px 120px 1fr; gap: var(--s-3); align-items: baseline; padding: 10px 0; border-bottom: 1px solid var(--line); }
.ln-test:last-child { border-bottom: 0; }
@media (max-width: 1180px) { .ln-pb { grid-template-columns: 1fr; } .ln-pb nav { position: static; } .ln-test { grid-template-columns: 1fr; gap: 4px; } }
`));

  const load = (path) => C.api(path);
  const skel = (root, n = 4) => C.clear(root, h("div", { class: "stack", "aria-busy": "true", "aria-label": "Loading" },
    Array.from({ length: n }, (_, i) => h("div", { class: "skeleton", style: { height: i ? "54px" : "70px" } }))));
  const empty = (title, text, ...actions) => h("div", { class: "empty" }, h("h3", {}, title), h("p", {}, text), actions.length ? h("div", { class: "row" }, actions) : null);
  const section = (title, tools, ...kids) => h("section", { class: "section" }, h("header", {}, h("h2", {}, title), tools ? h("div", { class: "tools" }, tools) : null), ...kids);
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
  const cover = (path) => h("div", { class: "ln-cover", "aria-hidden": "true" }, path ? h("img", { src: C.media(path), alt: "", loading: "lazy" }) : C.icon("video_clip"));
  const ago = (at) => (at ? C.fmt.ago(at) : "never");

  // ---------- brief: the top of every Learn page ----------
  async function updateBrief(btn) {
    const r = await C.act(btn, () => C.api("/api/learn/update-brief", {}));
    if (!r) return;
    if (r.started && r.result?.waiting_for_ok?.includes("save_brief")) return C.toast("The AI wrote a new brief. Approve it on the Assistant page to keep it.");
    if (r.started) { C.toast("The AI answered. The brief below is its latest."); return C.refresh(); }
    C.sheet("The brief was not updated", (b, close) => b.append(h("p", { class: "muted" }, r.how),
      h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Not now"),
        h("button", { class: "btn primary", on: { click: () => { close(); C.go("connect"); } } }, "Open AI > Connect"))));
  }
  async function withBrief(ctx, render) {
    css();
    skel(ctx.root);
    const st = await load("/api/learn/state");
    const body = h("div", { class: "stack lg" });
    C.clear(ctx.root, body);
    await render(body, st);
  }

  // ---------- page: brief ----------
  C.page({ id: "brief", group: "learn", title: "Brief", icon: "document_text", order: 1, sub: "What the AI works from",
    async render(ctx) {
      css();
      skel(ctx.root);
      const st = await load("/api/learn/state"), t = st.training, b = t.brief || {};
      const btn = h("button", { class: "btn primary", on: { click: () => updateBrief(btn) } }, C.icon("arrow_sync"), "Update brief");
      ctx.bar.tools(btn);
      const learn = h("ul", { class: "list" });
      const drawLearn = (items) => C.clear(learn, ...items.slice().reverse().map((x) => h("li", {},
        h("div", { class: "grow" }, h("div", {}, x.text), h("div", { class: "hint" }, [x.platform ? SITES[x.platform] : "All platforms", x.evidence, ago(x.at)].filter(Boolean).join(" · "))),
        h("button", { class: "btn quiet icon", "aria-label": `Delete learning: ${x.text}`, on: { click: async (e) => {
          if (await C.act(e.currentTarget, () => C.tool("delete_learning", { id: x.id }), "Learning deleted") !== undefined) C.refresh(); } } }, C.icon("delete")))));
      drawLearn(t.learnings);
      const dis = st.disagreements || [];
      C.clear(ctx.root, h("div", { class: "stack lg" },
        section("Brief", null, b.text ? h("p", { class: "ln-brief-full" }, b.text) : empty("No brief yet",
          "The brief is the AI's own summary of what to make more and less of and which hook style is next on each platform. Press Update brief and the connected AI writes it from your ratings, rules and the numbers."),
          b.text ? h("p", { class: "hint" }, `Written ${ago(b.at)}. The AI rewrites it with save_brief; everything newer shows in get_performance.`) : null),
        dis.length ? section("Your ratings vs the numbers", null, h("ul", { class: "list" }, dis.map((d) => h("li", {}, C.icon("warning"),
          h("div", { class: "grow" }, h("b", {}, d.title || d.reel), h("div", { class: "muted" }, d.text)), h("span", { class: "badge warn" }, d.numbers))))) : null,
        section("What the AI learned", null, t.learnings.length ? learn : empty("Nothing learned yet",
          "When posts get their 24-hour numbers, the AI writes what it learned here, with the numbers behind it. Delete one when it turns out wrong.")),
        section("Next hook style per platform", null, Object.keys(st.next_hook_style || {}).length
          ? h("div", { class: "chips" }, Object.entries(st.next_hook_style).map(([s, v]) => h("span", { class: "badge" }, `${SITES[s] || s}: ${HOOKS[v] || v}`)))
          : h("p", { class: "muted" }, "No posts yet. Every platform starts the hook-style test with Outcome."))));
    } });

  // ---------- page: ratings ----------
  C.page({ id: "ratings", group: "library", title: "Ratings", icon: "star", order: 3, sub: "Rate posted reels 1-5",
    render: (ctx) => withBrief(ctx, async (body, st) => {
      const t = st.training, rated = st.reels.filter((r) => t.ratings[r.id]?.stars);
      const avg = rated.length ? rated.reduce((a, r) => a + t.ratings[r.id].stars, 0) / rated.length : 0;
      const loved = rated.filter((r) => t.ratings[r.id].stars >= 4).length;
      const dis = Object.fromEntries((st.disagreements || []).map((d) => [d.reel, d]));
      let tab = ctx.params.tab || (st.reels.length > rated.length ? "torate" : "ranking");
      const list = h("ul", { class: "list" });
      const timers = {};
      const save = (id, patch) => { clearTimeout(timers[id]); timers[id] = setTimeout(() => C.tool("record_votes", { ratings: { [id]: patch } }).catch((e) => C.toast(e.message, "bad")), 350); };
      const stars = (r) => {
        const cur = t.ratings[r.id]?.stars || 0;
        const fs = h("fieldset", { class: "ln-stars", role: "radiogroup" }, h("legend", {}, `Rating for ${r.title}`));
        const paint = (v) => fs.querySelectorAll("label").forEach((l, i) => l.classList.toggle("on", i < v));
        for (let i = 1; i <= 5; i++) {
          const id = `st-${r.id}-${i}`;
          fs.append(h("input", { type: "radio", name: `st-${r.id}`, id, value: i, checked: cur === i,
            on: { change: () => { t.ratings[r.id] = { ...(t.ratings[r.id] || {}), stars: i }; paint(i); save(r.id, { stars: i }); } } }),
          h("label", { for: id, title: `${i} star${i > 1 ? "s" : ""}`, on: { mouseenter: () => paint(i), mouseleave: () => paint(t.ratings[r.id]?.stars || 0) } },
            h("i", {}), h("span", { class: "sr" }, `${i} star${i > 1 ? "s" : ""}`)));
        }
        paint(cur);
        return fs;
      };
      const row = (r) => {
        const rt = t.ratings[r.id] || {};
        const note = h("input", { class: "input ln-note", value: rt.note || "", placeholder: "What made it good or bad?", "aria-label": `Note for ${r.title}`,
          on: { change: (e) => save(r.id, { stars: t.ratings[r.id]?.stars || 0, note: e.target.value }), keydown: (e) => e.key === "Enter" && e.target.blur() } });
        return h("li", { class: "ln-reel" }, cover(r.cover), h("div", { class: "grow" },
          h("div", { class: "row" }, h("b", { class: "ellipsis" }, r.title), r.score != null ? h("span", { class: "badge", title: "0-100 from the numbers" }, h("span", { class: "num" }, r.score), " score") : h("span", { class: "badge" }, "no numbers yet")),
          h("div", { class: "meta" }, r.hook_style ? h("span", { class: "badge" }, HOOKS[r.hook_style] || r.hook_style) : null, r.sites.map((s) => SITES[s] || s).join(", "),
            r.duration ? h("span", { class: "num" }, C.fmt.dur(r.duration)) : null, r.posted_at ? `posted ${ago(r.posted_at)}` : null),
          r.hook ? h("div", { class: "muted clamp" }, r.hook) : null,
          h("div", { class: "row" }, stars(r), note),
          dis[r.id] ? h("div", { class: "hint" }, C.icon("warning", "sm"), " ", dis[r.id].text) : null));
      };
      const draw = () => {
        let items = st.reels;
        if (tab === "torate") items = items.filter((r) => !t.ratings[r.id]?.stars);
        if (tab === "ranking") items = items.filter((r) => t.ratings[r.id]?.stars).sort((a, b) => t.ratings[b.id].stars - t.ratings[a.id].stars || (t.ratings[b.id].at || 0) - (t.ratings[a.id].at || 0));
        if (!st.reels.length) return C.clear(list, empty("No posted reels yet", "Reels show up here once they are posted. Rate each 1-5 and say why; the AI weighs your ratings next to the numbers.",
          h("button", { class: "btn", on: { click: () => ctx.go("library") } }, "Open the library")));
        if (!items.length) return C.clear(list, empty(tab === "torate" ? "All rated" : "Nothing rated yet", tab === "torate" ? "Every posted reel has your rating. New posts land here." : "Rate a reel in To rate and your ranking builds here."));
        C.clear(list, ...items.map(row));
      };
      draw();
      body.append(
        h("div", { class: "readouts" },
          h("div", { class: "readout" }, h("span", { class: "v" }, `${rated.length}/${st.reels.length}`), h("span", { class: "k" }, "Rated")),
          h("div", { class: "readout" }, h("span", { class: "v" }, rated.length ? avg.toFixed(1) : "–"), h("span", { class: "k" }, "Average stars")),
          h("div", { class: "readout" }, h("span", { class: "v" }, loved), h("span", { class: "k" }, "Loved (4-5 stars)")),
          h("div", { class: "readout" }, h("span", { class: "v" }, Object.keys(dis).length), h("span", { class: "k" }, "Disagree with the numbers"))),
        section("Reels", seg("Show", [["torate", "To rate"], ["ranking", "Your ranking"], ["all", "All"]], tab, (v) => { tab = v; draw(); }), list));
    }) });

  // ---------- page: hooks ----------
  C.page({ id: "hooks", group: "learn", title: "Hooks", icon: "flash", order: 4, sub: "Openings by hook style and the test per platform",
    render: (ctx) => withBrief(ctx, async (body) => {
      const d = await load("/api/learn/hooks");
      const fmt = (v, s = "") => (v == null ? "–" : v + s);
      const table = h("table", { class: "table" }, h("thead", {}, h("tr", {}, h("th", {}, "Style"), h("th", {}, "What it does"), h("th", { class: "n" }, "Reels"),
        h("th", { class: "n" }, "Avg rating"), h("th", { class: "n" }, "Openings liked"), h("th", { class: "n" }, "Not liked"), h("th", { class: "n" }, "Avg score"))),
        h("tbody", {}, d.styles.map((s) => h("tr", {}, h("td", {}, h("b", {}, s.name)), h("td", { class: "muted" }, s.desc), h("td", { class: "n" }, s.reels),
          h("td", { class: "n" }, fmt(s.avg_stars)), h("td", { class: "n" }, s.up), h("td", { class: "n" }, s.down), h("td", { class: "n" }, s.posts ? `${s.avg_score} (${s.posts})` : "–")))));
      const tests = Object.entries(d.tests);
      const testList = tests.length ? h("div", {}, tests.map(([site, t]) => h("div", { class: "ln-test" },
        h("b", {}, d.names[site] || site),
        h("span", {}, h("span", { class: "badge info" }, `Next: ${HOOKS[t.next]}`)),
        h("div", { class: "stack", style: { gap: "6px" } }, h("span", { class: "muted" }, `${t.running ? "Running" : "Done"}: ${t.why.replace(/^test (running|done): /, "")}.`),
          h("div", { class: "chips" }, t.ranking.map((r) => h("span", { class: "badge", title: `${r.posts} posts, ${r.scored} with numbers` },
            `${HOOKS[r.style]} ${r.avg == null ? "–" : r.avg}`, h("span", { class: "num hint" }, ` ×${r.scored}`)))))))) :
        empty("No posts yet", "Each platform runs its own test: the 8 hook styles in turn, never the same twice in a row, until each has 3 posts with numbers. Then the best one is used. First up everywhere: Outcome.");
      const ops = h("ul", { class: "list" });
      const vote = async (o, v, wrap) => {
        const next = o.vote === v ? "none" : v;
        try { await C.tool("record_votes", { openings: { [o.id]: next } }); o.vote = next === "none" ? null : next; paintThumbs(o, wrap); }
        catch (e) { C.toast(e.message, "bad"); }
      };
      const paintThumbs = (o, wrap) => C.clear(wrap,
        h("button", { class: "btn sm icon", "aria-pressed": String(o.vote === "up"), "aria-label": `Liked opening: ${o.hook}`, on: { click: () => vote(o, "up", wrap) } }, C.icon("thumb_like", "sm")),
        h("button", { class: "btn sm icon", "aria-pressed": String(o.vote === "down"), "aria-label": `Did not like opening: ${o.hook}`, on: { click: () => vote(o, "down", wrap) } }, C.icon("thumb_dislike", "sm")));
      d.openings.forEach((o) => { const w = h("span", { class: "ln-thumbs" }); paintThumbs(o, w);
        ops.append(h("li", {}, cover(o.cover), h("div", { class: "grow" }, h("b", { class: "clamp" }, o.hook), h("div", { class: "hint" }, [o.title, o.posted ? "posted" : "not posted"].filter(Boolean).join(" · "))),
          o.hook_style ? h("span", { class: "badge" }, HOOKS[o.hook_style] || o.hook_style) : h("span", { class: "badge warn" }, "no style"), w)); });
      body.append(section("By hook style", null, h("div", { style: { overflowX: "auto" } }, table)),
        section("The test per platform", null, testList),
        section("Openings", null, d.openings.length ? ops : empty("No openings yet", "Every reel with a hook shows here. Thumbs up or down on the opening alone, apart from the rest of the reel.")));
    }) });

  // ---------- page: topics ----------
  C.page({ id: "topics", group: "learn", title: "Topics", icon: "lightbulb", order: 3, sub: "What to make more of and less of",
    render: (ctx) => withBrief(ctx, async (body, st) => {
      const topics = st.training.topics;
      let dir = "more";
      const input = h("input", { class: "input", id: "ln-topic", placeholder: "GTA 6 hidden details", maxLength: 80, autofocus: true });
      const add = h("button", { class: "btn primary", type: "submit" }, C.icon("add"), "Add topic");
      const form = h("form", { class: "row", on: { submit: async (e) => { e.preventDefault();
        const text = input.value.trim(); if (text.length < 2) return C.toast("Write a topic first, like GTA 6 hidden details.", "bad");
        if (await C.act(add, () => C.tool("record_votes", { topics: [{ text, dir }] }), "Topic added") !== undefined) C.refresh(); } } },
        h("label", { class: "field", style: { flex: "1 1 280px" } }, h("span", {}, "Topic"), input),
        h("div", { class: "field" }, h("span", {}, "Make"), seg("Make more or less", [["more", "More of"], ["less", "Less of"]], dir, (v) => (dir = v))),
        h("div", { class: "field" }, h("span", { "aria-hidden": "true" }, " "), add));
      const col = (d, title) => {
        const items = topics.filter((x) => x.dir === d);
        return section(title, null, items.length ? h("ul", { class: "list" }, items.map((x) => h("li", {}, h("span", { class: "grow" }, x.text),
          h("button", { class: "btn quiet icon", "aria-label": `Remove topic ${x.text}`, on: { click: async (e) => {
            if (await C.act(e.currentTarget, () => C.tool("record_votes", { topics: [{ text: x.text, dir: "none" }] }), "Topic removed") !== undefined) C.refresh(); } } }, C.icon("delete")))))
          : h("p", { class: "muted" }, d === "more" ? "Nothing yet. Topics here get picked first when the AI plans reels." : "Nothing yet. Topics here are avoided."));
      };
      body.append(h("div", { class: "panel" }, form), h("div", { class: "cols-2" }, col("more", "More of"), col("less", "Less of")));
    }) });

  // ---------- page: rules ----------
  C.page({ id: "rules", group: "learn", title: "Rules", icon: "text_bullet_list_ltr", order: 2, sub: "Rules the AI follows, and your own words",
    render: (ctx) => withBrief(ctx, async (body, st) => {
      const t = st.training;
      let kind = "rule";
      const ta = h("textarea", { class: "textarea", id: "ln-rule", maxLength: 600, placeholder: "Open on a face or the action, never a menu screen.", style: { minHeight: "64px" } });
      const save = h("button", { class: "btn primary", type: "submit" }, "Save rule");
      const form = h("form", { class: "stack", on: { submit: async (e) => { e.preventDefault();
        const text = ta.value.trim(); if (text.length < 2) return C.toast("Write the rule first.", "bad");
        if (await C.act(save, () => C.tool("save_playbook_note", { text, kind }), "Saved") !== undefined) C.refresh(); } } },
        h("label", { class: "field" }, h("span", {}, "New rule"), ta),
        h("div", { class: "row" }, seg("Kind", [["rule", "Rule"], ["more", "More of"], ["less", "Less of"]], kind, (v) => { kind = v; save.textContent = v === "rule" ? "Save rule" : v === "more" ? "Save more of" : "Save less of"; }),
          h("span", { class: "hint" }, "Rule: always do this. More of / Less of: lean the work that way."), h("span", { style: { marginLeft: "auto" } }, save)));
      const KIND = { rule: "Rule", more: "More of", less: "Less of" };
      const rules = t.rules.slice().sort((a, b) => ["rule", "more", "less"].indexOf(a.kind) - ["rule", "more", "less"].indexOf(b.kind) || b.at - a.at);
      const list = rules.length ? h("ul", { class: "list" }, rules.map((r) => h("li", {}, h("span", { class: "badge" + (r.kind === "less" ? " warn" : r.kind === "more" ? " ok" : "") }, KIND[r.kind]),
        h("span", { class: "grow" }, r.text), h("span", { class: "hint" }, ago(r.at)),
        h("button", { class: "btn quiet icon", "aria-label": `Delete: ${r.text}`, on: { click: async (e) => {
          if (await C.act(e.currentTarget, () => C.tool("delete_playbook_note", { id: r.id }), "Deleted") !== undefined) C.refresh(); } } }, C.icon("delete")))))
        : empty("No rules yet", "Write the things the AI must always do or avoid. They bind every run and come before the playbook.");
      const fb = h("textarea", { class: "textarea", id: "ln-fb", maxLength: 2000, placeholder: "Say it the way you would say it to an editor: the music was too loud on the last three.", style: { minHeight: "64px" } });
      const fbBtn = h("button", { class: "btn", type: "submit" }, "Save my words");
      const fbForm = h("form", { class: "stack", on: { submit: async (e) => { e.preventDefault();
        const text = fb.value.trim(); if (text.length < 2) return C.toast("Write something first.", "bad");
        if (await C.act(fbBtn, () => C.tool("save_feedback", { text }), "Saved. The AI reads it next run.") !== undefined) C.refresh(); } } },
        h("label", { class: "field" }, h("span", {}, "Tell the AI"), fb, h("small", {}, "Kept word for word. The AI turns it into rules.")), h("div", { class: "row end" }, fbBtn));
      const words = t.feedback.slice(-20).reverse();
      body.append(h("div", { class: "panel" }, form), section("Rules, more of, less of", null, list),
        section("Your words", null, fbForm, words.length ? h("ul", { class: "list" }, words.map((x) => h("li", {},
          h("span", { class: "grow" }, `“${x.text}”`), h("span", { class: "hint" }, ago(x.at))))) : null));
    }) });

  // ---------- markdown for the playbook (built with nodes, never innerHTML) ----------
  const inline = (s) => {
    const out = [], rx = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;
    let last = 0, m;
    while ((m = rx.exec(s))) {
      if (m.index > last) out.push(s.slice(last, m.index));
      const t = m[0];
      out.push(t.startsWith("**") ? h("b", {}, t.slice(2, -2)) : t.startsWith("`") ? h("code", {}, t.slice(1, -1)) : h("em", {}, t.slice(1, -1)));
      last = m.index + t.length;
    }
    out.push(s.slice(last));
    return out;
  };
  function markdown(text) {
    const root = h("article", { class: "ln-doc" }), lines = text.replace(/\r/g, "").split("\n");
    let i = 0;
    while (i < lines.length) {
      const l = lines[i];
      if (!l.trim()) { i++; continue; }
      if (l.startsWith("```")) { const buf = []; i++; while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]); i++; root.append(h("pre", { class: "code" }, buf.join("\n"))); continue; }
      const hd = /^(#{1,3})\s+(.*)/.exec(l);
      if (hd) { root.append(h("h" + hd[1].length, {}, inline(hd[2]))); i++; continue; }
      if (l.startsWith("|")) {
        const rows = []; while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++]);
        const cells = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const body = rows.filter((r, k) => k !== 1 || !/^\|[\s:|-]+\|?$/.test(r.trim()));
        root.append(h("div", { style: { overflowX: "auto" } }, h("table", { class: "table" }, h("thead", {}, h("tr", {}, cells(body[0]).map((c) => h("th", {}, inline(c))))),
          h("tbody", {}, body.slice(1).map((r) => h("tr", {}, cells(r).map((c) => h("td", {}, inline(c)))))))));
        continue;
      }
      if (/^\s*([-*]|\d+\.)\s/.test(l)) {
        const ordered = /^\s*\d+\./.test(l), list = h(ordered ? "ol" : "ul", {});
        while (i < lines.length && /^\s*([-*]|\d+\.)\s/.test(lines[i])) {
          const item = lines[i++].replace(/^\s*([-*]|\d+\.)\s/, ""), task = /^\[[ x]\]\s/.exec(item);
          list.append(h("li", { class: task ? "task" : "" }, h("span", {}, inline(task ? item.slice(4) : item))));
        }
        root.append(list); continue;
      }
      const buf = []; while (i < lines.length && lines[i].trim() && !/^(#|\||```|\s*([-*]|\d+\.)\s)/.test(lines[i])) buf.push(lines[i++]);
      root.append(h("p", {}, inline(buf.join(" "))));
    }
    return root;
  }

  // ---------- page: playbook ----------
  function docSheet(doc) {
    C.sheet(doc ? "Edit your doc" : "Add your own doc", (b, close) => {
      const title = h("input", { class: "input", value: doc?.title || "", maxLength: 120, placeholder: "How I cut comparison reels", autofocus: true });
      const text = h("textarea", { class: "textarea", value: doc?.text || "", style: { minHeight: "260px" }, placeholder: "Write it in Markdown: # headings, - lists, **bold**." });
      const save = h("button", { class: "btn primary", type: "submit" }, "Save doc");
      b.append(h("form", { class: "stack", on: { submit: async (e) => { e.preventDefault();
        if (title.value.trim().length < 2 || text.value.trim().length < 2) return C.toast("Give the doc a title and some text.", "bad");
        if (await C.act(save, () => C.tool("save_playbook_note", { kind: "doc", title: title.value, text: text.value, id: doc?.id }), "Doc saved") !== undefined) { close(); C.refresh(); } } } },
        h("label", { class: "field" }, h("span", {}, "Title"), title), h("label", { class: "field" }, h("span", {}, "Text"), text),
        h("div", { class: "row end" }, h("button", { class: "btn", type: "button", on: { click: close } }, "Cancel"), save)));
    }, { wide: true });
  }
  C.page({ id: "playbook", group: "learn", title: "Playbook", icon: "book_open", order: 5, sub: "How the work is done: built-in docs and yours",
    render: (ctx) => withBrief(ctx, async (body) => {
      const { docs } = await load("/api/learn/playbook");
      ctx.bar.tools(h("button", { class: "btn primary", on: { click: () => docSheet() } }, C.icon("add"), "Add your doc"));
      let cur = docs.find((d) => d.id === ctx.params.doc) || docs[0];
      const nav = h("nav", { "aria-label": "Playbook docs" }), reader = h("div", {});
      const draw = () => {
        const btn = (d) => h("button", { "aria-current": String(d === cur), on: { click: () => { cur = d; draw(); reader.querySelector("h1")?.scrollIntoView({ block: "nearest" }); } } }, d.title);
        const mine = docs.filter((d) => d.mine);
        C.clear(nav, h("div", { class: "g" }, "Built in"), ...docs.filter((d) => !d.mine).map(btn), h("div", { class: "g" }, "Yours"),
          ...(mine.length ? mine.map(btn) : [h("p", { class: "hint", style: { padding: "0 10px" } }, "None yet. Add how you like things done.")]));
        if (!cur) return C.clear(reader, empty("No docs", "The built-in docs are missing from engine/playbook. Reinstall Cliprione, or add your own doc."));
        C.clear(reader, cur.mine ? h("div", { class: "row", style: { marginBottom: "8px" } }, h("span", { class: "badge" }, "Yours"),
          h("button", { class: "btn sm", on: { click: () => docSheet(cur) } }, C.icon("edit", "sm"), "Edit"),
          h("button", { class: "btn sm danger", on: { click: async (e) => { if (!(await C.confirm("Delete this doc?", `"${cur.title}" will be gone for good.`, "Delete doc", true))) return;
            if (await C.act(e.currentTarget, () => C.tool("delete_playbook_note", { id: cur.id }), "Doc deleted") !== undefined) C.refresh(); } } }, C.icon("delete", "sm"), "Delete")) : null,
          markdown(cur.text));
      };
      draw();
      body.append(h("div", { class: "ln-pb" }, nav, reader));
    }) });

  // ---------- page: references ----------
  C.page({ id: "references", group: "discover", title: "References", icon: "video_clip_multiple", order: 3, sub: "Videos to edit like, measured on this PC",
    render: (ctx) => withBrief(ctx, async (body) => {
      const d = await load("/api/learn/references");
      const canAdd = d.tools.add_reference_video;
      const add = async (btn, args) => { if (await C.act(btn, () => C.tool("add_reference_video", args), "Added and measured") !== undefined) C.refresh(); };
      const pick = h("button", { class: "btn primary", disabled: !canAdd, on: { click: async () => {
        if (!window.cliprione?.pickFile) return C.toast("Picking a file works in the Cliprione window. Paste a link instead.", "bad");
        const p = await window.cliprione.pickFile("video"); if (p) add(pick, { path: Array.isArray(p) ? p[0] : p.path || p });
      } } }, C.icon("folder_open"), "Add reference video");
      const folder = h("button", { class: "btn", disabled: !canAdd, on: { click: async () => {
        if (!window.cliprione?.pickFile) return C.toast("Picking a folder works in the Cliprione window.", "bad");
        const p = await window.cliprione.pickFile("folder"); if (!p) return;
        const r = await C.act(folder, () => C.tool("import_reference_folder", { path: p }));
        if (r) C.toast(r.started ? `Measuring ${r.videos} videos in the background${r.skipped ? `, ${r.skipped} already here` : ""}.` : r.note);
      } } }, C.icon("folder"), "Import a folder");
      ctx.bar.tools(folder, pick);
      const link = h("input", { class: "input", type: "url", placeholder: "https://www.youtube.com/shorts/...", "aria-label": "Reference video link", disabled: !canAdd });
      const linkBtn = h("button", { class: "btn", type: "submit", disabled: !canAdd }, C.icon("link", "sm"), "Add link");
      const linkForm = h("form", { class: "row", on: { submit: (e) => { e.preventDefault(); if (!/^https?:\/\//.test(link.value.trim())) return C.toast("Paste a full link that starts with https://", "bad"); add(linkBtn, { url: link.value.trim() }); } } },
        h("div", { style: { flex: "1 1 320px" } }, link), linkBtn);
      const r1 = (v, k, unit) => h("div", { class: "readout" }, h("span", { class: "v" }, v == null || v === "" ? "–" : v, unit ? h("span", { class: "hint" }, " " + unit) : null), h("span", { class: "k" }, k));
      const n = (x, dp = 1) => (x == null || isNaN(+x) ? null : String(+(+x).toFixed(dp)));
      const val = (x, k) => (x && typeof x === "object" ? x[k] : x); // Research stores {avg}, {lufs}, {bpm}
      const video = (v) => {
        const secs = +v.seconds || 0, span = +v.measured_seconds || secs;
        const cuts = (Array.isArray(v.cuts) ? v.cuts : []).map((c) => (Array.isArray(c) ? +c[0] : +(c?.at ?? c))).filter((c) => c > 0 && (!span || c < span));
        const cutCount = Array.isArray(v.cuts) ? cuts.length : +v.cuts || null;
        const colors = (v.colors || []).slice(0, 6).map((c) => (Array.isArray(c) ? `rgb(${c.join(",")})` : c?.hex || String(c)));
        const notes = h("textarea", { class: "textarea", value: v.notes || "", placeholder: "What to copy from it: the opening, the pace, the captions...", style: { minHeight: "56px" }, "aria-label": `Notes for ${v.title || "this video"}` });
        const saveN = h("button", { class: "btn sm", disabled: !d.tools.note_reference_video, on: { click: () => C.act(saveN, () => C.tool("note_reference_video", { id: v.id, note: notes.value, replace: true }), "Notes saved") } }, "Save notes");
        return h("section", { class: "section" }, h("header", {}, h("h2", { class: "ellipsis" }, v.title || v.path || v.id), h("span", { class: "hint num" }, secs ? C.fmt.dur(secs) : "")),
          h("div", { class: "readouts" }, r1(cutCount, "Cuts"), r1(n(v.cut_rate), "Cuts a minute"), r1(n(v.shot_avg ?? (cutCount && span ? span / (cutCount + 1) : null)), "Avg shot", "s"),
            r1(n(val(v.brightness, "avg"), 2), "Brightness"), r1(n(val(v.loudness, "lufs")), "Loudness", "LUFS"), r1(n(val(v.tempo, "bpm"), 0), "Tempo", "BPM"),
            h("div", { class: "readout" }, h("span", { class: "v" }, colors.length ? colors.map((c) => h("span", { class: "ln-swatch", title: c, style: { background: c, marginRight: "3px" } })) : "–"), h("span", { class: "k" }, "Colours"))),
          span ? C.timeline([], span, { marks: cuts.map((at) => ({ at, title: `cut at ${C.fmt.tc(at)}` })) }) : h("p", { class: "hint" }, "Still measuring, or the length is unknown."),
          h("div", { class: "stack", style: { gap: "6px" } }, notes, h("div", { class: "row end" }, saveN)));
      };
      const saved = (d.saved || []).map((r) => h("li", {}, C.icon("link", "sm"), h("div", { class: "grow" },
        h("div", { class: "ellipsis" }, r.url ? h("a", { href: r.url, on: { click: (e) => { e.preventDefault(); window.cliprione?.openExternal?.(r.url); } } }, r.title || r.url) : r.title || "Reference"),
        h("div", { class: "hint" }, [r.creator, SITES[r.site] || r.site, r.note].filter(Boolean).join(" · ")))));
      body.append(...[
        !canAdd ? h("div", { class: "notice warn" }, C.icon("warning"), h("div", {}, h("b", {}, "Measuring is not available. "), "The Research feature that measures reference videos did not load. Help shows what broke.")) : null,
        section("Add a video to edit like", null, h("p", { class: "muted" }, "Pick a file or paste a link. Cliprione measures the cuts, shot lengths, brightness, colours, loudness and tempo here on this PC; the video is never posted."), linkForm),
        ...(d.videos.length ? d.videos.map(video) : [section("Reference videos", null, empty("No reference videos yet", "Add a reel whose edit you want to copy. Its numbers show here and the AI uses them when it cuts yours."))]),
        section("Saved from sessions", null, saved.length ? h("ul", { class: "list" }, saved) : h("p", { class: "muted" }, "Posts the AI saves while browsing show here."))].filter(Boolean));
    }) });
})();
