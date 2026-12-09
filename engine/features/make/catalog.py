"""What Make knows without any renderer installed: the proven reel formats, the hook styles and the style catalogue.
Formats are structures (which beats, in what order, how long). Styles are looks; a preset (REN, DRAW) renders each one."""

HOOK_STYLES = {
    "outcome": {"name": "Outcome", "how": "Lead with the result, then show how it got there.",
                "template": "Watch how this ends: {topic}"},
    "pain": {"name": "Pain", "how": "Name a problem the viewer has right now.",
             "template": "If {topic} keeps going wrong for you, watch this"},
    "mistake": {"name": "Mistake", "how": "Call out a mistake most people make.",
                "template": "Everyone gets {topic} wrong. Here's how"},
    "gap": {"name": "Gap", "how": "Open a question the viewer needs answered.",
            "template": "Nobody talks about this part of {topic}"},
    "callout": {"name": "Callout", "how": "Name exactly who this is for.",
                "template": "If you're into {topic}, stop scrolling"},
    "myth": {"name": "Myth", "how": "Flip something people believe.",
             "template": "You've been told the wrong thing about {topic}"},
    "test": {"name": "Test", "how": "I tried it so you don't have to.",
             "template": "I tested {topic} so you don't have to"},
    "number": {"name": "Number", "how": "A number that promises a payoff.",
               "template": "{n} things about {topic} you didn't know"},
}


def _b(text, seconds, say=""):
    return {"text": text, "say": say, "seconds": seconds, "visual": "", "sfx": ""}


# Proven reel structures. Text in [brackets] says what goes in that beat; replace it before rendering.
FORMATS = {
    "story": {
        "name": "Story with a twist", "style": "story", "hook_style": "outcome", "length": [25, 35],
        "description": "Tease the ending, tell it fast, turn it at the twist, land the payoff.",
        "beats": [_b("[The ending, teased in one line]", 2.5), _b("[Who, where, what they wanted]", 5),
                  _b("[What went wrong or what they tried]", 6), _b("[The twist nobody saw coming]", 5),
                  _b("[What happened because of it]", 6), _b("[One question for the comments]", 3)],
        "caption": "{hook}. Would you have seen that coming?",
    },
    "list": {
        "name": "Counted list with a surprise", "style": "top5", "hook_style": "number", "length": [30, 40],
        "description": "Count down, keep each item short, save the surprise for number one.",
        "beats": [_b("[5 things about the topic, #1 is the surprise]", 2.5), _b("[#5: the one people know]", 5),
                  _b("[#4]", 5), _b("[#3]", 5), _b("[#2]", 5), _b("[#1: the surprise, with proof]", 7),
                  _b("[Which one did you know? Comment the number]", 3)],
        "caption": "{hook}. Which one did you already know?",
    },
    "versus": {
        "name": "Versus", "style": "versus", "hook_style": "test", "length": [25, 35],
        "description": "Same thing, two sides, round by round, then a verdict people argue about.",
        "beats": [_b("[A vs B: the same action on both]", 2.5), _b("[Round 1: what each side does]", 6),
                  _b("[Round 2]", 6), _b("[Round 3: the biggest difference]", 7), _b("[Verdict]", 4),
                  _b("[Which side wins for you?]", 3)],
        "caption": "{hook}. Which one wins?",
    },
    "myth": {
        "name": "Myth flip", "style": "myth", "hook_style": "myth", "length": [20, 30],
        "description": "State the belief, show why people fall for it, flip it with proof.",
        "beats": [_b("[The myth, said like a fact]", 2.5), _b("[Why everyone believes it]", 5),
                  _b("[The proof it's wrong: a number, a clip, a source]", 7), _b("[What is actually true]", 6),
                  _b("[What to do instead]", 4)],
        "caption": "{hook}. Did you believe this one?",
    },
    "test": {
        "name": "Test with numbers", "style": "stats", "hook_style": "test", "length": [25, 40],
        "description": "One test, measured the same way each time, with the numbers on screen.",
        "beats": [_b("[I tried X for N days / N times]", 2.5), _b("[How it was measured]", 5),
                  _b("[Result 1, with the number]", 6), _b("[Result 2, with the number]", 6),
                  _b("[Final number]", 6), _b("[Is it worth it? The verdict]", 4)],
        "caption": "{hook}. Would you try it?",
    },
    "proof": {
        "name": "Before / after", "style": "proof", "hook_style": "outcome", "length": [15, 25],
        "description": "Show the after first, then the before, then the one change that did it.",
        "beats": [_b("[The after, shown first]", 2.5), _b("[The before]", 4), _b("[The one change]", 5),
                  _b("[The after again, with the number that moved]", 5), _b("[How to do it yourself]", 3)],
        "caption": "{hook}. Save this for later.",
    },
    "pov": {
        "name": "POV", "style": "pov", "hook_style": "callout", "length": [8, 15],
        "description": "A POV line people recognise, one escalation, a punchline that loops.",
        "beats": [_b("[POV: the situation in one line]", 2.5), _b("[It gets worse]", 3.5),
                  _b("[The punchline]", 3), _b("[A last beat that loops to the start]", 2)],
        "caption": "{hook}",
    },
    "clip": {
        "name": "Stream clip", "style": "clip", "hook_style": "outcome", "length": [15, 35],
        "description": "The streamer's moment with a hook box, captions and credit. Voice from the clip itself.",
        "beats": [_b("[Hook box: what's about to happen]", 3), _b("[The moment]", 10),
                  _b("[The reaction]", 6), _b("[The payoff or the line everyone quotes]", 5)],
        "caption": "{hook}",
    },
    "quiz": {
        "name": "Guess what happened", "style": "quiz", "hook_style": "gap", "length": [15, 25],
        "description": "Set it up, stop, let them guess, reveal and explain.",
        "beats": [_b("[Guess what happens next]", 2.5), _b("[The setup]", 5), _b("[Pause: 3, 2, 1]", 3),
                  _b("[The reveal]", 4), _b("[Why it happened]", 5)],
        "caption": "{hook}. Did you guess it?",
    },
    "tip": {
        "name": "One tip", "style": "tips", "hook_style": "pain", "length": [15, 25],
        "description": "One problem, one fix, shown working, then a reason to save it.",
        "beats": [_b("[The problem, said the way the viewer says it]", 2.5), _b("[The fix in one line]", 4),
                  _b("[Show it, step by step]", 7), _b("[The result]", 4), _b("[Save this for later]", 2)],
        "caption": "{hook}. Save this so you don't lose it.",
    },
}


def _s(id, name, kind, description, fmt, sample, on=False, proven=False, aliases=()):
    return {"id": id, "name": name, "kind": kind, "description": description, "preset": id, "format": fmt,
            "sample": sample, "default_on": on, "track": "proven" if proven else "new", "aliases": list(aliases)}


# Every style in FEATURES.md. The preset id is the style id; aliases catch other spellings a renderer may use.
STYLES = [
    _s("clip", "Stream clip", "clip", "The streamer's facecam on top, gameplay below, word captions, a hook box.",
       "clip", "He did NOT expect chat to see that", on=True, proven=True, aliases=["kit", "stream_clip"]),
    _s("story", "Story", "text", "A narrated story with word captions over moving pictures.",
       "story", "She sold a paperclip and ended up with a house", on=True, proven=True),
    _s("list", "List", "text", "A counted list, one item per beat, the number big on screen.",
       "list", "5 details nobody noticed, number 1 is unreal", on=True, proven=True),
    _s("post", "Post card", "text", "A tweet or thread card that reads itself out line by line.",
       "story", "This post got him fired in 40 minutes", aliases=["tweet", "thread"]),
    _s("stats", "Stats", "text", "Numbers that count up on screen, one per beat.",
       "test", "1 video, 48 hours, 2.1 million views", on=True),
    _s("versus", "Versus", "text", "Two sides split on screen, round by round, then a winner.",
       "versus", "GTA 5 vs GTA 6: the same jump", on=True, proven=True, aliases=["vs", "free_vs_paid", "freepaid"]),
    _s("terminal", "Terminal", "text", "Text typed into a terminal; the log tells the story.",
       "test", "I let a script run my channel for a week"),
    _s("narrated", "Narrated post", "text", "A Reddit or greentext post read out over moving gameplay.",
       "story", "AITA for eating my roommate's lunch every day?", on=True, proven=True,
       aliases=["reddit", "greentext"]),
    _s("meme", "Meme panels", "text", "A meme told panel by panel with captions.",
       "pov", "Me explaining my plan to the group chat"),
    _s("slides", "Slides", "text", "Swipeable text slides, one point each.",
       "tip", "3 settings that doubled my views", aliases=["carousel"]),
    _s("chat", "Chat story", "text", "A text conversation that plays out bubble by bubble.",
       "story", "My landlord texted at 3am", on=True, aliases=["text_story"]),
    _s("quiz", "Quiz", "text", "Guess what happened: a timer, then the reveal.",
       "quiz", "Guess what happened next", on=True),
    _s("wyr", "Would you rather", "text", "Two options and the split of how people chose.",
       "versus", "Free rent or free food, forever?", aliases=["would_you_rather"]),
    _s("tier", "Tier list", "text", "Items dropped one by one into S to F rows.",
       "list", "Ranking every GTA main character", aliases=["tier_list", "tierlist"]),
    _s("myth", "Myth busted", "text", "The myth stamped on screen, then the truth with proof.",
       "myth", "Myth: posting more gets you more views", on=True, aliases=["myth_busted", "mythbusted"]),
    _s("scam", "Scam autopsy", "text", "A case file: the pitch, the trick, the red flags.",
       "story", "How a 'free phone' page takes your account", aliases=["scam_autopsy", "case"]),
    _s("tips", "One tip", "text", "One tip tutorial: the problem, the fix, the result.",
       "tip", "Stop cutting your clips like this", on=True, aliases=["tip"]),
    _s("top5", "Top 5 voiced", "text", "A voiced countdown with the reveal at number one.",
       "list", "Top 5 most expensive mistakes in gaming", on=True, proven=True, aliases=["top_5", "top5_voiced"]),
    _s("proof", "Before / after", "text", "Before and after, with the number that changed.",
       "proof", "My edit before and after one change", on=True, aliases=["before_after"]),
    _s("pov", "POV meme", "text", "A POV caption over a scene, the punchline at the end.",
       "pov", "POV: you finally find the rare spawn", on=True, aliases=["pov_meme"]),
    _s("speed", "Speed demo", "text", "A sped-up how-it's-done with a running timer.",
       "proof", "A full thumbnail in 30 seconds", aliases=["speed_demo"]),
    _s("series", "Series log", "text", "A day-by-day log with a running number.",
       "test", "Day 12 of letting viewers pick my build", aliases=["log"]),
    _s("vote", "Comment vote", "text", "A story where the comments choose what happens next, part by part.",
       "story", "You voted. Part 3: he opens the door", aliases=["comment_vote"]),
    _s("ask", "Ask the AI", "text", "A question typed to an AI and its answer built up on screen.",
       "quiz", "I asked an AI to plan a heist", aliases=["ask_ai"]),
    _s("screen", "Screen tutorial", "text", "A screen recording with zooms and step captions.",
       "tip", "The hidden setting nobody turns on", aliases=["screen_tutorial"]),
    _s("uimotion", "UI motion", "text", "Interface states that morph into each other.",
       "proof", "Watch this button turn into a whole app", aliases=["ui_motion"]),
    _s("dumb", "Dumb edit", "text", "Loud zooms, freeze frames and hits on one simple joke.",
       "pov", "He said 'trust me' one more time", aliases=["dumb_edit"]),
    _s("stickman", "Stickman", "drawn", "One or two stick figures act it out; versus mode for two.",
       "story", "Two guys, one parking spot", on=True),
    _s("blox", "Blox", "drawn", "Blocky 3D avatars act the story out.", "story", "Every player in a new lobby"),
    _s("diorama", "Diorama", "drawn", "A little 3D world that fills up beat by beat.",
       "list", "Building a town with $1 a day"),
    _s("cutaway", "Cutaway", "drawn", "A backyard cut open, with a running total on screen.",
       "test", "How much water is under your lawn"),
    _s("ps2", "PS2 cutscene", "drawn", "A low-poly cutscene, a hard cut on every line, console subtitles.",
       "story", "Mission briefing: steal the golf cart"),
    _s("ink", "Ink", "drawn", "Inked caricature cels with warm grain.", "story", "The landlord who never fixed anything"),
    _s("hose", "Rubber hose", "drawn", "A 1930s rubber hose cartoon with iris wipes and title cards.",
       "story", "Monday morning, 1932 edition", aliases=["rubber_hose"]),
    _s("pixel", "Pixel", "drawn", "A 16-bit scene with a text box, a choice menu and a HUD.",
       "quiz", "Choose your path: rent or food", aliases=["16bit"]),
    _s("tv", "CRT TV", "drawn", "Phosphor glow, scanlines and static between beats.",
       "pov", "Late-night TV in 1998", aliases=["crt"]),
    _s("lecture", "Lecture", "drawn", "A character in the corner while the board builds up.",
       "tip", "Why your phone battery dies in the cold"),
    _s("space", "Space what-if", "drawn", "Flat space scenes for what-if questions.",
       "quiz", "What if the Moon was gone tomorrow"),
    _s("duo", "Duo", "drawn", "A person asks, an AI character answers, the parts pinned on a board.",
       "quiz", "I asked the AI how to fix my sleep"),
    _s("toy", "Toy mascot", "drawn", "A 3D mascot presents it.", "tip", "Three ways to save $100 this month",
       aliases=["mascot"]),
    _s("survival", "Survival story", "drawn", "Day by day survival with supplies running down.",
       "test", "Day 1 with $0 in a new city", aliases=["survival_story"]),
    _s("whatif", "What if", "drawn", "A what-if question played out step by step.",
       "quiz", "What if you never slept again", aliases=["what_if"]),
    _s("quest", "Retro quest", "drawn", "A PS2 quest log, objectives ticking off.",
       "list", "Quest: get a job with no experience", aliases=["retro_quest"]),
    _s("money", "Cartoon money story", "drawn", "A cartoon money story with the balance always on screen.",
       "story", "He traded a paperclip up to a house", on=True, proven=True,
       aliases=["cartoon", "cartoon_money", "money_story"]),
]

# How much of the work goes to proven styles under each mix; the rest goes to the new ones.
MIX = {"proven": 0.8, "balanced": 0.6, "experimental": 0.3}
MUSIC = ["lofi", "ambient", "pulse", "none"]
SFX = ["whoosh", "hit", "pop", "riser", "click", "ding", "boom"]
STATUSES = ["draft", "needs_hook", "rendering", "rendered", "posted"]
SOURCE_KINDS = ["twitch", "kick", "youtube", "cc", "campaign", "original"]
PLATFORMS = ["instagram", "youtube", "tiktok", "x", "facebook", "threads", "pinterest", "other"]
CAMPAIGN_STATUS = ["active", "paused", "ended"]
SUBMISSION_STATUS = ["pending", "approved", "paid", "rejected"]
