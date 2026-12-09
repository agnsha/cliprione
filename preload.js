const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("cliprione", {
  openExternal: (url) => ipcRenderer.invoke("open-external", url),
  showFile: (p) => ipcRenderer.invoke("show-file", p),
  pickFile: (kind) => ipcRenderer.invoke("pick-file", kind),
  updateCheck: () => ipcRenderer.invoke("update-check"),
  updateDownload: () => ipcRenderer.invoke("update-download"),
  updateInstall: () => ipcRenderer.invoke("update-install"),
  onUpdateProgress: (fn) => ipcRenderer.on("update-progress", (_e, pct) => fn(pct)),
  setupRun: () => ipcRenderer.invoke("setup-run"),
  setupSkip: () => ipcRenderer.invoke("setup-skip"),
  onSetup: (fn) => { ipcRenderer.on("setup-log", (_e, l) => fn("log", l)); ipcRenderer.on("setup-step", (_e, s) => fn("step", s)); },
});
