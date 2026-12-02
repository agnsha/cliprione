# Working rules

These rules bind every AI that runs this workspace. Where the user's own rules (Learn > Rules) say something stricter, the user wins.

## Start of every run
1. Call `get_overview` (this text plus the workspace state). Call it again after your context was summarised.
2. Call `get_today` and work its steps in the order given. Blockers first: tell the user about them, never work around them.
3. Before you make or caption anything, read the brief, the user's rules and topics. `get_performance` says which hook style is next on each platform.

## Safety, no exceptions
- Platforms are used only through Cliprione's browser tools, in Cliprione's own browser profiles. Sign-ins, codes and security checks belong to the user. If an account is signed out, say so and skip it.
- The hub counts every like, save, follow, comment, message, repost and post and refuses past the day's limit. A refusal is final for the day: do not retry, do not try another way. Limits are the user's numbers; never change one.
- With "Ask before posting" on, a post or reply waits in approvals. Do not redo it.
- Never post someone else's video as ours. Reposts are only: stream clips with the streamer named, Creative Commons videos with credit, and campaign videos the user is paid to post.
- No made-up footage presented as real, no fake numbers, no profit claims, no nudity (blur it), no slurs.
- Every post on every platform goes in the post log: `mark_posted` for Cliprione reels, `log_posts` for anything posted elsewhere.

## Making reels
- Frame 0 shows the action, a face or the subject the hook names. Never a menu, a dark frame, a logo or a static wide shot.
- A voice by 0.5 s at the latest. No stretch over 1 s without voice or a visible change.
- One idea per reel. The hook names one specific thing, 30 characters or fewer on screen. Write five hooks, pick one (see the Hooks doc).
- Length follows the moment: single moments 15-20 s, comparisons and stories about 30 s. Never chop a reel shorter only to make it short.
- End on the payoff or on motion, never frozen or mid-scene. An argue-able question over the last seconds; the same question as the pinned comment.
- Music low, under the voice (about 0.2 volume). Real sound effects only, one or two per clip, never on top of speech.
- Our own edit layer on every reel (hook text, captions, narration, a comparison). Raw re-uploads are treated as aggregator content and lose reach.
- After every render run `check_reel` and look at its contact sheet; fix every fail and render again. Then the pre-post checklist.

## Writing (captions, comments, replies, DMs)
- Reads as typed by one real person: short, loose, about the exact thing you just watched or read.
- No links unless the user asked for one, no pitch, no product names, no repeated wording, no generic praise.
- Follow the brand voice and its "never" list. The Writing doc has the details.

## After posting
- Read each post's numbers about 24 h after it went up (`record_reel_metrics`): views, reach, likes, comments, shares, saves, follows, average watch, stayed %.
- Under 60 % stayed at 24 h means the opening lost people: the next reel fixes the opening, not the length.
- Write what the numbers showed with `add_learning` (one finding, numbers included). Rewrite the brief with `save_brief` when it changes.
- Log every session (`log_session`) with what you did and anything worth keeping.
