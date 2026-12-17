"""File:      nahuatl.py
Location:  cicero_app_v10/languages/nahuatl.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-11
Version:   10.1.0

The Classical Nahuatl profile: everything about Nahuatl in one place. Edit freely; nothing
else in the app has to change. See languages/__init__.py for what a profile provides.

Spelling: traditional colonial spelling, with macrons for long vowels (ā ē ī ō) and h for the
glottal stop (saltillo), as in the grammars of Carochi and Andrews:
  c/qu     k            (c before e/i: s)          z, ç   s
  cu/qu    kw before a vowel ("cuāuhtli")            hu, uh w ("huēyi", "cuāuhtli")
  tz       ts                                        tl     one sound, written as t + l here
  x        sh ("xōchitl" = SHOH-chitl)               ch     ch as in English
  ll       l (held a little longer)                  y      English y
  h        the glottal stop (saltillo), a catch in the throat
  vowels   a e i o, long with a macron; there is no separate u vowel (o covers it)

Comparing sounds, first version: tl is compared as t + l (the recognizer may hear the
lateral 'tɬ' as t + ɬ, and ɬ counts as l), and the glottal stop counts as h.

Last modified: 2026-12-11 (10.1.0: ElevenLabs voices: ElevenLabs has no Nahuatl, so it reads the same
                           respelled text with Spanish pronunciation)
Earlier:       2026-10-23 (v5.1: writing rules ask for short, plain sentences with everyday words,
                           where invented words are least likely)
Earlier:       2026-10-23 (new in v5; first version, to be tuned by ear)
"""
import re
import unicodedata

from cicero_listen import pronounce as _p

name = "Nahuatl"
reply_name = "Classical Nahuatl"
standard = "Classical Nahuatl pronunciation"
standard_short = "Classical"

# ---------- Language models (asked through common.llm_chat) ----------
# From the round-trip tests (nahuatl_test.py, 2026-10-23): the gpt-4o family is useless for
# Nahuatl; gpt-5.6-luna at low effort is good, about 7 s per reply and about 0.1 cent.
chat_model = {"model": "gpt-5.6-luna", "effort": "low"}     # the character's replies
check_model = {"model": "gpt-5.6-luna", "effort": "low"}    # grammar check + matching sounds to words

# ---------- Comparing sounds ----------
# Start from the shared table of variants; merge vowel qualities that do not change meaning
# in Nahuatl, the glottal stop into h, the lateral of tl into l, and voiceless w into w.
_MERGE = {"ɛ": "e", "ɪ": "i", "ɔ": "o", "u": "o", "ʊ": "o", "ʔ": "h", "ɬ": "l", "ʍ": "w"}
same = dict(_p.SAME)
same.update(_MERGE)

# ---------- Spelling -> expected sounds ----------
# Tried in this order at each position; the first pattern that matches wins.
_V = "aeioāēīō"
_RULES = [
    (r"tz", ["ts"]),
    (r"tl", ["t", "l"]),
    (r"ch", ["tʃ"]),
    (rf"qu(?=[eiēī])", ["k"]),            # que, qui = ke, ki
    (rf"[cq]u(?=[{_V}])", ["k", "w"]),    # cua, quā = kwa
    (rf"hu(?=[{_V}])", ["w"]),            # hua = wa
    (r"uh", ["w"]),                       # āuh = aw
    (r"ll", ["l"]),
    (r"c(?=[eiēī])", ["s"]),
    (r"c", ["k"]), (r"k", ["k"]), (r"ç", ["s"]), (r"z", ["s"]), (r"s", ["s"]),
    (r"x", ["ʃ"]), (r"y", ["j"]), (r"h", ["h"]), (r"w", ["w"]),
    (r"m", ["m"]), (r"n", ["n"]), (r"p", ["p"]), (r"t", ["t"]), (r"l", ["l"]),
    (r"ā", ["aː"]), (r"ē", ["eː"]), (r"ī", ["iː"]), (r"ō", ["oː"]),
    (r"a", ["a"]), (r"e", ["e"]), (r"i", ["i"]), (r"o", ["o"]), (r"u", ["o"]),
]
_COMPILED = [(re.compile(p), s) for p, s in _RULES]


def sounds(word):
    """Expected pronunciation of one Nahuatl word: [(sound, is_long), ...].
    Characters that are not Nahuatl letters (punctuation, apostrophes, hyphens) are skipped."""
    w = unicodedata.normalize("NFC", word.lower())
    out, i = [], 0
    while i < len(w):
        for pattern, snds in _COMPILED:
            m = pattern.match(w, i)
            if m:
                for s in snds:
                    out.append((s.rstrip("ː"), s.endswith("ː")))
                i = m.end()
                break
        else:
            i += 1
    return out


def plain(word):
    """Nahuatl is shown as written, macrons included: they show the learner the long vowels."""
    return word


# ---------- Pronunciation tips: (heard, expected) -> tip ----------
_X = "x is 'sh' in Classical Nahuatl: xōchitl sounds like 'SHOH-chitl', never 'ks' or the Spanish 'j'."
_K = "c and qu are a plain 'k' (calli = 'KAHL-lee'); Nahuatl has no 'g'."
tips = {
    ("k", "ʃ"): _X,
    ("s", "ʃ"): _X,
    ("x", "ʃ"): _X,
    ("h", "ʃ"): _X,
    ("g", "k"): _K,
    ("k", "s"): "c before e or i is an 's': cē sounds like 'seh'.",
    ("θ", "s"): "c, z and ç are a plain 's', never the 'th' of Spain.",
    ("z", "s"): "z is a plain, voiceless 's'.",
    ("v", "w"): "hu and uh are the English 'w', with rounded lips, never 'v'.",
    ("b", "p"): "p is a plain 'p'; Nahuatl has no 'b'.",
    ("d", "t"): "t is a plain 't'; Nahuatl has no 'd'.",
    ("ɹ", "l"): "Nahuatl has no 'r': this is an 'l'.",
    ("dʒ", "j"): "y is the English 'y' in 'yes'.",
    ("æ", "a"): "Nahuatl a is open, as in 'father', not as in 'cat'.",
}

# ---------- Matching heard sounds to words ----------
match_prompt = """You help a Classical Nahuatl pronunciation trainer. You receive the speech sounds
a learner actually made, as space-separated IPA phoneme symbols from a phoneme recognizer.

Split the symbols into words and, for each word, give the real Classical Nahuatl word the
learner was most likely attempting, judged by SOUND ONLY.

Rules:
- Copy the symbols exactly. Each word's "sounds" must be a run of the given symbols, in order,
  and all words together must reproduce the full sequence: nothing added, removed, or changed.
- Match by sound, not by grammar. Keep the word the learner actually said. Never fix grammar.
- Allow for pronunciation errors typical of English speakers (t + l for tl, 'ks' for x,
  a dropped glottal stop, reduced or diphthongized vowels).
- Write Nahuatl in traditional Classical spelling (c/qu, hu/uh, tz, tl, x, ch), with macrons
  for long vowels (ā ē ī ō) and h for the glottal stop (saltillo).
- If no Nahuatl word is plausible for some sounds, use "" for word.
- translation: the English meaning of the matched words."""

# ---------- The grammar check: a communication aid, not a grammar course ----------
grammar_prompt = """You help an English-speaking learner talk to a character in Classical Nahuatl
(the Nahuatl of 16th-century Tenochtitlan). The text is what the learner said or typed (if spoken,
it was matched word by word to Nahuatl by sound only, so ignore punctuation and capitalization).

Your job is to help them communicate, not to teach grammar:
first work out what the learner is trying to say, then give the correct Nahuatl for it.

Analyze the Nahuatl EXACTLY as given. Do not assume the learner meant something correct.
NEVER report punctuation or capitalization as a mistake. Missing macrons or glottal stops (h)
in TYPED text are a mistake only if they change the meaning.

1. corrected: natural, correct Classical Nahuatl for what the learner was trying to say, in
   traditional spelling with macrons and normal punctuation. Change as little as possible.
   Use only real, attested Nahuatl words and forms; never invent a word.
2. mistakes: every error that matters for being understood (wrong word, wrong subject or object
   prefix, wrong possessive prefix, wrong tense, missing or wrong suffix).
   'original' is the learner's word(s) exactly as given, 'correction' is the fixed form,
   'explanation' is ONE short plain-English sentence saying what to say instead
   (e.g. "'You go' is tiyauh: ti- marks 'you'").
   'severity': minor (small slip, still understandable), moderate (understandable with effort),
   or major (changes or hides the meaning).
3. translation: natural English translation of corrected.
4. recognizable: false if the text is not recognizable Nahuatl at all (then leave mistakes empty
   and say so in translation)."""

praise_sounds = "Every word sounded right. Cualli!"
praise_grammar = "No mistakes. Huel cualli!"

# ---------- How characters write it (part of their prompt) ----------
writing_rules = """- Use traditional Classical Nahuatl spelling: c/qu, hu/uh, tz, tl, x, ch.
- Mark every long vowel with a macron (ā ē ī ō) and write the glottal stop (saltillo) as h.
- Use only real, attested Classical Nahuatl words and forms; never invent a word.
- Speak plainly: short sentences, everyday words, common verb forms. No invented images or
  metaphors. If you do not know a Nahuatl word for something, say it more simply.
- Write numbers as Nahuatl words, never as numerals."""

# ---------- The voice ----------
# Kokoro has no Nahuatl. Spanish pronunciation is the closest: pure vowels, and hu, qu, tl read
# naturally. Kokoro's Spanish is the Spanish of Spain, so the text is respelled where Spain
# would read it wrongly. First version: tune by ear (marked "untested").
voice_lang = "e"
_VOICE_RULES = [
    (r"tz", "ts"),                  # tz = ts (z would be 'th' in Spain)
    (r"c(?=[ei])", "s"),            # ce, ci would be 'the', 'thi' in Spain
    (r"[zç]", "s"),                 # z, ç = s
    (r"ll", "l"),                   # Spanish ll is 'y'
    (r"x", "sh"),                   # Spanish x is 'ks'                      (untested)
    (r"[^a-z.,;:!?' -]", " "),      # only what the voice can read
]


def voice_text(text):
    """Nahuatl text respelled for the Spanish voice: lowercase, macrons removed, rules applied.
    The glottal-stop h stays: Spanish h is silent, which is the nearest a Spanish voice gets."""
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    for pattern, replacement in _VOICE_RULES:
        t = re.sub(pattern, replacement, t)
    return re.sub(r"\s+", " ", t).strip()


# ElevenLabs has no Nahuatl: Spanish reads the same respelled text as Kokoro.
elevenlabs_lang = "es"
elevenlabs_text = voice_text
