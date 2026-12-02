// Cliprione window: starts the local Python engine on a free 127.0.0.1 port with a one-time token, then shows the UI.
const { app, BrowserWindow, ipcMain, shell, nativeTheme, dialog } = require("electron");
const { spawn } = require("child_process");
const crypto = require("crypto");
const net = require("net");
const path = require("path");

let engine;
const token = crypto.randomBytes(24).toString("hex");

function freePort() {
  return new Promise((ok) => {
    const s = net.createServer().listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => ok(port));
    });
  });
}

function startEngine(port) {
  return new Promise((ok, fail) => {
    const dir = app.isPackaged ? path.join(process.resourcesPath, "engine") : path.join(__dirname, "engine");
    const data = app.isPackaged ? { CLIPRIONE_DATA: path.join(app.getPath("userData"), "data") } : {}; // installed app: never write inside Program Files
    engine = spawn("python", [path.join(dir, "app.py"), String(port), token, "--watch-stdin"], {
      cwd: dir,
      windowsHide: true,
      env: { ...process.env, PYTHONIOENCODING: "utf-8", ...data },
    });
    engine.stdout.on("data", (d) => String(d).includes("ready") && ok());
    engine.stderr.on("data", (d) => process.stderr.write(d));
    engine.on("error", (e) => fail(new Error("python was not found: " + e.message)));
    engine.on("exit", (code) => fail(new Error("engine stopped: " + code)));
  });
}

const overlay = () => ({ color: "#00000000", symbolColor: nativeTheme.shouldUseDarkColors ? "#ECEDEF" : "#16181D", height: 40 });

async function createWindow() {
  const port = await freePort();
  await startEngine(port);
  const win = new BrowserWindow({
    width: 1360,
    height: 860,
    minWidth: 960,
    minHeight: 620,
    title: "Cliprione",
    backgroundColor: "#00000000",
    backgroundMaterial: "mica", // Windows 11 22H2+; older Windows shows the solid fallback in the CSS
    titleBarStyle: "hidden",
    titleBarOverlay: overlay(),
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, sandbox: true },
  });
  nativeTheme.on("updated", () => win.setTitleBarOverlay(overlay()));
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", (e) => e.preventDefault());
  win.loadFile(path.join(__dirname, "ui", "index.html"), { query: { port: String(port), token } });
}

ipcMain.handle("open-external", (_e, url) => {
  if (typeof url === "string" && /^https:\/\/[^\s]+$/.test(url)) shell.openExternal(url);
});
ipcMain.handle("show-file", (_e, p) => typeof p === "string" && shell.showItemInFolder(p));
ipcMain.handle("pick-file", async (_e, kind) => {
  const filters = { video: [{ name: "Videos", extensions: ["mp4", "mov", "mkv", "webm"] }],
    image: [{ name: "Images", extensions: ["png", "jpg", "jpeg", "webp"] }],
    audio: [{ name: "Audio", extensions: ["mp3", "wav", "ogg", "m4a"] }] }[kind] || [];
  const r = await dialog.showOpenDialog({ properties: [kind === "folder" ? "openDirectory" : "openFile"], filters });
  return r.canceled ? null : r.filePaths[0];
});

if (!app.requestSingleInstanceLock()) app.exit(0); // one engine writing the data folder, never two
app.on("second-instance", () => BrowserWindow.getAllWindows()[0]?.focus());
app.whenReady().then(createWindow).catch((e) => {
  console.error(e);
  dialog.showErrorBox("Cliprione could not start", `${e.message}

Cliprione needs Python 3.12 on PATH with its packages (see README.md).`);
  app.quit();
});
app.on("window-all-closed", () => app.quit());
app.on("quit", () => engine && engine.kill());
