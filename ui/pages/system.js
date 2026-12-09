// Cliprione group: Workspaces (with proxies, browser profiles, multi-run), Help, Settings.
// Data: /api/system/* (engine/features/system).
(() => {
  const { h, icon } = C;
  const SITE = { instagram: "Instagram", youtube: "YouTube", tiktok: "TikTok", x: "X", facebook: "Facebook", threads: "Threads", pinterest: "Pinterest" };
  const win = window.cliprione;
  const section = (title, body, tools, hint) => h("section", { class: "section" },
    h("header", {}, h("h2", {}, title), tools ? h("div", { class: "tools" }, tools) : null), hint ? h("p", { class: "hint" }, hint) : null, body);
  const field = (label, ctl, small) => h("label", { class: "field" }, h("span", {}, label), ctl, small ? h("small", {}, small) : null);
  const sw = (checked, label, onchange) => h("label", { class: "switch" }, h("input", { type: "checkbox", checked, on: { change: onchange } }), h("span"), label);
  const showBtn = (path, label = "Show in Explorer") => h("button", { class: "btn sm", disabled: !win || !path, title: win ? path : "Only in the Cliprione window",
    on: { click: () => win.showFile(path) } }, icon("folder_open", "sm"), label);
  const fail = (root, e) => C.clear(root, h("div", { class: "notice bad" }, icon("error_circle"), h("div", {}, h("b", {}, "This page could not load. "), e.message)));

  // ---------- workspaces ----------
  function newWorkspace(done) {
    C.sheet("New workspace", (b, close) => {
      const name = h("input", { class: "input", autofocus: true, placeholder: "Gym horse" });
      const copy = { settings: h("input", { type: "checkbox" }), training: h("input", { type: "checkbox" }), autopilot: h("input", { type: "checkbox" }) };
      const go = h("input", { type: "checkbox", checked: true });
      const make = h("button", { class: "btn primary", on: { click: () => C.act(make, async () => {
        const w = await C.api("/api/system/workspaces", { name: name.value, copy: Object.keys(copy).filter((k) => copy[k].checked) });
        if (go.checked) await use(w.id, w.name, true);
        close(); done();
      }, "Workspace made") } }, "Make workspace");
      b.append(field("Name", name),
        h("div", { class: "stack" }, h("span", { class: "muted" }, "Take from the open workspace:"),
          h("label", { class: "check" }, copy.settings, "Posting rules and style mix"),
          h("label", { class: "check" }, copy.training, "Training (ratings, rules, playbook)"),
          h("label", { class: "check" }, copy.autopilot, "Whether autopilot runs it")),
        h("p", { class: "hint" }, "Accounts, reels and posts are never copied: each workspace is its own set."),
        h("label", { class: "check" }, go, "Switch to it now"), h("div", { class: "row end" }, make));
    });
  }
  async function use(id, name, quiet) {
    await C.api(`/api/system/workspaces/${id}/use`, {});
    document.querySelector("#ws-name").textContent = name;
    if (C.boot) C.boot.workspace = id;
    if (!quiet) C.toast(`Now in ${name}`);
  }
  function proxySheet(p, done) {
    C.sheet(p ? "Edit proxy" : "Add proxy", (b, close) => {
      const name = h("input", { class: "input", value: p?.name || "", autofocus: true });
      const url = h("input", { class: "input", value: p?.url || "", placeholder: "http://203.0.113.7:8080" });
      const user = h("input", { class: "input", value: p?.username || "", autocomplete: "off" });
      const pass = h("input", { class: "input", type: "password", autocomplete: "new-password", placeholder: p?.has_password ? "saved; leave empty to keep it" : "" });
      const save = h("button", { class: "btn primary", on: { click: () => C.act(save, async () => {
        await C.api("/api/system/proxies", { id: p?.id, name: name.value, url: url.value, username: user.value, password: pass.value || undefined });
        close(); done();
      }, "Proxy saved") } }, "Save proxy");
      b.append(field("Name", name), field("Address", url, "http://, https:// or socks5:// with host and port"),
        h("div", { class: "cols-2" }, field("Username", user), field("Password", pass, "Kept encrypted with Windows, never shown again")), h("div", { class: "row end" }, save));
    });
  }
  function importSheet(done) {
    C.sheet("Import a Chrome profile", (b, close) => {
      let path = null;
      const where = h("p", { class: "tc hint" }, "No profile picked");
      const name = h("input", { class: "input", placeholder: "from the folder name" });
      const go = h("button", { class: "btn primary", disabled: true, on: { click: () => C.act(go, async () => {
        const r = await C.api("/api/system/browsers/import", { path, name: name.value || undefined });
        C.toast(`Imported ${r.name} (${r.mb} MB${r.skipped ? `, ${r.skipped} locked files skipped` : ""})`);
        close(); done();
      }) } }, "Import profile");
      b.append(h("p", { class: "muted" }, "Copies one Chrome profile into Cliprione's own browser folder, without its caches. Close Chrome first. Pick the profile folder, for example …\\Google\\Chrome\\User Data\\Profile 1."),
        h("p", { class: "hint" }, "Bookmarks, extensions and settings come along; Chrome locks sign-ins to its own folder, so you may need to sign in again."),
        win ? h("button", { class: "btn", on: { click: async () => { const f = await win.pickFile("folder"); if (f) { path = f; where.textContent = f; go.disabled = false; } } } }, icon("folder_open", "sm"), "Choose profile folder…")
          : h("div", { class: "notice warn" }, icon("warning"), h("div", {}, "Importing needs the Cliprione window: the profile is only copied when you pick it there.")),
        where, field("Name in Cliprione", name), h("div", { class: "row end" }, go));
    });
  }

  C.page({ id: "workspaces", group: "system", title: "Workspaces", icon: "layer", order: 4, sub: "Separate sets of accounts, brand, reels, posts and training",
    async render(ctx) {
      const load = () => C.api("/api/system/workspaces").then(paint).catch((e) => fail(ctx.root, e));
      ctx.bar.tools(h("button", { class: "btn primary", on: { click: () => newWorkspace(load) } }, icon("add"), "New workspace"));
      const paint = (d) => {
        const opt = (list, cur, none) => [h("option", { value: "" }, none), ...list.map(([v, l]) => h("option", { value: v, selected: v === cur }, l))];
        const link = (w, body) => C.api(`/api/system/workspaces/${w.id}/links`, body).then(() => C.toast("Saved"), (e) => C.toast(e.message, "bad"));
        const rows = d.workspaces.map((w) => h("tr", {},
          h("td", {}, h("div", { class: "row" }, h("b", {}, w.name), w.active ? h("span", { class: "badge signal" }, "Open") : null),
            h("div", { class: "hint num" }, `${w.counts.accounts} accounts · ${w.counts.reels} reels · ${w.counts.posts} posts`)),
          h("td", {}, h("select", { class: "select", "aria-label": `Proxy for ${w.name}`, on: { change: (e) => link(w, { proxy: e.target.value || null }) } },
            opt(d.proxies.map((p) => [p.id, p.name]), w.proxy, "No proxy"))),
          h("td", {}, w.active ? h("select", { class: "select", "aria-label": `Browser profile for ${w.name}`, on: { change: (e) => link(w, { browser_profile: e.target.value || null }) } },
            opt(d.browsers.map((b) => [b.name, b.name]), w.browser_profile, "Per account")) : h("span", { class: "hint" }, w.browser_profile || "Per account")),
          h("td", {}, sw(w.autopilot !== false, h("span", { class: "sr" }, `Autopilot runs ${w.name}`), (e) => link(w, { autopilot: e.target.checked }))),
          h("td", {}, h("div", { class: "row end" },
            w.active ? null : h("button", { class: "btn sm", on: { click: (e) => C.act(e.currentTarget, () => use(w.id, w.name).then(load)) } }, "Switch to"),
            h("button", { class: "btn quiet icon", "aria-label": `Rename ${w.name}`, on: { click: () => C.sheet("Rename workspace", (b, close) => {
              const n = h("input", { class: "input", value: w.name, autofocus: true });
              const ok = h("button", { class: "btn primary", on: { click: () => C.act(ok, async () => { await C.api(`/api/system/workspaces/${w.id}/rename`, { name: n.value }); if (w.active) document.querySelector("#ws-name").textContent = n.value; close(); load(); }, "Renamed") } }, "Rename");
              b.append(field("Name", n), h("div", { class: "row end" }, ok)); }) } }, icon("rename")),
            h("button", { class: "btn quiet icon danger", disabled: d.workspaces.length < 2, title: d.workspaces.length < 2 ? "The only workspace cannot be deleted" : null, "aria-label": `Delete ${w.name}`,
              on: { click: async () => {
                if (!(await C.confirm(`Delete ${w.name}?`, "Its accounts, reels, posts and training leave Cliprione. The folder moves to the trash folder inside the data folder, so it can be brought back by hand.", "Delete workspace", true))) return;
                try { const r = await C.api(`/api/system/workspaces/${w.id}/delete`, { confirm: true }); const a = d.workspaces.find((x) => x.id === r.active); if (a) document.querySelector("#ws-name").textContent = a.name; C.toast(`Deleted ${w.name}`); load(); }
                catch (e) { C.toast(e.message, "bad"); }
              } } }, icon("delete"))))));
        const proxies = d.proxies.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, ["Name", "Address", "Last test", "Used by", ""].map((t) => h("th", {}, t)))),
          h("tbody", {}, d.proxies.map((p) => h("tr", {}, h("td", {}, p.name), h("td", { class: "tc" }, (p.username ? p.username + "@" : "") + p.url),
            h("td", {}, !p.last_test ? h("span", { class: "hint" }, "Not tested") : p.last_test.ok ? h("span", { class: "badge ok" }, icon("checkmark", "sm"), h("span", { class: "num" }, `${p.last_test.ip} · ${p.last_test.ms} ms`)) : h("span", { class: "badge bad", title: p.last_test.error }, icon("warning", "sm"), "Failed")),
            h("td", { class: "hint" }, p.used_by.join(", ") || "–"),
            h("td", {}, h("div", { class: "row end" },
              h("button", { class: "btn sm", on: { click: (e) => C.act(e.currentTarget, async () => { const r = await C.api(`/api/system/proxies/${p.id}/test`, {}); C.toast(r.ok ? `Works: the web sees ${r.ip}` : r.error, r.ok ? "" : "bad"); load(); }) } }, "Test"),
              h("button", { class: "btn quiet icon", "aria-label": `Edit ${p.name}`, on: { click: () => proxySheet(p, load) } }, icon("rename")),
              h("button", { class: "btn quiet icon danger", "aria-label": `Remove ${p.name}`, on: { click: async () => { if (await C.confirm(`Remove ${p.name}?`, "Workspaces using it go back to no proxy.", "Remove proxy", true)) C.api(`/api/system/proxies/${p.id}/delete`, {}).then(load, (e) => C.toast(e.message, "bad")); } } }, icon("delete"))))))))
          : h("div", { class: "empty" }, h("h3", {}, "No proxies"), h("p", {}, "Add one to send a workspace's browser through it. Test shows the IP the web sees."));
        const browsers = d.browsers.length ? h("ul", { class: "list" }, d.browsers.map((b) => h("li", {}, icon("desktop"),
          h("div", { class: "grow" }, h("div", {}, h("b", {}, b.name), b.kind === "imported" ? h("span", { class: "badge", style: { marginLeft: "8px" } }, "Imported") : null),
            h("div", { class: "hint ellipsis" }, [b.accounts.length ? "Accounts: " + b.accounts.join(", ") : "No account uses it", b.imported_from ? "from " + b.imported_from : null].filter(Boolean).join(" · "))),
          showBtn(b.path))))
          : h("div", { class: "empty" }, h("h3", {}, "No browser profiles yet"), h("p", {}, "Each account gets its own Chrome profile the first time it opens. Make one here to share it, or import a copy of a Chrome profile."));
        C.clear(ctx.root, h("div", { class: "stack lg" },
          section("Workspaces", h("div", { style: { overflowX: "auto" } }, h("table", { class: "table" },
            h("thead", {}, h("tr", {}, h("th", {}, "Workspace"), h("th", {}, "Proxy"), h("th", {}, "Browser profile"), h("th", {}, "Autopilot"), h("th", {}))), h("tbody", {}, rows)))),
          section("Run all at once", sw(d.multi_run, "Autopilot runs every workspace in turn", (e) => C.api("/api/system/multi-run", { on: e.target.checked }).then(() => C.toast("Saved"), (x) => C.toast(x.message, "bad"))),
            null, "Off: autopilot runs only the open workspace. Workspaces with their Autopilot switch off are always skipped."),
          section("Proxies", proxies, h("button", { class: "btn sm", on: { click: () => proxySheet(null, load) } }, icon("add", "sm"), "Add proxy")),
          section("Browser profiles", browsers, [
            h("button", { class: "btn sm", on: { click: () => C.sheet("New browser profile", (b, close) => {
              const n = h("input", { class: "input", autofocus: true });
              const ok = h("button", { class: "btn primary", on: { click: () => C.act(ok, async () => { await C.api("/api/system/browsers", { name: n.value }); close(); load(); }, "Profile made") } }, "Make profile");
              b.append(field("Name", n), h("div", { class: "row end" }, ok)); }) } }, icon("add", "sm"), "New profile"),
            h("button", { class: "btn sm", on: { click: () => importSheet(load) } }, icon("open", "sm"), "Import Chrome profile…")],
            "Cliprione's own Chrome profiles for this workspace. Your everyday Chrome is never touched unless you import a copy here.")));
      };
      C.clear(ctx.root, h("div", { class: "skeleton", style: { height: "220px" } }));
      await load();
    } });

  // ---------- help ----------
  const HOWTO = {
    today: "The day at a glance: posts against targets, the day timeline, what needs you and the live feed.",
    trends: "Daily viral research by niche; clip a streamer or make a reel from a video that allows reuse.",
    studio: "Pick a format, fill its fields and beats, preview frames, then Render MP4.",
    library: "Every reel with its status; play, edit in Studio, post or delete.",
    accounts: "Add the accounts you post from, switch platforms on and check they are signed in.",
    autopilot: "Let a connected AI app run the day on a schedule; reports show what each run did.",
    connect: "Connect Claude Code, Codex and other AI apps to Cliprione's tools.",
    workspaces: "Separate sets of accounts and reels; proxies and browser profiles per workspace.",
    settings: "Brand profile, posting rules, folders and sounds.",
  };
  C.page({ id: "help", group: "system", title: "Help", icon: "question_circle", order: 5, sub: "Setup, what broke, and how each page works",
    async render(ctx) {
      const load = async (fresh) => {
        const [st, logs, mig] = await Promise.all([C.api("/api/system/status" + (fresh ? "?fresh=1" : "")), C.api("/api/system/logs"), C.api("/api/system/migration")]);
        const failed = Object.entries(C.boot?.failed || {});
        const word = (ok) => ok === true ? h("span", { class: "badge ok" }, icon("checkmark", "sm"), "Ready") : ok === "warn" ? h("span", { class: "badge warn" }, icon("warning", "sm"), "Check") : h("span", { class: "badge bad" }, icon("error_circle", "sm"), "Missing");
        const v = st.versions, electron = (navigator.userAgent.match(/Electron\/([\d.]+)/) || [])[1];
        C.clear(ctx.root, h("div", { class: "stack lg" },
          section("Setup", h("div", { style: { overflowX: "auto" } }, h("table", { class: "table" }, h("tbody", {}, st.checks.map((c) => h("tr", {},
            h("td", {}, word(c.ok)), h("td", {}, h("b", {}, c.name), c.detail ? h("div", { class: "hint" }, c.detail) : null),
            h("td", { class: "tc" }, c.status), h("td", { class: "muted" }, c.fix || "")))))),
            h("button", { class: "btn sm", on: { click: (e) => C.act(e.currentTarget, () => load(true)) } }, icon("arrow_clockwise", "sm"), "Check again"),
            st.problems.length ? `${st.problems.length} thing${st.problems.length > 1 ? "s" : ""} need a look.` : "Everything Cliprione needs is here."),
          section("What broke", h("div", { class: "stack" },
            failed.length ? failed.map(([n, tb]) => h("details", { class: "notice bad" }, h("summary", {}, `The ${n} feature did not load`), h("pre", { class: "code" }, tb)))
              : h("p", { class: "muted" }, "Every feature loaded."),
            logs.errors.length ? h("ul", { class: "list" }, logs.errors.slice(0, 8).map((e) => h("li", {}, icon("error_circle"), h("span", { class: "grow" }, e.text), h("span", { class: "hint tc" }, C.fmt.date(e.at)))))
              : h("p", { class: "muted" }, "No errors in the feed."))),
          mig.length ? section("Moved from the old app", h("ul", { class: "list" }, mig.map((m) => h("li", {}, icon("checkmark_circle"),
            h("span", { class: "grow" }, `${m.counts.reels} reels, ${m.counts.posts} posts and ${m.counts.clips_used} used clips into workspace ${m.workspace}, ${C.fmt.date(m.at)}`), showBtn(m.backup, "Show backup"))))) : null,
          section("How each page works", h("div", { class: "cols-2" }, C.groups.map((g) => {
            const ps = C.pages.filter((p) => p.group === g.id).sort((a, b) => a.order - b.order);
            return ps.length ? h("div", { class: "stack" }, h("h3", {}, g.label || "Today"), h("ul", { class: "list" }, ps.map((p) => h("li", {}, icon(p.icon || "circle"),
              h("div", { class: "grow" }, h("div", {}, p.title), h("div", { class: "hint" }, HOWTO[p.id] || p.sub || "")),
              h("button", { class: "btn quiet sm", on: { click: () => C.go(p.id) } }, "Open"))))) : null;
          }))),
          section("Versions", h("p", { class: "tc muted" }, [`Cliprione ${v.cliprione || "dev"}`, electron && `Electron ${electron}`, `Python ${v.python}`, `Windows ${v.windows}`].filter(Boolean).join(" · ")),
            null, `What's new in 1.0: Cliprione rebuilt as one app with workspaces, autopilot, styles and growth tools. Data folder: ${v.data}`)));
      };
      C.clear(ctx.root, h("div", { class: "stack" }, h("p", { class: "muted", "aria-live": "polite" }, "Checking ffmpeg, yt-dlp, Chrome, Python libraries, voices and AI apps. This takes about 10 seconds the first time."),
        h("div", { class: "skeleton", style: { height: "300px" } })));
      await load().catch((e) => fail(ctx.root, e));
    } });

  // ---------- settings ----------
  C.page({ id: "settings", group: "system", title: "Settings", icon: "settings", order: 1, sub: "Brand, posting rules, folders and sounds",
    async render(ctx) {
      const [b, s, fo] = await Promise.all([C.api("/api/system/brand"), C.api("/api/system/settings"), C.api("/api/system/folders").catch(() => ({ sound_folders: [] }))]);
      ctx.bar.sub(`Brand, posting rules, folders and sounds for workspace ${document.querySelector("#ws-name")?.textContent || ""}`);
      const inp = (v, attrs) => h("input", { class: "input", value: v ?? "", ...attrs });
      const ta = (v, rows = 3) => h("textarea", { class: "textarea", rows, style: { minHeight: rows * 24 + "px" } }, v || "");
      const f = { name: inp(b.name), about: ta(b.about), topics: inp((b.topics || []).join(", ")), voice: ta(b.voice, 2),
        never: ta((b.never || []).join("\n")), links: ta((b.links || []).join("\n"), 2) };
      const ask = h("input", { type: "checkbox", checked: s.ask_before_posting }), auto = h("input", { type: "checkbox", checked: s.auto_post });
      const per = inp(s.per_thread, { type: "number", min: 0, max: 20, class: "input num" });
      const gaps = Object.fromEntries(Object.keys(SITE).map((k) => [k, inp(s.gap_minutes[k], { type: "number", min: 0, max: 1440, class: "input num" })]));
      const out = inp(s.output_dir, { placeholder: s.output_folder });
      const fd = { sound_folders: ta((fo.sound_folders || []).join("\n"), 3), music_dir: inp(fo.music_dir, { placeholder: "your music folder" }),
        standing_bed: inp(fo.standing_bed, { placeholder: "file name, without .mp3" }), sfx_dir: inp(fo.sfx_dir, { placeholder: "folder with boom.ogg, whoosh.ogg…" }),
        tts_python: inp(fo.tts_python, { placeholder: "python.exe that has kokoro-onnx (empty: Cliprione's own)" }) };
      const save = h("button", { class: "btn primary", disabled: true }, "Save changes");
      ctx.root.addEventListener("input", () => (save.disabled = false));
      ctx.root.addEventListener("change", (e) => e.target.id !== "snd" && (save.disabled = false));
      save.addEventListener("click", () => C.act(save, async () => {
        await C.api("/api/system/brand", { name: f.name.value, about: f.about.value, topics: f.topics.value, voice: f.voice.value, never: f.never.value, links: f.links.value });
        await C.api("/api/system/settings", { ask_before_posting: ask.checked, auto_post: auto.checked, per_thread: Number(per.value),
          gap_minutes: Object.fromEntries(Object.entries(gaps).map(([k, n]) => [k, Number(n.value)])), output_dir: out.value });
        await C.api("/api/system/folders", { sound_folders: fd.sound_folders.value.split("\n"), music_dir: fd.music_dir.value, standing_bed: fd.standing_bed.value,
          sfx_dir: fd.sfx_dir.value, tts_python: fd.tts_python.value });
        save.disabled = true;
      }, "Settings saved"));
      ctx.bar.tools(save);
      const muted = localStorage.getItem("muted") === "1";
      const snd = h("input", { type: "checkbox", id: "snd", checked: !muted, on: { change: (e) => { if (e.target.checked === (localStorage.getItem("muted") === "1")) document.querySelector("#mute")?.click(); } } });
      const logs = () => C.api("/api/system/logs").then((l) => C.sheet("Engine log", (body) => body.append(h("pre", { class: "code", style: { maxHeight: "60vh" } }, l.lines.join("\n") || "The log is empty."),
        h("div", { class: "row end" }, showBtn(l.path, "Show log file"))), { wide: true }), (e) => C.toast(e.message, "bad"));
      C.clear(ctx.root, h("div", { class: "stack lg", style: { maxWidth: "860px" } }, C.updateCard(),
        section("Brand profile", h("div", { class: "stack" }, h("div", { class: "cols-2" }, field("Name", f.name), field("Topics", f.topics, "Comma between topics")),
          field("What it posts about", f.about), field("Voice", f.voice, "How captions and replies sound"),
          h("div", { class: "cols-2" }, field("Never", f.never, "One rule per line"), field("Links", f.links, "One https:// link per line"))), null, "What the AI works from in this workspace."),
        section("Posting", h("div", { class: "stack" },
          h("label", { class: "switch" }, ask, h("span"), "Ask before posting (posts and replies wait in approvals)"),
          h("label", { class: "switch" }, auto, h("span"), "Post ready reels by itself"),
          field("Replies in one thread", per, "Most replies Cliprione leaves in one comment thread"),
          h("div", { class: "stack" }, h("span", { class: "field" }, h("span", {}, "Minutes between posts")),
            h("div", { class: "row", style: { gap: "16px" } }, Object.entries(gaps).map(([k, n]) => h("label", { class: "row" }, h("span", { class: "muted" }, SITE[k]), n)))))),
        section("Folders", h("div", { class: "stack" },
          h("div", { class: "row" }, h("span", { class: "muted", style: { minWidth: "110px" } }, "Data folder"), h("span", { class: "tc grow ellipsis" }, s.data_folder), showBtn(s.data_folder + "\\global.json")),
          field("Output folder", h("div", { class: "row", style: { flexWrap: "nowrap" } }, out, showBtn(s.output_folder)), "Where finished reels go. Empty means the data folder's out folder."),
          field("Sound effect folders", fd.sound_folders, "One folder per line. Cliprione ships no sounds: it sorts yours into whoosh, hit, pop, riser…"),
          h("div", { class: "cols-2" }, field("Music folder", fd.music_dir, "Beds for reels. Use music you have the rights to."), field("Standing music bed", fd.standing_bed, "Plays low under every reel unless a reel says none")),
          h("div", { class: "cols-2" }, field("Clip sounds folder", fd.sfx_dir, "Optional: sounds the clip renderer finds by name"), field("Voice Python", fd.tts_python, "For the free Kokoro voice")),
          h("div", { class: "row" }, h("button", { class: "btn sm", on: { click: logs } }, icon("document_text", "sm"), "Open logs")))),
        section("Sounds", h("label", { class: "switch" }, snd, h("span"), "Short sounds on success and errors"), null, "Same as the speaker button in the sidebar.")));
    } });
})();
