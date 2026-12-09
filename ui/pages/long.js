// Long videos (16:9, YouTube): outline -> chapters with a script each -> voice -> pictures -> render, title, description, thumbnail.
(() => {
  const h = C.h;
  const CSS = `
.lv{display:grid;grid-template-columns:minmax(0,1fr) minmax(300px,420px);gap:var(--s-6);align-items:start}
.lv-side{position:sticky;top:88px;display:grid;gap:var(--s-4);max-height:calc(100vh - 112px);overflow-y:auto;padding:2px 6px 2px 2px}
@media (max-width:1180px){.lv{grid-template-columns:1fr}.lv-side{position:static;max-height:none}}
.lv-player{position:relative;aspect-ratio:16/9;border-radius:var(--r-3);overflow:hidden;background:#141518;box-shadow:var(--shadow-2);display:grid;place-items:center;color:rgb(255 255 255/.8);text-align:center;padding:var(--s-4);font-size:13px}
.lv-player video,.lv-player img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.lv-thumb{aspect-ratio:16/9;width:100%;object-fit:cover;border-radius:var(--r-1);background:var(--surface-3);display:block}
.lv-ch{display:grid;gap:var(--s-2);padding:var(--s-4);border:1px solid var(--line);border-radius:var(--r-2)}
.lv-ch .row{flex-wrap:nowrap}.lv-ch .input{font-weight:600}
.lv-stills{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:var(--s-3)}
.lv-stills img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:var(--r-1);background:var(--surface-3);display:block}
.lv-go{display:grid;gap:var(--s-3);padding:var(--s-4);background:var(--surface-2);border-radius:var(--r-2)}
.lv-go .btn.primary{min-height:44px;font-size:16px}
a.btn{text-decoration:none}
.lv-ph{font:600 20px var(--display);text-wrap:balance}`;
  const style = () => { C.mk.css(); document.getElementById("css-long-style") || document.head.append(h("style", { id: "css-long-style" }, CSS)); };
  const words = (s) => (s || "").split(/\s+/).filter(Boolean).length;
  const KIND = { rendered: "ok", rendering: "info", narrated: "info", failed: "bad" };
  const statusBadge = (s) => h("span", { class: "badge " + (KIND[s] || "") }, s || "draft");

  async function list(ctx) {
    const { root, bar } = ctx;
    style();
    bar.tools(h("button", { class: "btn primary", on: { click: () => newVideo(ctx) } }, C.icon("add"), "New long video"));
    C.clear(root, h("div", { class: "skeleton", style: { height: "120px" } }));
    let vids;
    try { vids = await C.tool("list_long_videos", {}); }
    catch (e) { return C.clear(root, h("div", { class: "notice bad" }, C.icon("error_circle"), h("div", {}, "Long videos could not load: " + e.message))); }
    if (!vids.length) return C.clear(root, C.mk.empty("video_clip", "No long videos yet", "Start with a title, write an outline, split it into chapters, then narrate and render a 16:9 video for YouTube.",
      h("button", { class: "btn primary", on: { click: () => newVideo(ctx) } }, C.icon("add"), "New long video")));
    const card = (v) => {
      const poster = v.thumbnail ? h("img", { src: C.media(v.thumbnail), alt: "", loading: "lazy" }) : v.video ? h("video", { src: C.media(v.video) + "#t=1", muted: true, preload: "metadata" })
        : h("div", { class: "lv-player lv-ph", style: { position: "absolute", inset: 0, boxShadow: "none", borderRadius: 0, color: "#fff" } }, v.title || "Untitled");
      const o = C.mk.vis(poster, v.video, v.title || "Untitled", { sound: false, kids: [C.mk.vbadge(KIND[v.status] === "bad" ? "bad" : v.status === "rendered" ? "ok" : v.status === "draft" || !v.status ? "" : "info", v.status || "draft")] });
      return C.mk.hover(h("a", { class: "mk-card", href: `#/long-videos?id=${v.id}`, "aria-label": `Open ${v.title || "Untitled"}` }, o.box,
        h("span", { class: "t ellipsis" }, v.title || "Untitled"), h("span", { class: "m" }, `${v.chapters} chapter${v.chapters === 1 ? "" : "s"}${v.seconds ? " · " + C.fmt.dur(v.seconds) : ""}`)), o);
    };
    C.clear(root, h("div", { class: "mk-grid wide" }, vids.map(card)));
  }

  async function newVideo(ctx) {
    C.sheet("New long video", (b, close) => {
      const t = h("input", { class: "input", id: "lv-title", placeholder: "The town that sold its name", autofocus: true });
      const go = h("button", { class: "btn primary", on: { click: () => C.act(go, async () => {
        const v = await C.tool("save_long_video", { title: t.value.trim(), chapters: [{ title: "Introduction", script: "" }] });
        close(); ctx.go("long-videos", { id: v.id });
      }) } }, "Create");
      b.append(h("label", { class: "field" }, h("span", {}, "Title"), t), h("div", { class: "row end" }, h("button", { class: "btn", on: { click: close } }, "Cancel"), go));
    });
  }

  async function editor(ctx, id) {
    const { root, bar } = ctx;
    style();
    let v;
    try { v = await C.tool("get_long_video", { id }); }
    catch (e) { return C.clear(root, h("div", { class: "notice bad" }, C.icon("error_circle"), h("div", {}, e.message, " ", h("a", { href: "#/long-videos" }, "Back to the list")))); }
    bar.title(v.title || "Long video");
    bar.sub("16:9 for YouTube · outline, chapters, voice, render");
    const f = (label, el, hint) => h("label", { class: "field" }, h("span", {}, label), el, hint ? h("small", {}, hint) : null);
    const acc = (t, open, ...kids) => h("details", { class: "mk-sec", open }, h("summary", {}, t), h("div", { class: "bd" }, ...kids));
    const title = h("input", { class: "input", value: v.title || "" });
    const desc = h("textarea", { class: "textarea", placeholder: "What the video is about, for the YouTube description" }, v.description || "");
    const outline = h("textarea", { class: "textarea", rows: 5, placeholder: "The story in a few lines: the hook, the turns, the ending question" }, v.outline || "");
    const look = h("select", { class: "select" }, ["doc", "paper"].map((x) => h("option", { value: x, selected: (v.look || "doc") === x }, x === "doc" ? "Dark documentary" : "Warm paper")));
    const vo = v.voice || {};
    const engine = h("select", { class: "select" }, [["", "Default voice"], ["kokoro", "Kokoro (this PC)"], ["edge", "Edge"], ["elevenlabs", "ElevenLabs"]].map(([k, n]) => h("option", { value: k, selected: (vo.engine || "") === k }, n)));
    const voiceName = h("input", { class: "input", value: vo.voice || "", placeholder: "am_michael" });
    const thumbText = h("input", { class: "input", value: v.thumbnail_text || "", placeholder: "The town that *sold* its name" });
    const chBox = h("div", { class: "stack" });
    const chapters = (v.chapters || []).map((c) => ({ ...c }));
    const total = h("span", { class: "hint" });
    const drawChapters = () => {
      C.clear(chBox, ...chapters.map((c, i) => {
        const t = h("input", { class: "input", value: c.title, "aria-label": `Chapter ${i + 1} title`, on: { input: (e) => (c.title = e.target.value) } });
        const s = h("textarea", { class: "textarea", "aria-label": `Chapter ${i + 1} script`, placeholder: "What the narrator says in this chapter",
          on: { input: (e) => { c.script = e.target.value; n.textContent = `${words(c.script)} words · about ${C.fmt.dur(words(c.script) * 0.4)}`; sumUp(); } } }, c.script || "");
        const m = h("textarea", { class: "textarea", style: { minHeight: "60px" }, "aria-label": `Chapter ${i + 1} pictures and clips`, placeholder: "Pictures or clips, one file path per line (empty: a drawn place)",
          on: { input: (e) => (c.media = e.target.value.split("\n").map((x) => x.trim()).filter(Boolean)) } }, (c.media || []).join("\n"));
        const n = h("span", { class: "hint" }, `${words(c.script)} words · about ${C.fmt.dur(words(c.script) * 0.4)}`);
        const move = (d) => { const j = i + d; if (j < 0 || j >= chapters.length) return; [chapters[i], chapters[j]] = [chapters[j], chapters[i]]; drawChapters(); };
        return h("div", { class: "lv-ch" },
          h("div", { class: "row" }, h("b", { class: "num" }, String(i + 1).padStart(2, "0")), t,
            h("button", { class: "btn quiet icon sm", "aria-label": `Move chapter ${i + 1} up`, disabled: i === 0, on: { click: () => move(-1) } }, C.icon("arrow_up", "sm")),
            h("button", { class: "btn quiet icon sm", "aria-label": `Move chapter ${i + 1} down`, disabled: i === chapters.length - 1, on: { click: () => move(1) } }, C.icon("arrow_down", "sm")),
            h("button", { class: "btn quiet icon sm danger", "aria-label": `Remove chapter ${i + 1}`, on: { click: () => { chapters.splice(i, 1); drawChapters(); } } }, C.icon("delete", "sm"))),
          s, h("div", { class: "row" }, n, c.voice ? h("span", { class: "badge ok" }, `voiced ${C.fmt.dur(c.voice.duration)}`) : h("span", { class: "badge" }, "no voice yet")),
          h("details", { class: "mk-sec", open: !!(c.media || []).length, style: { border: 0, padding: 0 } }, h("summary", {}, "Pictures and clips"), h("div", { class: "bd" }, m)));
      }));
      sumUp();
    };
    const sumUp = () => (total.textContent = `${chapters.length} chapters · ${chapters.reduce((a, c) => a + words(c.script), 0)} words`);
    drawChapters();

    const payload = () => ({ id, title: title.value.trim(), description: desc.value, outline: outline.value, look: look.value, thumbnail_text: thumbText.value,
      voice: engine.value ? { engine: engine.value, voice: voiceName.value.trim() || undefined } : {}, chapters: chapters.map((c) => ({ id: c.id, title: c.title, script: c.script || "", media: c.media || [] })) });
    const save = () => C.tool("save_long_video", payload());
    const busy = () => !!C.jobs?.render?.name;
    const player = h("div", { class: "lv-player" }), thumb = h("div", {});
    const showOut = (vv) => {
      C.clear(player, vv.video ? h("video", { controls: true, src: C.media(vv.video, vv.updated), "aria-label": "Rendered long video" }) : vv.thumbnail ? h("img", { src: C.media(vv.thumbnail, vv.updated), alt: "Thumbnail" }) : "Narrate, then render. The video shows up here.");
      C.clear(thumb, vv.video && vv.thumbnail ? h("img", { class: "lv-thumb", src: C.media(vv.thumbnail, vv.updated), alt: "Thumbnail" }) : null);
    };
    showOut(v);
    const stills = h("div", { class: "lv-stills" });
    const status = h("span", {}, statusBadge(v.status));
    const progText = h("span", { class: "hint", role: "status" }), prog = h("div", { class: "mk-prog", hidden: true }, h("div", { class: "meter" }, h("i")), progText);
    const showProg = () => {
      const j = C.jobs?.render || {}, line = ((j.log || []).at(-1) || "").replace(/^\d\d:\d\d /, ""), pct = /(\d+)%/.exec(line);
      prog.hidden = !j.name; prog.classList.toggle("det", !!pct); prog.style.setProperty("--v", pct ? pct[1] / 100 : 0); progText.textContent = line || "Rendering";
    };

    const bSave = h("button", { class: "btn", on: { click: () => C.act(bSave, async () => { v = await save(); drawChapters(); }, "Saved") } }, "Save");
    const bVoice = h("button", { class: "btn", on: { click: () => C.act(bVoice, async () => { await save(); const r = await C.tool("narrate_long_video", { id }); v = await C.tool("get_long_video", { id }); chapters.splice(0, chapters.length, ...v.chapters); drawChapters(); C.clear(status, statusBadge(v.status)); return r; }, "Chapters narrated") } }, "Narrate chapters");
    const bPrev = h("button", { class: "btn", on: { click: () => C.act(bPrev, async () => { await save(); const r = await C.tool("preview_long_video", { id }); C.clear(stills, ...r.stills.map((p) => h("img", { src: C.media(p, Date.now()), alt: "Preview frame" }))); }) } }, "Preview frames");
    const bRender = h("button", { class: "btn primary", on: { click: () => C.act(bRender, async () => { if (busy()) throw new Error("Another render is running. Wait for it to finish."); await save(); await C.tool("render_long_video", { id }); C.clear(status, statusBadge("rendering")); showProg(); }, "Rendering in the background") } }, C.icon("video_clip"), "Render MP4");
    const bThumb = h("button", { class: "btn", on: { click: () => C.act(bThumb, async () => { await save(); await C.tool("long_video_thumbnail", { id, text: thumbText.value || undefined }); v = await C.tool("get_long_video", { id }); showOut(v); }, "Thumbnail made") } }, "Make thumbnail");
    bar.tools(h("a", { class: "btn quiet", href: "#/long-videos" }, "All long videos"), bSave);
    ctx.on(async (e) => { if (!e) return showProg(); if (e.source === "Long videos" && /rendered/.test(e.text)) { v = await C.tool("get_long_video", { id }); showOut(v); C.clear(status, statusBadge(v.status)); } });

    C.clear(root, h("div", { class: "lv" },
      h("div", { class: "stack lg" },
        h("section", { class: "section" }, h("header", {}, h("h2", {}, "Outline")), f("Title", title), f("Outline", outline, "Write the whole story first, then split it into chapters below.")),
        h("section", { class: "section" }, h("header", {}, h("h2", {}, "Chapters"), total, h("div", { class: "tools" }, h("button", { class: "btn sm", on: { click: () => { chapters.push({ title: `Chapter ${chapters.length + 1}`, script: "", media: [] }); drawChapters(); } } }, C.icon("add", "sm"), "Add chapter"))), chBox),
        h("section", { class: "section" }, h("header", {}, h("h2", {}, "Preview frames"), h("div", { class: "tools" }, bPrev)), stills)),
      h("aside", { class: "lv-side", "aria-label": "Video" },
        player,
        h("div", { class: "lv-go" }, h("div", { class: "row", style: { justifyContent: "space-between" } }, h("b", {}, "Video"), status), bRender, prog, h("div", { class: "row" }, bVoice)),
        acc("Look and voice", false, f("Title cards", look), f("Voice engine", engine), f("Voice", voiceName, "Leave empty for the engine's default voice.")),
        acc("For YouTube", false, f("Description", desc), f("Thumbnail text", thumbText, "Star one word to make it yellow."), thumb, h("div", { class: "row" }, bThumb)))));
    showProg();
  }

  C.page({ id: "long-videos", group: "create", title: "Long videos", icon: "video_clip", order: 4, sub: "16:9 narrated videos for YouTube",
    render: (ctx) => (ctx.params.id ? editor(ctx, ctx.params.id) : list(ctx)) });
})();
