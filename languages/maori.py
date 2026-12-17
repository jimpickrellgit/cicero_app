"""File:      maori.py
Location:  cicero_app_v10/languages/maori.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-11
Version:   10.1.0

The te reo Māori profile: everything about Māori in one place. Edit freely; nothing else
in the app has to change. See languages/__init__.py for what a profile provides.

Pronunciation model (standard modern Māori):
  vowels   a e i o u, long when written with a macron (ā ē ī ō ū) or doubled (aa ee ...)
  consonants h k m n p r t w, plus wh (a soft f) and ng (one sound, as in 'singer')
  r        a light tap, as in Spanish 'pero'
  No consonant clusters, every syllable ends in a vowel: spelling = pronunciation.

Last modified: 2026-12-11 (10.1.0: ElevenLabs voices speak Māori: they get the Māori as written, macrons
                           included, not the respelling made for Kokoro's Spanish voice)
Earlier:       2026-10-23 (v5: chat_model and check_model: the models this language uses)
Earlier:       2026-10-21 (new in v4; first version, to be tuned by ear and by speakers)
"""
import re
import unicodedata

from cicero_listen import pronounce as _p

name = "Māori"
reply_name = "te reo Māori"
standard = "standard Māori pronunciation"
standard_short = "standard"

# ---------- Comparing sounds ----------
# Start from the shared table of variants, but keep 'ng' as its own sound (Latin merges it
# into 'n'), and merge the open/closed vowel pairs, which do not change meaning in Māori.
# The canonical sounds are: a ɛ i o u (short), aː ɛː iː oː uː (long), f for wh, ŋ for ng.
_MERGE = {"e": "ɛ", "ɔ": "o", "ɪ": "i", "ʊ": "u", "ɸ": "f", "ʍ": "f"}
same = {k: _MERGE.get(v, v) for k, v in _p.SAME.items() if k != "ŋ"}
same.update(_MERGE)

# ---------- Spelling -> expected sounds ----------
# Longest spelling first: 'wh' before 'w', 'ng' before 'n', 'aa' before 'a'.
_GRAPHEMES = {
    "wh": ["f"], "ng": ["ŋ"],
    "aa": ["aː"], "ee": ["ɛː"], "ii": ["iː"], "oo": ["oː"], "uu": ["uː"],
    "ā": ["aː"], "ē": ["ɛː"], "ī": ["iː"], "ō": ["oː"], "ū": ["uː"],
    "a": ["a"], "e": ["ɛ"], "i": ["i"], "o": ["o"], "u": ["u"],
    "h": ["h"], "k": ["k"], "m": ["m"], "n": ["n"], "p": ["p"],
    "r": ["r"], "t": ["t"], "w": ["w"],
}
_LONGEST = max(len(g) for g in _GRAPHEMES)


def sounds(word):
    """Expected pronunciation of one Māori word: [(sound, is_long), ...].
    Letters that are not Māori (punctuation, apostrophes, hyphens) are skipped."""
    w = word.lower()
    out, i = [], 0
    while i < len(w):
        for size in range(_LONGEST, 0, -1):
            g = w[i:i + size]
            if g in _GRAPHEMES:
                for s in _GRAPHEMES[g]:
                    out.append((s.rstrip("ː"), s.endswith("ː")))
                i += size
                break
        else:
            i += 1
    return out


def plain(word):
    """Māori is shown as written, macrons included: they are part of standard spelling."""
    return word


# ---------- Pronunciation tips: (heard, expected) -> tip ----------
_WH = "wh is a soft 'f' in standard Māori: whare sounds like 'fah-reh'."
_R = "Māori r is a light tap of the tongue, as in Spanish 'pero', never the English r."
tips = {
    ("n", "ŋ"): "ng is one sound, the 'ng' in 'singer', also at the start of a word (ngā, ngaro).",
    ("g", "ŋ"): "ng is one sound, the 'ng' in 'singer': don't add a hard 'g' after it.",
    ("w", "f"): _WH,
    ("h", "f"): _WH,
    ("v", "f"): _WH,
    ("v", "w"): "w is the English 'w', with rounded lips, never 'v'.",
    ("ɹ", "r"): _R,
    ("l", "r"): _R,
    ("æ", "a"): "Māori a is open, as in 'father', not as in 'cat'.",
    ("ʌ", "a"): "Give the a its full sound, as in 'father'.",
    ("θ", "t"): "t is a plain 't'.",
    ("z", "s"): "Māori has no 's' or 'z' sound.",
}

# ---------- Matching heard sounds to words ----------
match_prompt = """You help a te reo Māori pronunciation trainer. You receive the speech sounds a
learner actually made, as space-separated IPA phoneme symbols from a phoneme recognizer.

Split the symbols into words and, for each word, give the real Māori word the learner
was most likely attempting, judged by SOUND ONLY.

Rules:
- Copy the symbols exactly. Each word's "sounds" must be a run of the given symbols, in order,
  and all words together must reproduce the full sequence: nothing added, removed, or changed.
- Match by sound, not by grammar. Keep the word the learner actually said. Never fix grammar.
- Allow for pronunciation errors typical of English speakers (an English 'r', 'n' or 'ng-g'
  for ng, 'w' or 'h' for wh, reduced or diphthongized vowels).
- Write Māori in standard modern spelling, with macrons for long vowels (ā ē ī ō ū).
- If no Māori word is plausible for some sounds, use "" for word.
- translation: the English meaning of the matched words."""

# ---------- The grammar check: a communication aid, not a grammar course ----------
grammar_prompt = """You help an English-speaking learner talk to a character in te reo Māori.
The text is what the learner said or typed (if spoken, it was matched word by word to Māori
by sound only, so ignore punctuation and capitalization).

Your job is to help them communicate, not to teach grammar:
first work out what the learner is trying to say, then give the correct Māori for it.

Analyze the Māori EXACTLY as given. Do not assume the learner meant something correct.
NEVER report punctuation or capitalization as a mistake. Missing macrons in TYPED text are a
mistake only if they change the meaning.

1. corrected: natural, correct Māori for what the learner was trying to say, in standard
   modern spelling with macrons and normal punctuation. Change as little as possible.
2. mistakes: every error that matters for being understood (wrong word, wrong particle,
   wrong word order, wrong possessive a/o, wrong pronoun, wrong vowel length that changes
   the meaning). 'original' is the learner's word(s) exactly as given, 'correction' is the
   fixed form, 'explanation' is ONE short plain-English sentence saying what to say instead
   (e.g. "Use 'kei te' for something happening now: kei te haere au").
   'severity': minor (small slip, still understandable), moderate (understandable with effort),
   or major (changes or hides the meaning).
3. translation: natural English translation of corrected.
4. recognizable: false if the text is not recognizable Māori at all (then leave mistakes empty
   and say so in translation)."""

praise_sounds = "Every word sounded right. Ka pai!"
praise_grammar = "No mistakes. Ka pai rawa atu!"

# ---------- How characters write it (part of their prompt) ----------
writing_rules = """- Use standard modern Māori spelling, with wh and ng.
- Mark every long vowel with a macron: ā ē ī ō ū.
- Write numbers as Māori words, never as numerals."""

# ---------- The voice ----------
# Kokoro has no Māori. Spanish pronunciation is the closest: pure vowels, a tapped r, and a
# 'j' that approximates the Māori h. The text is respelled so Spanish reads it as Māori.
voice_lang = "e"
_VOICE_RULES = [
    (r"wh", "f"),               # wh = soft f
    (r"ng(?=[ei])", "ngu"),     # Spanish 'ge', 'gi' would be a throaty 'h'; 'gue', 'gui' keep it hard
    (r"h", "j"),                # Spanish h is silent; j is the nearest breathy sound
    (r"w", "u"),                # Spanish reads 'u' before a vowel as English 'w'
    (r"[^a-z.,;:!?' -]", " "),  # only what the voice can read
]


def voice_text(text):
    """Māori text respelled for the Spanish voice: lowercase, macrons removed, rules applied."""
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    for pattern, replacement in _VOICE_RULES:
        t = re.sub(pattern, replacement, t)
    return re.sub(r"\s+", " ", t).strip()


# ElevenLabs speaks Māori: it gets the Māori as written (macrons included), not the respelling.
elevenlabs_lang = "mi"


def elevenlabs_text(text):
    """Māori text for ElevenLabs: as written, macrons included, with spaces tidied."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


# ---------- Language models (asked through common.llm_chat) ----------
# The same models Te Rauparaha used in v4 (round-trip test: gpt-4o is good at Māori, and fast).
chat_model = {"model": "gpt-4o-mini", "effort": "none"}     # the character's replies
check_model = {"model": "gpt-4o", "effort": "none"}         # grammar check + matching sounds to words
