<p align="center"><img src="build/icon.png" width="88" alt=""></p>
<h1 align="center">Cliprione</h1>
<p align="center"><b>Paste a stream link. Get a captioned 9:16 reel. Post it everywhere.</b><br>
A Windows app for clippers and small creators, with your AI app (Claude Code, Codex, Cursor…) doing the busy work through local tools.</p>

<p align="center"><img src="docs/studio.png" width="860" alt="Studio: clip a stream, write a reel or let the AI make it"></p>

## What it does

- **Clip a stream in one step.** Paste a Twitch, Kick or YouTube link. Cliprione downloads the moment, finds the webcam, puts it on top of the gameplay, writes word-by-word captions and a hook, and credits the streamer.
- **44 reel styles, each with a live preview.** Story, list, versus, myth-flip, stats, chat, stickman, pixel, PS2 cutscene and more. Hover a card to watch it.
- **A reel checker built from real numbers.** `check_reel` measures every render: length, voice at 0.0 s, no silence over 1 s, loudness near -14 LUFS, movement on frame 0, no still picture over 3 s. You get pass / warn / fail with the fix, plus a contact sheet.
- **Post to 7 platforms** (Instagram, YouTube Shorts, TikTok, X, Facebook, Threads, Pinterest) from Cliprione's own browser profiles, inside daily limits you set. Your everyday Chrome is never touched.
- **Autopilot.** Pick runs per day; your AI app plans each run from your brief, today's trends and the results so far, then makes, checks, posts and engages.
- **It learns.** Rate posts, set rules and topics, and the brief updates from your ratings and 24-hour numbers.
- **Discover.** Daily viral Shorts per niche, paid clipping campaigns (Content Rewards, Whop), and reference videos measured for cut rate, pace, colour and loudness. Import a whole folder at once.
- **110+ tools over MCP.** Connect Claude Code, Codex, Cursor, Gemini CLI, OpenCode or Copilot CLI on the Settings > Connect tab.

<p align="center"><img src="docs/examples.png" width="860" alt="Examples: one playing preview per style"></p>

## Install

Windows 10 or 11 and Google Chrome. That's it: the first time you open Cliprione it checks for Python 3.12, its libraries and ffmpeg, and installs whatever is missing with one click (winget and pip, per-user, no admin). Optional: an AI app such as [Claude Code](https://claude.com/claude-code) for the assistant and autopilot.

Then either grab the installer from Releases, or run from source:

```powershell
git clone https://github.com/agnsha/cliprione
cd cliprione
npm install
npm start
```

`npm run dist` builds `dist/Cliprione Setup <version>.exe`. It is unsigned, so SmartScreen asks once.

Settings > Help checks ffmpeg, yt-dlp, Chrome, voices, AI apps and disk space and says what to fix.

## First run

Home starts with one step: make your first reel. The sidebar shows five places (Home, Make, My reels, Post, Settings); **Show all tools** under them opens autopilot, trends, learning and the rest.

`Ctrl+K` jumps to any page or action.

<p align="center"><img src="docs/styles-dark.png" width="860" alt="Styles in dark mode"></p>

## Sounds, music and voices

Cliprione ships **no** sound effects or music. Point it at your own folders in Settings > Folders and it sorts the files into whoosh, hit, pop, riser and the rest. Use only sounds and music you have the rights to.

Voices: Edge voices work out of the box. The free local Kokoro voice needs `pip install kokoro-onnx` and its two model files (Settings > Help says where). ElevenLabs works with your own key.

## Use it fairly

- Reposts are limited to stream clips with credit, Creative Commons videos with credit, and campaign videos you are paid to post. Do not re-upload other people's work.
- Automated posting and engagement can break a platform's terms. The limits are yours to set; keep them human. You are responsible for your accounts.
- The engine listens on 127.0.0.1 only, with a one-time token. API keys are encrypted with Windows DPAPI.

## How it is built

- `main.js`, `preload.js`: the Electron window. It starts the engine on a free local port.
- `engine/`: Python. `hub.py` (storage, routes, tools, jobs, feed), `app.py` (entry), `features/<module>/`, `kit/` (the clip renderer), `styles/` (one HTML style per folder, rendered frame by frame), `mcp_server.py` (the MCP bridge).
- `ui/`: plain JS pages on a small shell (`core.js`, `css/`). No framework.
- `tools/dev.py`: run the engine on a scratch data folder and screenshot any page.

Your data lives in `%APPDATA%\Cliprione\data` (installed) or `data/` (from source).

## Credits and licence

MIT. Fonts, icons and tools are listed in [CREDITS.md](CREDITS.md).
