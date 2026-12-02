# Credits

Cliprione is built on these. Thank you.

| What | Source | Licence |
|---|---|---|
| Inter (UI font) | https://github.com/rsms/inter, via Fontsource | SIL Open Font License 1.1 |
| Space Grotesk (titles) | https://github.com/floriankarsten/space-grotesk, via Fontsource | SIL Open Font License 1.1 |
| JetBrains Mono (numbers, timecodes) | https://github.com/JetBrains/JetBrainsMono, via Fontsource | SIL Open Font License 1.1 |
| Fluent UI System Icons | https://github.com/microsoft/fluentui-system-icons | MIT |
| Electron | https://www.electronjs.org | MIT |
| electron-builder (installer) | https://www.electron.build | MIT |
| Playwright (Cliprione's own Chrome profiles) | https://playwright.dev | Apache-2.0 |
| yt-dlp (downloads) | https://github.com/yt-dlp/yt-dlp | Unlicense |
| ffmpeg (cuts, renders, audio) | https://ffmpeg.org | see note |
| faster-whisper (captions) | https://github.com/SYSTRAN/faster-whisper | MIT |
| kokoro-onnx (optional local voice) | https://github.com/thewh1teagle/kokoro-onnx | MIT; Kokoro model Apache-2.0 |
| edge-tts (Edge voices) | https://github.com/rany2/edge-tts | LGPL-3.0, installed by the user |

**ffmpeg:** Cliprione does not bundle ffmpeg. It calls the ffmpeg already on this PC's PATH. The build installed here
(for example Gyan.dev "full_build") is GPL-licensed; it stays a separate program the user installed, and its licence is its own.
A build that ships ffmpeg must use an LGPL build (for example BtbN `lgpl-shared`) next to its licence text.

The app icon and the sidebar mark are original to Cliprione.
Python libraries used at run time (numpy, Pillow, OpenCV, faster-whisper, requests, edge-tts, soundfile, cryptography)
are installed by the user and keep their own licences.

The style previews in `engine/styles/*/example.*` are rendered by Cliprione itself from its own styles.
Cliprione ships no sound effects or music.
