const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("cliprione", {
  openExternal: (url) => ipcRenderer.invoke("open-external", url),
  showFile: (p) => ipcRenderer.invoke("show-file", p),
  pickFile: (kind) => ipcRenderer.invoke("pick-file", kind),
});
