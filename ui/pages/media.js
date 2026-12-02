// media pages (Render owner): Voices.
(() => {
  const css = `
  .vc-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: var(--s-3); }
  .vc-card { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px var(--s-3); align-items: center; padding: var(--s-3) var(--s-4); border: 1px solid var(--line-2); border-radius: var(--r-2); background: var(--surface); text-align: left; cursor: pointer; }
  .vc-card:hover { border-color: var(--ink-3); }
  .vc-card[aria-pressed="true"] { border-color: var(--ink); box-shadow: inset 0 0 0 1px var(--ink); background: var(--surface-2); }
  .vc-card b { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .vc-card .m { grid-column: 1; color: var(--ink-2); font-size: 12.5px; }
  .vc-card .ic { grid-row: 1 / 3; grid-column: 2; color: var(--ink-2); }
  .vc-def { display: grid; grid-template-columns: minmax(0, 1fr) 220px auto; gap: var(--s-4); align-items: end; }
  @media (max-width: 1180px) { .vc-def { grid-template-columns: 1fr; } }`;

  async function voices(ctx) {
    if (!document.getElementById("css-voices")) document.head.append(C.h("style", { id: "css-voices" }, css));
    C.mk?.css();
    const { root } = ctx;
    root.append(C.h("div", { class: "skeleton", style: { height: "220px" } }));
    let data;
    try { data = await C.api("/api/voices"); } catch (e) { return C.clear(root, C.h("div", { class: "notice bad" }, C.icon("error_circle"), C.h("div", {}, "The voice list could not load: " + e.message))); }
    const def = { ...data.default };
    let engine = def.engine, picked = def.voice;
    const audio = C.h("audio", { controls: true, style: { width: "100%" }, "aria-label": "Voice sample" });
    const line = C.h("input", { class: "input", value: "Three things nobody tells you about saving money.", "aria-label": "Sample line" });
    const speed = C.h("input", { type: "range", min: 0.6, max: 1.6, step: 0.05, value: def.speed, "aria-label": "Speed" });
    const speedOut = C.h("span", { class: "num" }, Number(def.speed).toFixed(2) + "x");
    speed.addEventListener("input", () => (speedOut.textContent = Number(speed.value).toFixed(2) + "x"));
    const tabs = C.h("div", { class: "seg", role: "tablist", "aria-label": "Voice engine" });
    const list = C.h("div", { style: { maxHeight: "460px", overflowY: "auto", padding: "2px" } });
    const pickedOut = C.h("b", {});
    const words = C.h("p", { class: "hint" });

    const lists = { kokoro: data.kokoro || [], edge: data.edge || [], elevenlabs: data.elevenlabs || [] };
    const names = { kokoro: "Kokoro (this PC)", edge: "Edge (online)", elevenlabs: "ElevenLabs" };
    function drawTabs() {
      C.clear(tabs, ...Object.keys(names).map((k) => C.h("button", { role: "tab", "aria-selected": String(k === engine), on: { click: () => { engine = k; drawTabs(); drawList(); } } }, `${names[k]} · ${lists[k].length}`)));
    }
    function drawList() {
      const vs = lists[engine];
      pickedOut.textContent = `${picked} (${engine})`;
      if (!vs.length) return C.clear(list, C.h("div", { class: "empty", style: { padding: "24px 0" } }, C.h("h3", {}, "No voices here yet"),
        C.h("p", {}, engine === "elevenlabs" ? (data.elevenlabs_error || "Save your ElevenLabs key below to see your voices.") : "This engine is not reachable right now.")));
      C.clear(list, C.h("div", { class: "vc-grid" }, vs.map((v) => C.h("button", { class: "vc-card", "aria-pressed": String(v.id === picked && engine === def.engine), "aria-label": `Play ${v.name}, ${v.accent || ""} ${v.gender || ""}`, on: { click: (e) => play(e.currentTarget, v.id) } },
        C.h("b", {}, v.name), C.icon("play", "sm"), C.h("span", { class: "m" }, [v.accent, v.gender].filter(Boolean).join(" · "))))));
    }
    async function play(btn, id) {
      picked = id;
      pickedOut.textContent = `${picked} (${engine})`;
      list.querySelectorAll(".vc-card").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      const r = await C.act(btn, () => C.api("/api/voices/sample", { text: line.value, engine, voice: id, speed: Number(speed.value) }));
      if (!r) return;
      audio.src = C.media(r.path, r.duration);
      audio.play().catch(() => {});
      words.textContent = `${r.duration.toFixed(2)} s, ${r.words.length} words timed: ` + r.words.slice(0, 8).map((w) => `${w.w} ${w.start.toFixed(2)}`).join(" · ");
    }
    const save = C.h("button", { class: "btn primary", on: { click: (e) => C.act(e.currentTarget, async () => {
      const r = await C.api("/api/voices/default", { engine, voice: picked, speed: Number(speed.value) });
      Object.assign(def, r.default); drawList();
    }, "Default voice saved") } }, "Make default");

    const key = C.h("input", { class: "input", type: "password", autocomplete: "off", placeholder: data.has_key ? "Key saved (hidden). Paste a new one to replace it" : "Paste your ElevenLabs API key", "aria-label": "ElevenLabs API key" });
    const keyState = C.h("span", { class: "badge " + (data.has_key ? "ok" : "") }, data.has_key ? "Key saved" : "No key");
    const keyRow = C.h("div", { class: "row" },
      C.h("button", { class: "btn", on: { click: (e) => C.act(e.currentTarget, async () => { if (!key.value.trim()) throw new Error("Paste a key first"); await C.api("/api/voices/key", { key: key.value.trim() }); key.value = ""; C.refresh(); }, "Key saved, sealed with Windows") } }, C.icon("key", "sm"), "Save key"),
      C.h("button", { class: "btn", on: { click: (e) => C.act(e.currentTarget, async () => { const r = await C.api("/api/voices/test", {}); C.toast(`Key works: ${r.voices} voices`); }) } }, "Test key"),
      data.has_key ? C.h("button", { class: "btn quiet danger", on: { click: async (e) => { if (await C.confirm("Remove the ElevenLabs key?", "Reels set to ElevenLabs voices will stop rendering until a key is saved again.", "Remove key", true)) C.act(e.currentTarget, async () => { await C.api("/api/voices/key", { key: "" }); C.refresh(); }, "Key removed"); } } }, "Remove key") : null);

    drawTabs(); drawList();
    C.clear(root, C.h("div", { class: "stack lg" },
      C.h("section", { class: "section" }, C.h("header", {}, C.h("h2", {}, "Default voice")),
        C.h("p", { class: "muted" }, "Every voiced reel uses this unless the reel picks its own voice in Studio."),
        C.h("div", { class: "vc-def" },
          C.h("label", { class: "field" }, C.h("span", {}, "Sample line"), line),
          C.h("label", { class: "field" }, C.h("span", {}, "Speed ", speedOut), speed),
          save),
        C.h("p", {}, "Picked: ", pickedOut, C.h("span", { class: "hint" }, `  ·  default now ${def.voice} (${def.engine}) at ${Number(def.speed).toFixed(2)}x`)),
        audio, words),
      C.h("section", { class: "section" }, C.h("header", {}, C.h("h2", {}, "Voices"), C.h("div", { class: "tools" }, tabs)),
        C.h("p", { class: "hint" }, "Pick a voice to hear the sample line. Kokoro runs on this PC; Edge needs the internet; ElevenLabs uses your key and your credits."), list),
      C.h("details", { class: "mk-sec", open: !data.has_key && engine === "elevenlabs" }, C.h("summary", {}, "ElevenLabs key ", keyState), C.h("div", { class: "bd" },
        C.h("p", { class: "muted" }, "Stored encrypted with Windows (DPAPI) for this Windows user, never shown again and never logged."),
        C.h("label", { class: "field", style: { maxWidth: "560px" } }, C.h("span", {}, "API key"), key), keyRow))));
  }

  C.page({ id: "voices", group: "create", title: "Voices", icon: "speaker_2", order: 6, sub: "The voice reels speak with", render: voices });
})();
