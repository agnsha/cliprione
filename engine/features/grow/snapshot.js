// Reads what is on screen as numbered lines. A number stays on its element while the document lives
// (kept in window.__cl), so "click 7" still means the same button after a scroll or a re-read.
() => {
  const cl = (window.__cl ||= { doc: Math.random().toString(36).slice(2), n: 0, ids: new WeakMap(), byNo: new Map() });
  const H = innerHeight, W = innerWidth;
  const INTER = 'a[href],button,input:not([type=hidden]),select,textarea,[contenteditable=""],[contenteditable="true"],' +
    '[role=button],[role=link],[role=tab],[role=menuitem],[role=menuitemcheckbox],[role=menuitemradio],[role=checkbox],' +
    '[role=radio],[role=switch],[role=option],[role=textbox],[role=combobox],[role=searchbox],[role=slider]';
  const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "HEAD", "META", "LINK"]);
  const clean = (s, n = 100) => { s = (s || "").replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n - 1) + "…" : s; };
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > H || r.right < 0 || r.left > W) return false;
    if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    return !el.closest('[aria-hidden="true"]');
  };
  const byIds = (ids) => clean(ids.split(/\s+/).map((i) => document.getElementById(i)?.innerText || "").join(" "));
  const label = (el) => clean(el.getAttribute("aria-label") || (el.getAttribute("aria-labelledby") && byIds(el.getAttribute("aria-labelledby")))
    || (el.labels && el.labels[0]?.innerText) || (el.tagName !== "INPUT" && el.tagName !== "TEXTAREA" && el.getAttribute("contenteditable") == null ? el.innerText : "")
    || el.querySelector?.("[aria-label]")?.getAttribute("aria-label") || el.querySelector?.("img[alt]")?.alt || el.querySelector?.("svg title")?.textContent
    || el.getAttribute("title") || el.getAttribute("placeholder") || el.getAttribute("aria-placeholder") || el.dataset?.placeholder
    || (el.tagName === "INPUT" && ["submit", "button"].includes(el.type) ? el.value : "") || el.getAttribute("name") || "");
  const role = (el) => {
    const r = el.getAttribute("role"), t = el.tagName;
    if (t === "INPUT") return { checkbox: "checkbox", radio: "radio", file: "file", submit: "button", button: "button", range: "slider" }[el.type] || "field";
    if (t === "TEXTAREA" || el.isContentEditable || ["textbox", "searchbox", "combobox"].includes(r)) return "field";
    if (t === "SELECT") return "select";
    if (r) return r;
    return t === "A" ? "link" : "button";
  };
  const state = (el, rl) => {
    const s = [];
    for (const a of ["pressed", "checked", "selected", "expanded"]) { const v = el.getAttribute("aria-" + a); if (v === "true") s.push(a); }
    if ((rl === "checkbox" || rl === "radio") && el.checked) s.push("checked");
    if (el.disabled || el.getAttribute("aria-disabled") === "true") s.push("disabled");
    return s.length ? ` (${[...new Set(s)].join(", ")})` : "";
  };
  Object.assign(cl, { label, role });
  const lines = [];
  const add = (key, line) => lines.length < 320 && lines.push([key, line]);
  let lastText = "";
  const walk = (node, inside) => {
    for (const el of node.children || []) {
      if (SKIP.has(el.tagName)) continue;
      const inter = !inside && el.matches(INTER);
      if (inter && shown(el)) {
        let no = cl.ids.get(el);
        if (!no) { no = ++cl.n; cl.ids.set(el, no); cl.byNo.set(no, new WeakRef(el)); }
        const rl = role(el);
        let line = `[${no}] ${rl} "${label(el) || "(no label)"}"`;
        if (rl === "field") { const v = el.isContentEditable ? el.innerText : el.value; line += v && v.trim() ? ` = "${clean(v, 80)}"` : " (empty)"; }
        if (rl === "select") line += ` = "${clean(el.selectedOptions?.[0]?.text || "", 40)}"`;
        if (rl === "link") { const h = el.getAttribute("href") || ""; if (h && !h.startsWith("javascript")) line += ` -> ${clean(h.replace(location.origin, ""), 80)}`; }
        add("#" + no, line + state(el, rl));
        lastText = "";
      } else if (!inside && el.tagName !== "svg") {
        let own = "";
        for (const c of el.childNodes) if (c.nodeType === 3) own += c.textContent;
        own = clean(own, 160);
        if (own && own !== lastText && shown(el)) { add("t:" + own, "- " + own); lastText = own; }
      }
      walk(el, inside || inter);
      if (el.shadowRoot) walk(el.shadowRoot, inside || inter);
    }
  };
  walk(document.body || document.documentElement, false);
  const se = document.scrollingElement || document.documentElement;
  return { doc: cl.doc, url: location.href, title: document.title, lines,
    scroll: `${Math.round(se.scrollTop)} of ${Math.max(0, se.scrollHeight - H)} px scrolled`,
    dialog: !!document.querySelector('[role=dialog]:not([aria-hidden=true]), dialog[open]') };
}
