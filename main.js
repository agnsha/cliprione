// Cliprione window: starts the local Python engine on a free 127.0.0.1 port with a one-time token, then shows the UI.
const { app, BrowserWindow, ipcMain, shell, nativeTheme, dialog } = require("electron");
const { spawn } = require("child_process");
const crypto = require("crypto");
const net = require("net");
const path = require("path");

let engine, win;
const token = crypto.randomBytes(24).toString("hex");
const fs = require("fs");
const { execFile } = require("child_process");
const engineDir = () => (app.isPackaged ? path.join(process.resourcesPath, "engine") : path.join(__dirname, "engine"));

// ---------- first-run setup: find or install Python 3.12, its libraries, ffmpeg and Chromium ----------
// winget installs land on PATH only for new processes, so add the usual folders to ours
const LA = process.env.LOCALAPPDATA || "";
const extraPath = [path.join(LA, "Microsoft", "WinGet", "Links"), path.join(LA, "Programs", "Python", "Python312"), path.join(LA, "Programs", "Python", "Python312", "Scripts")];
process.env.PATH = [...extraPath, process.env.PATH].join(path.delimiter);
let PY = "python";
const run = (cmd, args, opts = {}) => new Promise((ok) => {
  const p = spawn(cmd, args, { windowsHide: true, env: process.env, ...opts });
  let out = "";
  const log = (d) => { out += d; String(d).split(/\r?\n/).filter(Boolean).forEach((l) => win?.webContents.send("setup-log", l.slice(0, 200))); };
  p.stdout?.on("data", log); p.stderr?.on("data", log);
  p.on("error", (e) => ok({ code: -1, out: String(e) }));
  p.on("exit", (code) => ok({ code, out }));
});
const quiet = (cmd, args) => new Promise((ok) => execFile(cmd, args, { windowsHide: true, timeout: 20000 }, (e, so) => ok(e ? null : String(so))));
async function findPython() {
  for (const c of [path.join(LA, "Programs", "Python", "Python312", "python.exe"), "python", "py"]) {
    const v = await quiet(c, [...(c === "py" ? ["-3.12"] : []), "-c", "import sys;print(sys.executable, sys.version_info[:2]>=(3,10))"]);
    if (v && v.includes("True")) return v.trim().split(" True")[0];
  }
  return null;
}
const LIBS = "numpy,PIL,cv2,playwright,faster_whisper,requests,edge_tts,soundfile,cryptography,yt_dlp";
async function missing() {
  const py = await findPython();
  if (py) PY = py;
  const need = [];
  if (!py) need.push("python");
  if (!py || (await quiet(PY, ["-c", "import " + LIBS])) === null) need.push("libs");
  if ((await quiet("ffmpeg", ["-version"])) === null) need.push("ffmpeg");
  return need;
}
async function install() {
  const step = (id, state) => win?.webContents.send("setup-step", { id, state });
  const winget = (id) => run("winget", ["install", "-e", "--id", id, "--scope", "user", "--silent", "--accept-package-agreements", "--accept-source-agreements"]);
  let need = await missing();
  if (need.includes("python")) {
    step("python", "busy"); await winget("Python.Python.3.12");
    const py = await findPython();
    if (!py) { step("python", "fail"); return false; }
    PY = py; step("python", "done");
  } else step("python", "done");
  step("libs", "busy");
  await run(PY, ["-m", "pip", "install", "--disable-pip-version-check", "-r", path.join(engineDir(), "requirements.txt")]);
  await run(PY, ["-m", "playwright", "install", "chromium"]);
  step("libs", (await quiet(PY, ["-c", "import " + LIBS])) === null ? "fail" : "done");
  if ((await quiet("ffmpeg", ["-version"])) === null) { step("ffmpeg", "busy"); await winget("Gyan.FFmpeg"); }
  step("ffmpeg", (await quiet("ffmpeg", ["-version"])) === null ? "fail" : "done");
  need = await missing();
  return need.length === 0;
}
ipcMain.handle("setup-run", async () => {
  const ok = await install();
  if (ok) { await openApp(); return true; }
  return false;
});
// ---------- in-app updates from GitHub Releases (latest.yml), installed on restart ----------
const { autoUpdater } = require("electron-updater");
autoUpdater.autoDownload = false;
const newer = (a, b) => { const x = a.split(".").map(Number), y = b.split(".").map(Number); for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); return false; };
autoUpdater.on("download-progress", (p) => win?.webContents.send("update-progress", Math.round(p.percent)));
ipcMain.handle("update-check", async () => {
  const current = app.getVersion();
  if (!app.isPackaged) return { current, error: "Updates work in the installed app, not from source." };
  try {
    const r = await autoUpdater.checkForUpdates();
    const latest = r?.updateInfo?.version || current;
    return { current, latest, available: newer(latest, current), notes: String(r?.updateInfo?.releaseNotes || "").replace(/<[^>]+>/g, "").slice(0, 600) };
  } catch (e) { return { current, error: "Could not reach GitHub: " + e.message.split(String.fromCharCode(10))[0] }; }
});
ipcMain.handle("update-download", async () => { await autoUpdater.downloadUpdate(); return true; });
ipcMain.handle("update-install", () => { engine?.kill(); setImmediate(() => autoUpdater.quitAndInstall(true, true)); });
ipcMain.handle("setup-skip", () => openApp().then(() => true, (e) => String(e.message)));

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
    const dir = engineDir();
    const data = app.isPackaged ? { CLIPRIONE_DATA: path.join(app.getPath("userData"), "data") } : {}; // installed app: never write inside Program Files
    engine = spawn(PY, [path.join(dir, "app.py"), String(port), token, "--watch-stdin"], {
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

async function openApp() {
  if (engine && engine.exitCode === null) return;
  const port = await freePort();
  await startEngine(port);
  win.loadFile(path.join(__dirname, "ui", "index.html"), { query: { port: String(port), token } });
}

async function createWindow() {
  win = new BrowserWindow({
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
  const need = await missing();
  if (process.env.CLIPRIONE_SETUP) need.push(...process.env.CLIPRIONE_SETUP.split(",")); // test the setup screen
  if (need.length) return win.loadFile(path.join(__dirname, "ui", "setup.html"), { query: { need: need.join(",") } });
  await openApp();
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

Close Cliprione and open it again: it checks Python, its libraries and ffmpeg, and offers to install what is missing.`);
  app.quit();
});
app.on("window-all-closed", () => app.quit());
app.on("quit", () => engine && engine.kill());
