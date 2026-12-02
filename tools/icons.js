// Copy Fluent UI System Icons (MIT) into ui/icons by name:  node tools/icons.js home video_clip settings
// Names are Fluent's (https://github.com/microsoft/fluentui-system-icons), 20px regular style.
const fs = require("fs"), path = require("path");
const src = path.join(__dirname, "..", "node_modules", "@fluentui", "svg-icons", "icons");
const dst = path.join(__dirname, "..", "ui", "icons");
fs.mkdirSync(dst, { recursive: true });
let bad = 0;
for (const n of process.argv.slice(2)) {
  const f = path.join(src, `${n}_20_regular.svg`);
  if (fs.existsSync(f)) fs.copyFileSync(f, path.join(dst, `${n}.svg`));
  else { console.error(`no Fluent icon "${n}"`); bad++; }
}
process.exit(bad ? 1 : 0);
