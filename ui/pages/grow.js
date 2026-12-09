// Grow pages: accounts, warm-up, inbox, results, sessions. Data from /api/grow/*; actions through the same routes or tools.
(() => {
  const h = C.h;
  const KINDS = ["minutes", "likes", "saves", "follows", "comments", "messages", "posts", "unfollows", "reposts"];
  const STATUS = { warming: "Warming", active: "Active", paused: "Paused", watch: "Watch only" };
  const css = `
  .acc-card { display: grid; gap: var(--s-3); }
  .acc-card header { display: flex; align-items: baseline; gap: var(--s-3); flex-wrap: wrap; }
  .acc-card h3 { font: 600 16px var(--display); margin: 0; }
  .acc-grid { display: grid; gap: var(--s-4); grid-template-columns: 1fr; }
  .setup-ticks { display: flex; gap: 6px; flex-wrap: wrap; }
  .tick { white-space: nowrap; font-size: 12px; color: var(--ink-3); } .tick.done { color: var(--ok); }
  .meter-row .soft { color: var(--warn); font-size: 12px; }
  .lim-grid { display: grid; grid-template-columns: 100px repeat(9, minmax(0, 1fr)); gap: 4px; align-items: center; font-size: 12px; }
  .lim-grid .input { min-height: 28px; padding: 2px 6px; font-family: var(--mono); }
  .plat-row { display: grid; grid-template-columns: 110px 1fr 1fr; gap: var(--s-2); align-items: center; }
  @media (max-width: 1100px) { .acc-grid { grid-template-columns: 1fr; } }`;
  const style = () => document.getElementById("css-grow") || document.head.append(h("style", { id: "css-grow" }, css));
  const empty = (title, text, btn) => h("div", { class: "empty" }, h("h3", {}, title), h("p", {}, text), btn || null);
  const signed = (v) => v === true ? h("span", { class: "badge ok" }, h("span", { class: "dot ok" }), "Signed in")
    : v === false ? h("span", { class: "badge bad" }, h("span", { class: "dot bad" }), "Signed out") : h("span", { class: "badge" }, "Not checked");
  const field = (label, input, hint) => h("label", { class: "field" }, h("span", {}, label), input, hint ? h("small", {}, hint) : null);
  const input = (v, attrs = {}) => h("input", { class: "input", value: v ?? "", ...attrs });
  const skeleton = (root) => C.clear(root, h("div", { class: "stack" }, [1, 2, 3].map(() => h("div", { class: "skeleton", style: { height: "56px" } }))));
  const sel = (opts, v, label) => h("select", { class: "select", "aria-label": label }, opts.map(([k, t]) => h("option", { value: k, selected: k === v }, t)));
  const load = async (root, url, draw) => { skeleton(root); try { draw(await C.api(url)); } catch (e) { C.clear(root, h("div", { class: "notice bad" }, C.icon("error_circle"), h("div", {}, e.message))); } };

  // ---------- accounts ----------
  function editSheet(acc, d, done) {
    acc = acc || { status: "warming", started: new Date().toISOString().slice(0, 10), platforms: {}, limits: {}, styles: [], streamers: [], clip_range: "day" };
    C.sheet(acc.id ? `Edit @${acc.handle}` : "New account", (b, close) => {
      const f = {
        handle: input(acc.handle, { "aria-label": "Handle", placeholder: "clipsdaily" }), status: sel(Object.entries(STATUS), acc.status, "Status"),
        started: input(acc.started, { type: "date" }), niche: input(acc.niche, { placeholder: "stream clips, gaming" }),
        styles: input((acc.styles || []).join(", ")), streamers: input((acc.streamers || []).join(", "), { placeholder: "twitch or kick logins" }),
        clip_range: sel([["day", "Today's clips"], ["week", "This week's clips"]], acc.clip_range, "Clip range"),
        browser_profile: input(acc.browser_profile, { placeholder: "defaults to the handle" }),
        proxy: sel([["", "Workspace default"], ...d.proxies.map((p) => [p.id, p.name])], acc.proxy, "Proxy"),
      };
      const plats = d.sites.map((s) => {
        const p = acc.platforms?.[s.id] || {};
        const on = h("input", { type: "checkbox", checked: !!p.on, "aria-label": `${s.name} on` });
        const hd = input(p.handle, { placeholder: "handle there (if different)", "aria-label": `${s.name} handle` });
        const extra = s.id === "youtube" ? input(p.channel, { placeholder: "channel id UC…", "aria-label": "YouTube channel" })
          : s.id === "pinterest" ? input(p.board, { placeholder: "default board", "aria-label": "Pinterest board" }) : h("span");
        return { s, on, hd, extra, row: h("div", { class: "plat-row" }, h("label", { class: "switch" }, on, h("span"), s.name), hd, extra) };
      });
      const lim = {};
      const limGrid = h("div", { class: "lim-grid" }, h("span"), KINDS.map((k) => h("span", { class: "hint" }, k)),
        d.sites.map((s) => [h("span", {}, s.name), KINDS.map((k) => (lim[s.id + k] = input(acc.limits?.[s.id]?.[k], { class: "input", inputmode: "numeric", placeholder: String(d.recommended[s.id][k].soft), "aria-label": `${s.name} ${k} a day` })))]));
      b.append(
        h("div", { class: "cols-2" }, field("Handle", f.handle), field("Status", f.status), field("Warm-up started", f.started), field("Niche", f.niche),
          field("Styles", f.styles, "style ids, comma separated"), field("Streamers", f.streamers), field("Clips from", f.clip_range),
          field("Browser profile", f.browser_profile, "its own Chrome window; sign in there once"), field("Proxy", f.proxy)),
        h("div", { class: "stack" }, h("h3", {}, "Platforms"), plats.map((p) => p.row)),
        h("details", {}, h("summary", {}, "Limits a day (empty = recommended for an active account, scaled down while warming)"), limGrid),
        h("div", { class: "row end" },
          acc.id ? h("button", { class: "btn danger", style: { marginRight: "auto" }, on: { click: async () => {
            if (await C.confirm(`Remove @${acc.handle}?`, "The account leaves Cliprione. Its posts and numbers stay in the log; its Chrome profile stays on disk.", "Remove", true))
              C.act(null, () => C.api(`/api/grow/accounts/${acc.id}/delete`, {}), "Account removed").then(() => (close(), done()));
          } } }, "Remove account") : null,
          acc.id && acc.platforms?.youtube?.channel ? h("button", { class: "btn quiet", on: { click: (e) => C.act(e.currentTarget, () => C.api(`/api/grow/accounts/${acc.id}/forget-channel`, {}), "Channel forgotten").then(() => (close(), done())) } }, "Forget YouTube channel") : null,
          h("button", { class: "btn", on: { click: close } }, "Cancel"),
          h("button", { class: "btn primary", on: { click: (e) => {
            const body = { id: acc.id, handle: f.handle.value, status: f.status.value, started: f.started.value, niche: f.niche.value, styles: f.styles.value,
              streamers: f.streamers.value, clip_range: f.clip_range.value, browser_profile: f.browser_profile.value, proxy: f.proxy.value, platforms: {}, limits: {} };
            for (const p of plats) body.platforms[p.s.id] = { on: p.on.checked, handle: p.hd.value, ...(p.s.id === "youtube" ? { channel: p.extra.value } : p.s.id === "pinterest" ? { board: p.extra.value } : {}) };
            for (const s of d.sites) body.limits[s.id] = Object.fromEntries(KINDS.map((k) => [k, lim[s.id + k].value]));
            C.act(e.currentTarget, () => C.api("/api/grow/accounts", body), "Account saved").then((r) => r && (close(), done()));
          } } }, "Save account")));
    }, { wide: true });
  }

  C.page({ id: "accounts", group: "accounts", title: "Accounts", icon: "people", order: 1, sub: "Where you post, their own Chrome windows, and what waits for you",
    async render(ctx) {
      style();
      let data;
      const draw = (d) => {
        data = d;
        ctx.bar.tools(h("button", { class: "btn primary", on: { click: () => editSheet(null, d, refresh) } }, C.icon("person_add"), "New account"));
        const appr = d.approvals.length ? h("section", { class: "section" }, h("header", {}, h("h2", {}, "Waiting for you"), h("span", { class: "badge warn" }, d.approvals.length)),
          h("ul", { class: "list" }, d.approvals.map((a) => h("li", {}, h("span", { class: "badge info" }, a.kind),
            h("div", { class: "grow" }, h("div", {}, `@${a.handle} on ${a.site}`, h("span", { class: "hint" }, " · " + C.fmt.ago(a.created))),
              a.text ? h("div", { class: "muted clamp" }, a.text) : null),
            h("button", { class: "btn sm", on: { click: (e) => C.act(e.currentTarget, () => C.api(`/api/grow/approvals/${a.id}`, { approve: true }), "Approved").then(refresh) } }, C.icon("checkmark"), "Approve"),
            h("button", { class: "btn sm quiet", on: { click: (e) => C.act(e.currentTarget, () => C.api(`/api/grow/approvals/${a.id}`, { approve: false }), "Declined").then(refresh) } }, "Decline"))))) : null;
        const ask = h("input", { type: "checkbox", checked: d.settings.ask_before_posting, on: { change: (e) => C.act(null, () => C.api("/api/grow/settings", { ask_before_posting: e.target.checked }), "Saved") } });
        const per = input(d.settings.per_thread, { type: "number", min: 1, max: 20, class: "input num", "aria-label": "Replies per thread", on: { change: (e) => C.act(null, () => C.api("/api/grow/settings", { per_thread: e.target.value }), "Saved") } });
        const rules = h("section", { class: "section" }, h("header", {}, h("h2", {}, "Posting rules")),
          h("div", { class: "row", style: { gap: "24px" } }, h("label", { class: "switch" }, ask, h("span"), "Ask before the AI posts, comments, messages, unfollows or reposts"),
            h("label", { class: "row" }, "Replies per thread", per)),
          h("p", { class: "hint" }, "Deletes, blocks, reports and settings changes always ask."));
        const cards = d.accounts.length ? h("div", { class: "acc-grid" }, d.accounts.map((a) => h("div", { class: "panel acc-card" },
          h("header", {}, h("h3", {}, "@" + a.handle), h("span", { class: "badge " + (a.status === "paused" ? "warn" : a.status === "active" ? "ok" : "") }, STATUS[a.status]),
            a.status === "warming" ? h("span", { class: "hint" }, `day ${a.day} · ${a.phase_label}`) : null,
            h("button", { class: "btn sm quiet", style: { marginLeft: "auto" }, on: { click: () => editSheet(a, data, refresh) } }, C.icon("edit"), "Edit")),
          h("div", { class: "hint" }, [a.niche, `profile ${a.browser_profile}`, a.proxy ? "proxy " + a.proxy : null, `${a.sessions_week} sessions this week`].filter(Boolean).join(" · ")),
          a.sites.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Platform", "Sign-in", "Posts today", "Followers", "Setup", ""].map((t, i) => h("th", { class: i === 2 || i === 3 ? "n" : "" }, t)))),
            h("tbody", {}, a.sites.map((s) => h("tr", {}, h("td", {}, s.name, h("div", { class: "hint" }, "@" + s.handle)), h("td", {}, signed(s.signed_in)),
              h("td", { class: "n" }, `${s.posts_today}/${s.posts_limit}`), h("td", { class: "n" }, s.followers == null ? "–" : C.fmt.n(s.followers)),
              h("td", {}, h("div", { class: "setup-ticks" }, Object.entries(s.setup).map(([k, v]) => h("span", { class: "tick" + (v ? " done" : "") }, (v ? "✓ " : "○ ") + k.replace("_", " "))))),
              h("td", {}, h("button", { class: "btn sm", title: "Opens it in the account's Chrome window and reads the page; nothing is clicked", on: { click: (e) => C.act(e.currentTarget, () => C.api(`/api/grow/accounts/${a.id}/check`, { site: s.site })).then(refresh) } }, "Check sign-in"))))))
            : h("p", { class: "muted" }, "No platforms on. Edit the account to switch them on.")))) :
          empty("No accounts yet", "Add the account you post from. Cliprione gives it its own Chrome window, where you sign in to each platform once.",
            h("button", { class: "btn", on: { click: () => editSheet(null, d, refresh) } }, "Add account"));
        C.clear(ctx.root, h("div", { class: "stack lg" }, appr, rules, h("section", { class: "section" }, h("header", {}, h("h2", {}, "Accounts")), cards)));
      };
      const refresh = () => load(ctx.root, "/api/grow/accounts", draw);
      await refresh();
      ctx.on((e) => e && e.kind === "approval" && refresh());
    } });

  // ---------- warm-up ----------
  C.page({ id: "warmup", group: "accounts", title: "Warm-up", icon: "shield_checkmark", order: 2, sub: "Today's ceilings per account and platform",
    async render(ctx) {
      style();
      let pick = ctx.params.key;
      const draw = (d) => {
        if (!d.plans.length) {
          ctx.bar.tools();
          return C.clear(ctx.root, empty("Nothing to warm up", "Add an account and switch a platform on; its warm-up plan shows here.", h("button", { class: "btn", on: { click: () => C.go("accounts") } }, "Go to Accounts")));
        }
        const key = (p) => p.account + ":" + p.site;
        const p = d.plans.find((x) => key(x) === pick) || d.plans[0];
        pick = key(p);
        const chooser = sel(d.plans.map((x) => [key(x), `@${x.handle} · ${x.name}`]), pick, "Account and platform");
        chooser.addEventListener("change", () => ((pick = chooser.value), draw(d)));
        ctx.bar.tools(chooser,
          h("button", { class: "btn", on: { click: () => navigator.clipboard.writeText(p.prompt).then(() => C.toast("Warm-up prompt copied")) } }, C.icon("copy"), "Copy warm-up prompt"),
          h("button", { class: "btn primary", on: { click: (e) => C.act(e.currentTarget, () => C.tool("browser_open", { site: p.site, handle: p.account }), `${p.name} opened in its Chrome window`) } }, C.icon("open"), `Open ${p.name}`));
        C.clear(ctx.root, h("div", { class: "stack lg" },
          h("div", { class: "readouts" }, [["Phase", p.phase_label], ["Day", p.day], ["Minutes", `${Math.round(p.minutes.used)} / ${p.minutes.budget}`], ["Sign-in", p.signed_in === true ? "signed in" : p.signed_in === false ? "signed out" : "not checked"]]
            .map(([k, v]) => h("div", { class: "readout" }, h("span", { class: "v", style: typeof v === "string" && v.length > 12 ? { fontSize: "15px" } : null }, v), h("span", { class: "k" }, k)))),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Today's ceilings"), h("span", { class: "hint" }, "the user's numbers win; above the soft cap the AI is warned")),
            h("div", { class: "stack", style: { gap: "10px", maxWidth: "720px" } }, p.ceilings.map((c) => h("div", { class: "meter-row" }, h("span", {}, c.kind),
              h("div", { class: "meter" + (c.used >= c.limit ? " full" : ""), style: `--v:${c.limit ? Math.min(1, c.used / c.limit) : 0}`, role: "meter", "aria-label": c.kind, "aria-valuenow": c.used, "aria-valuemax": c.limit }, h("i")),
              h("span", { class: "num" }, `${Math.round(c.used * 10) / 10} / ${c.limit}`, c.refused ? h("span", { class: "soft" }, " done") : c.over_soft ? h("span", { class: "soft", title: `recommended ${c.soft}` }, ` ⚠ ${c.soft}`) : null))))),
          h("div", { class: "cols-2" },
            h("section", { class: "section" }, h("header", {}, h("h2", {}, "Tasks")), h("ul", { class: "list" }, p.tasks.map((t) => h("li", {}, t)))),
            h("section", { class: "section" }, h("header", {}, h("h2", {}, "Profile setup")), h("div", { class: "stack", style: { gap: "8px" } }, p.setup.map((s) =>
              h("label", { class: "check" }, h("input", { type: "checkbox", checked: s.done, on: { change: (e) => C.act(null, () => C.api("/api/grow/setup", { account: p.account, site: p.site, check: s.id, done: e.target.checked }), "Saved") } }), s.name))))),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Last 28 days")), C.heat(p.heat))));
      };
      await load(ctx.root, "/api/grow/warmup", draw);
    } });

  // ---------- inbox ----------
  function kwSheet(k, d, done) {
    k = k || {};
    C.sheet(k.id ? "Edit keyword DM" : "New keyword DM", (b, close) => {
      const accs = [...new Map(d.inbox.map((x) => [x.account, x.handle])).entries()];
      const f = { handle: sel(accs.map(([id, hd]) => [id, "@" + hd]), k.account, "Account"), site: sel([...new Set(d.inbox.map((x) => x.site))].map((s) => [s, s]), k.site, "Platform"),
        keyword: input(k.keyword, { placeholder: "GUIDE" }), link: input(k.link, { placeholder: "https://" }), about: input(k.about, { placeholder: "what the link is" }) };
      b.append(h("div", { class: "cols-2" }, field("Account", f.handle), field("Platform", f.site), field("Keyword", f.keyword, "one word people comment"), field("Link", f.link)), field("About", f.about),
        h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"), h("button", { class: "btn primary", on: { click: (e) =>
          C.act(e.currentTarget, () => C.api("/api/grow/keyword-dms", { id: k.id, handle: f.handle.value, site: f.site.value, keyword: f.keyword.value, link: f.link.value, about: f.about.value }), "Keyword DM saved").then((r) => r && (close(), done())) } }, "Save keyword DM")));
    });
  }
  C.page({ id: "inbox", group: "accounts", title: "Inbox", icon: "mail_inbox", order: 3, sub: "DMs read through each account's browser, and keyword DMs",
    async render(ctx) {
      style();
      const draw = (d) => {
        if (!d.inbox.length) return C.clear(ctx.root, empty("No inboxes yet", "Add an account with a platform on, then read its DMs here.", h("button", { class: "btn", on: { click: () => C.go("accounts") } }, "Go to Accounts")));
        ctx.bar.tools(h("button", { class: "btn primary", on: { click: () => kwSheet(null, d, refresh) } }, C.icon("add"), "New keyword DM"));
        C.clear(ctx.root, h("div", { class: "stack lg" },
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Messages")),
            d.inbox.map((x) => h("div", { class: "stack", style: { gap: "6px" } }, h("div", { class: "row" }, h("h3", {}, `${x.name} · @${x.handle}`),
              h("span", { class: "hint" }, x.at ? "read " + C.fmt.ago(x.at) : "not read yet"), x.threads.some((t) => t.unread) ? h("span", { class: "badge info" }, x.threads.filter((t) => t.unread).length + " unread") : null,
              h("button", { class: "btn sm", style: { marginLeft: "auto" }, on: { click: (e) => C.act(e.currentTarget, () => C.tool("read_inbox", { site: x.site, handle: x.account }), "Inbox read").then(refresh) } }, "Read inbox")),
              x.threads.length ? h("ul", { class: "list" }, x.threads.slice(0, 12).map((t) => h("li", {}, t.unread ? h("span", { class: "dot ok", title: "unread" }) : h("span", { class: "dot" }),
                h("b", {}, t.name), h("span", { class: "grow muted ellipsis" }, t.preview)))) : null))),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Keyword DMs"), h("span", { class: "hint" }, "a commenter who writes the keyword gets the link by DM, once")),
            d.keyword_dms.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Keyword", "Account", "Platform", "Link", "Sent", ""].map((t, i) => h("th", { class: i === 4 ? "n" : "" }, t)))),
              h("tbody", {}, d.keyword_dms.map((k) => h("tr", {}, h("td", { class: "num" }, k.keyword), h("td", {}, "@" + k.handle), h("td", {}, k.site),
                h("td", { class: "ellipsis", style: { maxWidth: "280px" } }, k.link, k.about ? h("div", { class: "hint" }, k.about) : null), h("td", { class: "n" }, (k.sent || []).length),
                h("td", {}, h("div", { class: "row end" }, h("button", { class: "btn sm quiet", on: { click: () => kwSheet(k, d, refresh) } }, "Edit"),
                  h("button", { class: "btn sm quiet danger", on: { click: async () => (await C.confirm("Remove keyword DM?", `“${k.keyword}” stops sending its link.`, "Remove", true)) && C.act(null, () => C.tool("save_keyword_dm", { id: k.id, delete: true }), "Removed").then(refresh) } }, "Remove"))))))) :
              empty("No keyword DMs", "Pick a word people comment (like GUIDE) and the link they get. The AI checks each comment with keyword_dm."))));
      };
      const refresh = () => load(ctx.root, "/api/grow/inbox", draw);
      await refresh();
    } });

  // ---------- results ----------
  function metricsSheet(p, done) {
    C.sheet("Record numbers", (b, close) => {
      const m = p.metrics || {}, ins = {};
      const F = ["views", "reach", "likes", "comments", "shares", "saves", "follows", "avg_watch", "stayed"];
      b.append(h("p", { class: "muted" }, `${p.site} · @${p.handle} · ${p.title || p.caption?.slice(0, 60) || p.url}`),
        h("div", { class: "cols-3" }, F.map((k) => field(k === "avg_watch" ? "Avg watch (s)" : k === "stayed" ? "Stayed %" : k[0].toUpperCase() + k.slice(1), (ins[k] = input(m[k], { type: "number", min: 0, step: "any" }))))),
        h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"), h("button", { class: "btn primary", on: { click: (e) => {
          const body = { post: p.id };
          for (const k of F) if (ins[k].value !== "") body[k] = Number(ins[k].value);
          C.act(e.currentTarget, () => C.api("/api/grow/metrics", body), "Numbers recorded").then((r) => r && (close(), done()));
        } } }, "Save numbers")));
    });
  }
  C.page({ id: "results", group: "library", title: "Results", icon: "chart_multiple", order: 2, sub: "What each post did, and followers over time",
    async render(ctx) {
      style();
      let q = "";
      const search = input("", { type: "search", placeholder: "Search posts", "aria-label": "Search posts", style: { width: "220px" } });
      const draw = (d) => {
        ctx.bar.tools(search);
        const t = d.totals, n = (v) => (v == null ? "–" : v);
        const rows = d.posts;
        C.clear(ctx.root, h("div", { class: "stack lg" },
          h("div", { class: "readouts" }, [["Posts", t.posts], ["Measured", t.measured], ["Views", C.fmt.n(t.views)], ["Follows", C.fmt.int(t.follows)], ["Follows / 1,000 views", n(t.follows_per_1k)], ["Stayed (avg)", t.stayed == null ? "–" : t.stayed + "%"]]
            .map(([k, v]) => h("div", { class: "readout" }, h("span", { class: "v" }, v), h("span", { class: "k" }, k)))),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Posts")),
            rows.length ? h("div", { style: { overflowX: "auto" } }, h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Post", "Posted", "Views", "Likes", "Comments", "Shares", "Saves", "Follows", "F/1k", "Stayed", "Avg watch", ""].map((x, i) => h("th", { class: i > 1 && i < 11 ? "n" : "" }, x)))),
              h("tbody", {}, rows.map((p) => { const m = p.metrics || {}; return h("tr", {},
                h("td", { style: { maxWidth: "300px" } }, h("div", { class: "row" }, h("span", { class: "badge" }, p.site), p.id === d.best ? h("span", { class: "badge ok" }, "best") : p.id === d.worst ? h("span", { class: "badge warn" }, "lowest") : null, p.trial ? h("span", { class: "badge" }, "trial") : null),
                  h("div", { class: "ellipsis" }, p.url ? h("a", { href: p.url, target: "_blank", rel: "noreferrer" }, p.title || p.caption || p.url) : p.title || p.caption || "(no link)"), h("div", { class: "hint" }, "@" + p.handle)),
                h("td", { class: "hint" }, C.fmt.date(p.at)), ...["views", "likes", "comments", "shares", "saves", "follows"].map((k) => h("td", { class: "n" }, m[k] == null ? "–" : C.fmt.n(m[k]))),
                h("td", { class: "n" }, n(p.follows_per_1k)), h("td", { class: "n" }, p.stayed_pct == null ? "–" : p.stayed_pct + "%"), h("td", { class: "n" }, m.avg_watch == null ? "–" : m.avg_watch + " s"),
                h("td", {}, h("button", { class: "btn sm quiet", on: { click: () => metricsSheet(p, refresh) } }, "Record"))); })))) :
              empty(q ? "No posts match" : "No posts yet", q ? "Try another word." : "Every post Cliprione makes lands here. Views and follows come in after 24 hours.")),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Followers")),
            d.series.length ? [h("div", { class: "legend" }, d.series.slice(0, 4).map((s, i) => h("span", {}, h("i", { style: { background: ["var(--ink)", "#3aa6d8", "#f2765a", "#4cb782"][i] } }), s.name))),
              C.chart.line(d.series.slice(0, 4), { height: 220, label: "Followers over time" })] :
              empty("No follower numbers yet", "Follower counts show here once an account has posted."))));
      };
      const refresh = () => load(ctx.root, "/api/grow/results?q=" + encodeURIComponent(q), draw);
      let tm; search.addEventListener("input", () => { clearTimeout(tm); tm = setTimeout(() => { q = search.value; refresh().then(() => search.focus()); }, 300); });
      await refresh();
    } });

  // ---------- sessions ----------
  C.page({ id: "sessions", group: "accounts", title: "Sessions", icon: "history", order: 4, sub: "Every engagement session, and references saved from them",
    async render(ctx) {
      style();
      const draw = (d) => {
        ctx.bar.tools(h("button", { class: "btn primary", on: { click: () => C.sheet("Add reference", (b, close) => {
          const u = input("", { placeholder: "https://" }), n = input("", { placeholder: "why it is worth copying" }), t = input("");
          b.append(field("Link", u), field("Title", t), field("Note", n), h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"),
            h("button", { class: "btn primary", on: { click: (e) => C.act(e.currentTarget, () => C.api("/api/grow/references", { url: u.value, title: t.value, note: n.value }), "Reference saved").then((r) => r && (close(), refresh())) } }, "Save reference")));
        }) } }, C.icon("add"), "Add reference"));
        const w = d.week;
        C.clear(ctx.root, h("div", { class: "stack lg" },
          h("div", { class: "readouts" }, [["Sessions this week", w.sessions], ["Minutes", w.minutes], ["Items", w.items], ["Actions", w.actions]].map(([k, v]) => h("div", { class: "readout" }, h("span", { class: "v" }, v), h("span", { class: "k" }, k)))),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "Sessions")),
            d.sessions.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Started", "Account", "Kind", "Minutes", "Done", "Items"].map((x, i) => h("th", { class: i === 3 || i === 5 ? "n" : "" }, x)))),
              h("tbody", {}, d.sessions.map((s) => h("tr", {}, h("td", { class: "hint" }, C.fmt.date(s.started)), h("td", {}, `@${s.handle} · ${s.site}`), h("td", {}, h("span", { class: "badge" }, s.kind)),
                h("td", { class: "n" }, Math.round(s.minutes)), h("td", {}, Object.entries(s.counts || {}).map(([k, v]) => `${v} ${k}`).join(", ") || "–", s.notes ? h("div", { class: "hint clamp" }, s.notes) : null),
                h("td", { class: "n" }, s.items.length ? h("details", {}, h("summary", {}, s.items.length), h("ul", { class: "list", style: { textAlign: "left" } }, s.items.slice(-20).map((it) => h("li", {}, h("span", { class: "grow ellipsis" }, it.creator ? "@" + it.creator + " · " : "", it.title || it.url), h("span", { class: "hint" }, it.actions.join(", ")))))) : 0))))) :
              empty("No sessions yet", "Each time the AI likes, comments or follows in an account's window, the session shows here."))),
          h("section", { class: "section" }, h("header", {}, h("h2", {}, "References")),
            d.references.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Reference", "Note", "Added", ""].map((x) => h("th", {}, x)))),
              h("tbody", {}, d.references.map((r) => h("tr", {}, h("td", { style: { maxWidth: "320px" } }, h("a", { href: r.url, target: "_blank", rel: "noreferrer", class: "ellipsis", style: { display: "block" } }, r.title || r.url), h("span", { class: "hint" }, [r.site, r.creator && "@" + r.creator].filter(Boolean).join(" · "))),
                h("td", { class: "muted" }, r.note), h("td", { class: "hint" }, C.fmt.ago(r.at)),
                h("td", {}, h("button", { class: "btn sm quiet danger", "aria-label": "Remove reference", on: { click: (e) => C.act(e.currentTarget, () => C.api(`/api/grow/references/${r.id}/delete`, {}), "Removed").then(refresh) } }, C.icon("delete"))))))) :
              empty("No references yet", "Posts worth copying the format of, saved while browsing or added here.")));
      };
      const refresh = () => load(ctx.root, "/api/grow/sessions", draw);
      await refresh();
    } });
})();
