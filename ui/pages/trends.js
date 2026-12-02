// Research pages: Trends (viral Shorts per niche) and Next run (note and queue for the next autopilot run, auto clips).
(() => {
  const { h, fmt } = C;
  const open = (url) => (window.cliprione ? window.cliprione.openExternal(url) : window.open(url, "_blank"));
  const css = () => document.getElementById("css-research") || document.head.append(h("style", { id: "css-research" }, `
    .tr-thumb { width: 36px; aspect-ratio: 9/16; object-fit: cover; border-radius: 6px; background: var(--surface-3); display: block; }
    .tr-t { font-weight: 600; }
    .tr-act { display: flex; gap: 6px; justify-content: flex-end; flex-wrap: wrap; }
    .tr-form { display: grid; grid-template-columns: 2fr 1fr 1fr auto; gap: 12px; align-items: end; }
    @media (max-width: 1180px) { .tr-form { grid-template-columns: 1fr 1fr; } }`));
  const empty = (title, text, ...kids) => h("div", { class: "empty" }, h("h3", {}, title), h("p", {}, text), ...kids);
  const field = (label, control, hint) => h("label", { class: "field" }, h("span", {}, label), control, hint && h("small", {}, hint));
  let niche = null;

  C.page({ id: "trends", group: "discover", title: "Trends", icon: "data_trending", order: 1, sub: "Today's fastest Shorts per niche",
    async render(ctx) {
      css();
      const refresh = h("button", { class: "btn primary", on: { click: (e) => C.act(e.currentTarget, () => C.api("/api/research/refresh", {}), "Research started").then(draw) } }, C.icon("arrow_sync"), "Refresh trends");
      ctx.bar.tools(refresh);
      ctx.root.append(h("div", { class: "stack" }, h("div", { class: "skeleton", style: { height: "220px" } })));
      let d, key = "";
      async function draw() {
        try { d = await C.api("/api/research/trends"); } catch (e) { return C.clear(ctx.root, h("div", { class: "notice bad" }, C.icon("error_circle"), h("div", {}, "Trends could not load: " + e.message))); }
        const k = JSON.stringify([d.trends.last, d.busy, d.niches, d.custom, niche]);
        if (k === key) return; key = k;
        const tr = d.trends, names = Object.keys(tr.niches || {});
        if (!names.includes(niche)) niche = names[0] || null;
        refresh.disabled = !!d.busy;
        ctx.bar.sub(d.busy ? "Researching today's Shorts…" : tr.last ? `Updated ${fmt.ago(tr.last)} · ${names.length} niches · runs every 3 h` : "Research runs when the app opens and every 3 hours");
        const vids = (tr.niches[niche] || []).map((id) => ({ id, ...tr.videos[id] })).filter((v) => v.title);
        const chips = h("div", { class: "chips", role: "tablist", "aria-label": "Niches" }, names.map((n) =>
          h("button", { class: "chip", role: "tab", "aria-selected": String(n === niche), on: { click: () => ((niche = n), draw()) } }, n)),
          h("button", { class: "btn quiet sm", on: { click: editNiches } }, "Edit niches"));
        const list = !vids.length ? (d.busy ? h("div", { class: "stack" }, [1, 2, 3].map(() => h("div", { class: "skeleton", style: { height: "56px" } })))
          : empty("No research yet", d.error ? `The last run failed: ${d.error}` : "Refresh trends to see today's most viewed Shorts in your niches."))
          : h("table", { class: "table" }, h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Video"), h("th", {}, "Growth"), h("th", { class: "n" }, "Views"), h("th", { class: "n" }, "Per hour"), h("th", {}, ""))),
            h("tbody", {}, vids.map((v) => row(v))));
        C.clear(ctx.root, h("div", { class: "stack lg" },
          h("section", { class: "section" }, chips),
          vids.length ? h("section", { class: "section cols-2" },
            h("div", { class: "stack" }, h("h2", {}, "Fastest per hour"), C.chart.bars(vids.slice(0, 8).map((v, i) => ({ label: v.title, value: v.vph || 0, hi: i === 0 })))),
            h("div", { class: "stack" }, h("h2", {}, `${niche} views over runs`), C.chart.line([{ name: niche, points: tr.totals[niche] || [] }], { height: 180 }))) : null,
          h("section", { class: "section" }, h("header", {}, h("h2", {}, niche ? `${niche}: top Shorts` : "Top Shorts")), list),
          campaignForm()));
      }
      function row(v) {
        const tags = h("div", { class: "row" }, v.reusable ? h("span", { class: "badge ok" }, "Reuse allowed") : null, v.twitch ? h("span", { class: "badge" }, "Stream: " + v.twitch) : null);
        const known = d.accounts.some((a) => a.streamers.map((s) => s.toLowerCase()).includes(v.twitch));
        return h("tr", {},
          h("td", {}, h("img", { class: "tr-thumb", src: `https://i.ytimg.com/vi/${v.id}/mqdefault.jpg`, alt: "", loading: "lazy" })),
          h("td", {}, h("div", { class: "tr-t clamp" }, v.title), h("div", { class: "hint" }, [v.channel, v.subs ? fmt.n(v.subs) + " subscribers" : "", v.ts ? fmt.ago(v.ts) : ""].filter(Boolean).join(" · ")), tags),
          h("td", {}, C.chart.spark((v.history || []).map((p) => p[1]))),
          h("td", { class: "n" }, fmt.n(v.views)), h("td", { class: "n" }, fmt.n(v.vph)),
          h("td", {}, h("div", { class: "tr-act" },
            v.twitch && !known ? h("button", { class: "btn sm", on: { click: (e) => clipStreamer(e.currentTarget, v.twitch) } }, "Clip this streamer") : null,
            h("button", { class: "btn sm", disabled: !v.reusable, title: v.reusable ? "Reuse allowed by its maker (Creative Commons)" : "Its maker has not allowed reuse", on: { click: () => makeReel(v) } }, "Make reel"),
            h("button", { class: "btn sm quiet", "aria-label": "Open on YouTube", on: { click: () => open(v.url) } }, C.icon("open"), "Open"))));
      }
      async function clipStreamer(btn, s) {
        let acc = d.accounts.length === 1 ? d.accounts[0].id : null;
        if (!d.accounts.length) return C.toast("Add an account on the Accounts page first, then clip this streamer.", "bad");
        if (!acc) return C.sheet(`Clip ${s} for`, (b, close) => b.append(h("div", { class: "list" }, d.accounts.map((a) =>
          h("button", { class: "btn", on: { click: (e) => C.act(e.currentTarget, () => C.api("/api/research/clip-streamer", { streamer: s, account: a.id }), `${s} added`).then(() => (close(), (key = ""), draw())) } }, a.handle || a.id)))));
        await C.act(btn, () => C.api("/api/research/clip-streamer", { streamer: s, account: acc }), `${s} added to your clip streamers`);
        key = ""; draw();
      }
      function makeReel(v) {
        C.sheet("Make reel", (b, close) => {
          const hook = h("input", { class: "input", placeholder: "Leave empty to use the title", maxLength: 120 });
          b.append(h("p", { class: "muted" }, `${v.title} by ${v.channel}. Creative Commons: up to 59 s, your hook on it, ${v.channel} credited in the caption.`),
            field("Hook", hook), h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"),
              h("button", { class: "btn primary", on: { click: (e) => C.act(e.currentTarget, () => C.tool("repost_video", { id: v.id, hook: hook.value.trim() || undefined }), "Making the reel; it shows in Library when ready").then((r) => r && close()) } }, "Make reel")));
        });
      }
      function editNiches() {
        C.sheet("Niches", (b, close) => {
          const on = new Set(d.niches);
          const custom = h("input", { class: "input", value: d.custom.join(", "), placeholder: "minecraft parkour, gta rp" });
          b.append(h("div", { class: "chips" }, d.builtin.map((n) => h("button", { class: "chip", "aria-pressed": String(on.has(n)),
            on: { click: (e) => { on.has(n) ? on.delete(n) : on.add(n); e.currentTarget.setAttribute("aria-pressed", String(on.has(n))); } } }, n))),
            field("Your own", custom, "Search words, separated by commas"),
            h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"),
              h("button", { class: "btn primary", on: { click: (e) => C.act(e.currentTarget, () => C.api("/api/research/niches", { niches: [...on], custom: custom.value.split(",").map((s) => s.trim()).filter(Boolean) }), "Niches saved; they show after the next research").then((r) => r && (close(), (key = ""), draw())) } }, "Save niches")));
        });
      }
      function campaignForm() {
        const url = h("input", { class: "input", placeholder: "https://www.youtube.com/shorts/…", type: "url" });
        const name = h("input", { class: "input", list: "camp-names", placeholder: "Campaign" });
        const tags = h("input", { class: "input", placeholder: "#tag1 #tag2" });
        name.addEventListener("change", () => { const c = d.campaigns.find((x) => x.name === name.value); if (c && !tags.value) tags.value = c.tags.map((t) => "#" + t).join(" "); });
        const go = h("button", { class: "btn", on: { click: async () => {
          const r = await C.act(go, () => C.api("/api/research/campaign-video", { url: url.value.trim(), name: name.value.trim(), tags: tags.value }), "Making the campaign reel");
          if (r) { url.value = ""; }
        } } }, "Make campaign reel");
        return h("section", { class: "section" }, h("header", {}, h("h2", {}, "Campaign video")),
          h("p", { class: "muted" }, "A video a campaign pays you to post: cut to 59 s with your hook, marked #ad, its maker credited."),
          h("datalist", { id: "camp-names" }, d.campaigns.map((c) => h("option", { value: c.name }))),
          h("div", { class: "tr-form" }, field("Video link", url), field("Campaign", name), field("Required tags", tags), go));
      }
      await draw();
      ctx.every(4000, draw);
    } });

  C.page({ id: "next-run", group: "autopilot", title: "Next run", icon: "calendar_arrow_right", order: 2, sub: "What the next autopilot run starts from",
    async render(ctx) {
      css();
      let d;
      const load = async () => (d = await C.api("/api/research/next-run"));
      await load();
      const note = h("textarea", { class: "textarea", id: "nr-note", placeholder: "Make two clip reels of today's Kai stream, then reply to comments on yesterday's post." }, d.next_run.note);
      const save = () => C.tool("set_next_run", { note: note.value });
      const runNow = h("button", { class: "btn primary", on: { click: () => C.act(runNow, async () => {
        await save();
        if (!d.autopilot) throw new Error("Saved. Autopilot is not set up yet: connect an AI app on the Autopilot page to run it.");
        return C.tool("run_autopilot_now", {});
      }, "Saved; the run is starting") } }, "Save and run now");
      ctx.bar.tools(runNow);
      const body = h("div", { class: "stack lg" });
      ctx.root.append(body);
      const set = (args, msg) => C.tool("set_next_run", args).then(async () => { msg && C.toast(msg); await load(); draw(); }).catch((e) => C.toast(e.message, "bad"));
      const lst = (items, kind, text) => !items.length ? null : h("ul", { class: "list" }, items.map((x, i) => h("li", {}, h("div", { class: "grow" }, text(x)),
        kind !== "used" ? h("button", { class: "btn sm quiet", on: { click: () => set({ use: { list: kind, index: i } }, "Moved to used") } }, "Mark used") : null,
        h("button", { class: "btn sm quiet danger", "aria-label": "Remove", on: { click: () => set({ remove: { list: kind, index: i } }) } }, C.icon("delete")))));
      function clipForm() {
        const url = h("input", { class: "input", type: "url", placeholder: "https://www.youtube.com/watch?v=…" });
        let mode = "replayed";
        const start = h("input", { class: "input num", placeholder: "1:23", "aria-label": "Start" });
        const secs = h("input", { class: "input num", type: "number", min: 5, max: 180, value: 30, "aria-label": "Seconds" });
        const cnote = h("input", { class: "input", placeholder: "What to make of it" });
        const startF = field("Start", start, "m:ss or seconds"); startF.hidden = true;
        const seg = h("div", { class: "seg", role: "tablist", "aria-label": "Which part" }, [["replayed", "Most replayed part"], ["time", "A time I pick"]].map(([v, l]) =>
          h("button", { role: "tab", "aria-selected": String(v === mode), on: { click: (e) => { mode = v; seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", String(b === e.currentTarget))); startF.hidden = v !== "time"; } } }, l)));
        const add = h("button", { class: "btn", on: { click: () => C.act(add, () => C.tool("set_next_run", { add_clips: [{ url: url.value.trim(), mode, start: start.value.trim() || 0, seconds: secs.value, note: cnote.value }] }), "Added to the next run").then(async (r) => { if (r) { url.value = cnote.value = start.value = ""; await load(); draw(); } }) } }, "Add to next run");
        return h("div", { class: "stack" }, h("div", { class: "row" }, seg), h("div", { class: "row", style: { alignItems: "end" } },
          h("div", { style: { flex: "2 1 300px" } }, field("YouTube link", url)), startF, field("Seconds", secs), h("div", { style: { flex: "1 1 200px" } }, field("Note", cnote)), add));
      }
      function autoClips() {
        const st = d.settings;
        const sw = (k, label) => h("label", { class: "switch" }, h("input", { type: "checkbox", checked: st[k], on: { change: (e) => C.act(null, () => C.api("/api/research/settings", { [k]: e.target.checked }), "Saved") } }), h("span", {}), label);
        const per = h("input", { class: "input num", type: "number", min: 1, max: 10, value: st.clips_per_day, "aria-label": "Clip reels a day per account",
          on: { change: (e) => C.act(null, () => C.api("/api/research/settings", { clips_per_day: e.target.value }), "Saved") } });
        const withS = d.accounts.filter((a) => a.streamers.length);
        return h("section", { class: "section" }, h("header", {}, h("h2", {}, "Auto clips")),
          h("p", { class: "muted" }, "Without the AI: every day Cliprione makes clip reels from each account's streamers' most viewed clips, skipping used ones and repeats of the same moment."),
          h("div", { class: "row" }, sw("auto_clips", "Make clip reels by myself"), h("span", { class: "hint" }, "·"), per, h("span", { class: "muted" }, "a day per account"), h("span", { class: "hint" }, "·"), sw("auto_shorts", "Upload them as YouTube Shorts")),
          withS.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, h("th", {}, "Account"), h("th", {}, "Streamers"), h("th", { class: "n" }, "Made today"))),
            h("tbody", {}, withS.map((a) => h("tr", {}, h("td", {}, a.handle || a.id), h("td", {}, a.streamers.join(", ")), h("td", { class: "n" }, `${a.made_today} / ${st.clips_per_day}`)))))
            : h("p", { class: "hint" }, "No account has streamers yet: add them on the Accounts page, or use Clip this streamer on Trends."));
      }
      const itemText = (x) => typeof x === "string" ? x : x.text || x.title || x.hook || x.url || JSON.stringify(x);
      function draw() {
        const n = d.next_run;
        C.clear(body,
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Note for the next run"), h("div", { class: "tools" }, h("button", { class: "btn", on: { click: (e) => C.act(e.currentTarget, save, "Note saved") } }, "Save"))),
            field("What the AI should do first", note, d.autopilot ? "The next autopilot run reads this before anything else." : "Autopilot is not set up yet; the note waits for the first run.")),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Clip a YouTube video")), clipForm(),
            lst(n.clips, "clips", (c) => h("div", {}, h("div", { class: "ellipsis" }, c.url), h("div", { class: "hint" }, (c.mode === "time" ? `From ${fmt.dur(c.start)}` : "Most replayed part") + ` · ${c.seconds} s` + (c.note ? ` · ${c.note}` : "")))) || h("p", { class: "hint" }, "Nothing queued. Add a link and the next run clips it.")),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Ideas")), lst(n.ideas, "ideas", itemText) || empty("No ideas yet", "Ideas the AI proposes for your reels land here.")),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Used")), lst(n.used, "used", (x) => h("div", {}, itemText(x), h("span", { class: "hint" }, x.at ? " · " + fmt.ago(x.at) : ""))) || h("p", { class: "hint" }, "Clips and ideas the runs used show here.")),
          autoClips());
      }
      draw();
    } });
})();
