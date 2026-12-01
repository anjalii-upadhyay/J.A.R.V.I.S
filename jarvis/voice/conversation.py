# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L82-83 def _words
# L86-88 def is_invitation
# L91-121 def classify_turn: What to do with what was just said:
# L124-126 def _ends_with_phrase
# L134-142 def strip_murmurs: Drop "mm-hmm" and "um" from the very start and end of what was heard.
# L145-153 def merge_turns: Join an unfinished turn with what came next, so the model sees one sent…
# L156-159 def pick: A random choice that avoids repeating the last one.
# L162 --- waking up and going to sleep ---
# L187-188 def _letters
# L191-195 def _sounds_like_name
# L198-228 def wake_phrase: If `text` calls Jarvis ("Hey Jarvis", "Wake up Jarvis", "Okay, hey Jerv…
# L231-252 def heard_name: How the recognizer wrote "Jarvis" when you read `sentence` (a line cont…
# L255-257 def is_sleep_request: "Go to sleep", "that's all", "goodbye": you are done for now (only when…
# ==== END FILE MAP ====
"""Human-style turn taking: telling a finished sentence from one that is still going, and what to say between.

People do not answer the moment you go quiet. If you trail off after "and so I was thinking that we could...",
they wait. If you say "can I ask you something?", they say "sure, go ahead". While you tell a long story they
murmur "mm-hmm" and "right". This module holds the rules for that. It only looks at text, so it is quick, and
it is deliberately simple: when in doubt it treats a turn as finished, so Jarvis never goes silent on a real
question.
"""

import difflib
import random
import re

# Words a sentence cannot end on: if you stop after one of these you are mid-thought.
STRONG_HANGING = frozenset(
    "and but or nor because cause cuz if unless although though whether when while whenever which who whom whose "
    "whereas of the a an my your his her its their our some any every each um uh uhm er erm hmm".split()
)
# Words that can end a sentence ("I think so.") but usually don't when there is no full stop after them.
WEAK_HANGING = frozenset(
    "so to for with about in on at by from like that this then is are was were will would could should can have has "
    "had do does did not just really also plus as than into onto since until".split()
)
# Openers that promise more and never end a sentence, even if the recognizer adds a full stop after them.
STRONG_PHRASES = ("first of all", "the thing is", "the point is", "what i mean is")
# Phrases that can end a sentence ("Thanks, by the way.") but usually do not when there is no full stop.
WEAK_PHRASES = (
    "kind of", "sort of", "you know", "i mean", "as well as", "in order to", "going to", "want to", "to be honest",
    "by the way", "on top of that", "let me think", "let me see", "hold on", "at the same time", "as a matter of fact",
    "most of all",
)  # fmt: skip
# If the recognizer is this unsure of the very last word, it was probably cut off in the middle of it
# ("the" heard as "they?"). In testing, finished sentences never scored below 0.87 on their last word.
LOW_CONFIDENCE = 0.6

OPENING_WORDS = frozenset("i so and but well okay ok also then because like the a my".split())
NOISE_WORDS = frozenset("mm mmm mhm hmm uh um uhm er erm ah oh huh".split())

# "Can I ask you something?" and similar: a complete sentence that only opens the door.
_INVITATION = re.compile(
    r"\b("
    r"(can|could|may|might|let) (i|me) (just )?(ask|tell|say|run|bounce|talk)( you)?( something| a question| one thing| about)?"
    r"|i (want|wanna|need|have|got|'d like) to (ask|tell|talk|say|run)( you)?( something| about)?"
    r"|i (have|got) (a|one) (quick )?(question|thing)"
    r"|i have something to (ask|tell|say)"
    r"|quick question|guess what|you know what|listen"
    r")\b"
)

INVITE_REPLIES = (
    "Sure, go ahead.",
    "Of course. I'm listening.",
    "Go on, I'm all ears.",
    "Ask away.",
    "Okay, shoot.",
)
NUDGES = (
    "Mm-hmm, go on.",
    "I'm listening, go ahead.",
    "Yes? Go ahead.",
    "Take your time, I'm here.",
)
# Quiet little sounds while you are talking: prepared audio, played at low volume.
BACKCHANNELS = ("Mm-hmm.", "Yeah.", "I see.", "Uh-huh.")


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def is_invitation(text: str) -> bool:
    lowered = text.lower()
    return len(_words(lowered)) <= 12 and bool(_INVITATION.search(lowered))


def classify_turn(text: str, last_word_probability: float | None = None) -> str:
    """What to do with what was just said:

    "noise"       only a murmur such as "hmm" or "uh-huh": ignore it and keep listening
    "invite"      "can I ask you something?": answer "go ahead" without asking the model
    "incomplete"  you stopped mid-thought: wait for the rest
    "complete"    answer it

    `last_word_probability` is how sure the recognizer was about the final word, when it is known.
    """
    stripped = text.strip()
    words = _words(stripped)
    if not words or all(word in NOISE_WORDS for word in words):
        return "noise"
    if last_word_probability is not None and last_word_probability < LOW_CONFIDENCE and len(words) >= 3:
        return "incomplete"  # a shaky last word: the sentence was probably cut off mid-word
    if stripped.endswith(("?", "!")):
        return "invite" if is_invitation(stripped) else "complete"
    if is_invitation(stripped):
        return "invite"
    if stripped.endswith(("...", "…", ",", ";", ":", "—", "-")):
        return "incomplete"
    if len(words) == 1 and words[0] in OPENING_WORDS:
        return "incomplete"  # "I", "so", "and": the start of a sentence, not a sentence
    last = words[-1]
    has_full_stop = stripped.endswith(".")
    if last in STRONG_HANGING or _ends_with_phrase(words, STRONG_PHRASES):
        return "incomplete"
    if not has_full_stop and (last in WEAK_HANGING or _ends_with_phrase(words, WEAK_PHRASES)):
        return "incomplete"
    return "complete"


def _ends_with_phrase(words: list[str], phrases: tuple[str, ...]) -> bool:
    joined = " ".join(words)
    return any(joined == phrase or joined.endswith(" " + phrase) for phrase in phrases)


_MURMURS = r"(?:mm+|mhm|hmm+|uh|um|uhm|er|erm|huh)"
_LEADING_MURMURS = re.compile(rf"^(?:{_MURMURS}\b[\s,.\-!?…]*)+", re.IGNORECASE)
_TRAILING_MURMURS = re.compile(rf"(?:[\s,.\-!?…]+{_MURMURS}\b)+[\s.!?…]*$", re.IGNORECASE)


def strip_murmurs(text: str) -> str:
    """Drop "mm-hmm" and "um" from the very start and end of what was heard.

    On a phone speaker, Jarvis's own quiet "mm-hmm" can leak back into the microphone, and people say "um"
    before a thought. Neither belongs in the question that is sent on.
    """
    text = _LEADING_MURMURS.sub("", text.strip())
    text = _TRAILING_MURMURS.sub("", text)
    return text.strip()


def merge_turns(held: str, new: str) -> str:
    """Join an unfinished turn with what came next, so the model sees one sentence."""
    held = re.sub(r"[\s.…,;:—-]+$", "", held.strip())
    new = new.strip()
    if not held:
        return new
    if not new:
        return held
    return f"{held} {new}"


def pick(options: tuple[str, ...], avoid: str | None = None) -> str:
    """A random choice that avoids repeating the last one."""
    choices = [option for option in options if option != avoid] or list(options)
    return random.choice(choices)


# --- waking up and going to sleep ----------------------------------------------------------------------------
# Asleep, Jarvis only listens for its name. Speech recognition often mishears "Jarvis", so after a greeting
# ("hey", "hi", "ok", "wake up") any word that sounds close enough counts ("Jervis", "Jaris", "Travis", even
# "Jar vis" split in two). Without a greeting only the usual spellings count, at the very start ("Jarvis, ...").
NAME_SPELLINGS = frozenset(
    "jarvis jarvas jarves jervis javis jarvish jarviss garvis charvis jarbis jarwis jaarvis jarvees".split()
)
_GREETINGS = frozenset("hey hi hello hallo ok okay yo oi hay hei".split())
_WEAK_GREETINGS = frozenset("a oh eh".split())  # how "hey" is sometimes heard, but common words: exact name only
_WAKE_UPS = (("wake", "up"), ("wakey", "wakey"), ("good", "morning"))
_TOKEN = re.compile(r"[A-Za-z']+")
WAKE_REPLIES = ("Yes?", "I'm here.", "At your service.", "You rang?", "Yep, listening.")
_SLEEP = re.compile(
    r"^\W*(?:(?:ok(?:ay)?|alright|thanks?|thank you)\W+)*(?:(?:you can |please )?go (?:back )?to sleep|sleep now|"
    r"stop listening|that'?s all|that is all|that'?ll be all|good ?night|bye|goodbye|see you(?: later)?|"
    r"i'?m done|we'?re done|nothing else)(?:\W+(?:for now|jarvis|thanks?|thank you))*\W*$",
    re.IGNORECASE,
)
SLEEP_REPLIES = (
    "Okay. Say my name when you need me.",
    "Going quiet. Just say \"Hey Jarvis\".",
    "Alright, I'll be here.",
)


def _letters(word: str) -> str:
    return re.sub(r"[^a-z]", "", word.lower())


def _sounds_like_name(word: str, strict: bool = False, learned: frozenset[str] = frozenset()) -> bool:
    letters = _letters(word)
    return letters in NAME_SPELLINGS or letters in learned or (
        not strict and len(letters) >= 4 and difflib.SequenceMatcher(None, letters, "jarvis").ratio() >= 0.6
    )


def wake_phrase(text: str, learned: frozenset[str] = frozenset()) -> str | None:
    """If `text` calls Jarvis ("Hey Jarvis", "Wake up Jarvis", "Okay, hey Jervis", "Jarvis, ..."), return whatever
    followed the name (often empty, sometimes a whole request). Return None when Jarvis was not called.

    `learned` holds the ways the recognizer wrote the name in your voice while you set up your voice print
    ("darling", say): those count exactly like "Jarvis"."""
    text = text.strip()
    tokens = list(_TOKEN.finditer(text))
    words = [_letters(token.group()) for token in tokens]
    name_end = None
    if words and (words[0] in NAME_SPELLINGS or words[0] in learned):
        name_end = tokens[0].end()
    else:
        for index in range(min(3, len(words))):  # the greeting may come after a word or two ("okay so hey ...")
            after = None
            strict = words[index] in _WEAK_GREETINGS
            if words[index] in _GREETINGS or strict:
                after = index + 1
            elif tuple(words[index:index + 2]) in _WAKE_UPS:
                after = index + 2
            if after is None or after >= len(words):
                continue
            if _sounds_like_name(words[after], strict, learned):
                name_end = tokens[after].end()
            elif after + 1 < len(words) and _sounds_like_name(words[after] + words[after + 1], strict, learned):
                name_end = tokens[after + 1].end()  # "Jar vis"
            if name_end is not None:
                break
    if name_end is None:
        return None
    return text[name_end:].lstrip(" ,.!?…:;-").strip()


def heard_name(heard: str, sentence: str) -> str | None:
    """How the recognizer wrote "Jarvis" when you read `sentence` (a line containing the name), if it wrote it
    as something that would not already count as the name. Found by position: the words around the name must
    match the line ("Hey <name>, open ..."), so a garbled reading teaches nothing."""
    expected = [_letters(token.group()) for token in _TOKEN.finditer(sentence)]
    got = [_letters(token.group()) for token in _TOKEN.finditer(heard)]
    if "jarvis" not in expected:
        return None
    index = expected.index("jarvis")
    if index > 0 and (index > len(got) or not (got[index - 1] == expected[index - 1] or got[index - 1] in _GREETINGS)):
        return None
    after = expected[index + 1] if index + 1 < len(expected) else None
    for width in (1, 2):  # the name may come out as one word or two ("jar vis")
        if index + width > len(got) or (after is not None and (index + width >= len(got) or got[index + width] != after)):
            continue
        candidate = "".join(got[index:index + width])
        if len(candidate) < 3 or candidate in NAME_SPELLINGS:
            return None
        if wake_phrase(f"hey {candidate}") is not None:
            return None  # already close enough to count
        return candidate
    return None


def is_sleep_request(text: str) -> bool:
    """"Go to sleep", "that's all", "goodbye": you are done for now (only when that is all you said)."""
    return len(_words(text)) <= 8 and _SLEEP.match(text.strip()) is not None
