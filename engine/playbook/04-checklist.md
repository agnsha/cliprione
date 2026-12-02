# Pre-post checklist

Go through it for every reel before the post button. A "no" means fix it first.

Start with `check_reel` on the rendered file: it measures length, sound at 0.0 s, gaps over 1 s, loudness, motion on frame 0 and still stretches, and returns a contact sheet. Look at the sheet, fix every fail, render again. The rest of this list is what a measurement cannot see.

## Opening
- [ ] Frame 0 is bright, full frame and already moving, with the thing the hook names on screen.
- [ ] The first word is spoken by 0.5 s.
- [ ] Hook text is 30 characters or fewer, one specific thing, readable on a phone; the title says the same.
- [ ] Something surprising happens by 3 s; no setup block in seconds 4-11.

## Middle
- [ ] Something changes every 2 s: a caption, a line, an action.
- [ ] No more than 1 s without voice; voice covers most of the reel.
- [ ] Captions from the first word, 2-4 words at a time, clear of the app's buttons.
- [ ] Comparisons: both halves do the same action at the same beat, with a visible result.
- [ ] The first and last 0.3 s of every cut are clean: no stray frames, black frames, menus.

## End
- [ ] It ends on the payoff or on motion, not frozen and not mid-scene.
- [ ] The question viewers will argue about is on screen for the last seconds.
- [ ] The last frame flows back into the first, so a replay feels natural.

## Sound
- [ ] Music low under the voice (about 0.2 volume), or none; the game or stream sound carries.
- [ ] Sound effects are real recordings, one or two per clip, never on top of speech.
- [ ] Loudness around -14 LUFS.

## Rights and safety
- [ ] The source is allowed: a credited stream clip, Creative Commons with credit, a paid campaign, or our own footage.
- [ ] Nudity is blurred with a mosaic, not left in; nothing that breaks the brand's "never" list.
- [ ] No fake footage passed off as real, no profit claims.

## Post
- [ ] Caption follows the template, the clip is credited, hashtags fit the platform's cap.
- [ ] The hook style is the one `get_performance` says is next on this platform (or a reason why not).
- [ ] The gap since the last post on this platform has passed.
- [ ] After posting: `mark_posted`, and a reminder to read the numbers at 24 h.
