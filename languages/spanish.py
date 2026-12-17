"""File:      spanish.py
Location:  cicero_app_v10/languages/spanish.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-11
Version:   10.1.0

The Spanish profile: everything about Spanish in one place. Edit freely; nothing else in the
app has to change. See languages/__init__.py for what a profile provides.

The characters speak modern Spanish (modern spelling and grammar), the Spanish the voice reads
and the speech recognizer knows. A character may add period flavour in his own personality text
(personas.json), never old spellings.

Pronunciation standard: Castilian (the Spanish of Spain, which is also what Kokoro's Spanish
voice speaks). Two features of most of Latin America are NOT marked as mistakes:
  seseo     's' for z and soft c (cielo = 'syelo' instead of 'thyelo')   -> θ counts as s
  yeísmo    ll and y the same sound                                       -> ʎ counts as y
Spelling -> sounds:
  c/qu      k            (c before e/i: θ)        z         θ
  g         g            (g before e/i: x)        gu + e/i  g;  gü + e/i  g + w
  j         x (the 'ch' of Scottish 'loch')       h         silent
  ch        ch as in English                      ll        ʎ (counts as y)
  ñ         ny as in 'canyon'                     r, rr     one r (tap and trill are not told apart)
  b, v      the same sound, b                     x         ks
  y         y before a vowel, else the vowel i
  i, u      before another vowel: the glides y and w (bien = byen, bueno = bweno)
  vowels    a e i o u, always full; accent marks show the stress, not a different sound
Spanish has no long vowels: every expected vowel is short.

Last modified: 2026-12-11 (10.1.0: ElevenLabs voices read Spanish natively, the same text Kokoro gets)
Earlier:       2026-11-03 (7.4.0: new; first version, to be tuned by ear)
"""
import re
import unicodedata

from cicero_listen import pronounce as _p

name = "Spanish"
reply_name = "modern Spanish"
standard = "Castilian Spanish pronunciation"
standard_short = "Castilian"

# ---------- Language models (asked through common.llm_chat) ----------
# Spanish is well known to every model: the fast models Cicero uses for Latin.
chat_model = {"model": "gpt-4o-mini", "effort": "none"}     # the character's replies
check_model = {"model": "gpt-4o", "effort": "none"}         # grammar check + matching sounds to words

# ---------- Comparing sounds ----------
# Start from the shared table of variants; merge the vowel qualities that do not change meaning
# in Spanish, the soft forms of b, d, g (β ð ɣ) into b, d, g, the palatal sounds of ll and y into
# y (yeísmo), and θ into s (seseo).
_MERGE = {"ɛ": "e", "ɪ": "i", "ɔ": "o", "ʊ": "u", "β": "b", "ð": "d", "ɣ": "g",
          "ʎ": "j", "ʝ": "j", "θ": "s"}
same = dict(_p.SAME)
same.update(_MERGE)

# ---------- Spelling -> expected sounds ----------
# Tried in this order at each position; the first pattern that matches wins.
_V = "aeiouáéíóú"
_RULES = [
    (r"ch", ["tʃ"]),
    (r"ll", ["ʎ"]),
    (r"rr", ["r"]),
    (r"qu(?=[eiéí])", ["k"]),             # que, qui = ke, ki
    (r"gü(?=[eiéí])", ["g", "w"]),        # pingüino = g + w
    (r"gu(?=[eiéí])", ["g"]),             # guerra, guitarra = g
    (r"c(?=[eiéí])", ["θ"]),              # cielo, cena
    (r"g(?=[eiéí])", ["x"]),              # gente, gigante
    (r"c", ["k"]), (r"k", ["k"]), (r"q", ["k"]), (r"z", ["θ"]), (r"s", ["s"]),
    (r"j", ["x"]), (r"g", ["g"]), (r"h", []),
    (r"ñ", ["ɲ"]), (r"x", ["k", "s"]),
    (rf"y(?=[{_V}])", ["j"]), (r"y", ["i"]),
    (r"[bv]", ["b"]), (r"w", ["w"]),
    (r"d", ["d"]), (r"f", ["f"]), (r"l", ["l"]), (r"m", ["m"]), (r"n", ["n"]),
    (r"p", ["p"]), (r"r", ["r"]), (r"t", ["t"]),
    (r"i(?=[aeouáéóú])", ["j"]),          # bien = byen
    (r"[uü](?=[aeioáéíó])", ["w"]),       # bueno = bweno
    (r"[aá]", ["a"]), (r"[eé]", ["e"]), (r"[ií]", ["i"]), (r"[oó]", ["o"]), (r"[uúü]", ["u"]),
]
_COMPILED = [(re.compile(p), s) for p, s in _RULES]


def sounds(word):
    """Expected pronunciation of one Spanish word: [(sound, is_long), ...] (never long).
    Characters that are not Spanish letters (punctuation, ¿ ¡, apostrophes, hyphens) are skipped."""
    w = unicodedata.normalize("NFC", word.lower())
    out, i = [], 0
    while i < len(w):
        for pattern, snds in _COMPILED:
            m = pattern.match(w, i)
            if m:
                out.extend((s, False) for s in snds)
                i = m.end()
                break
        else:
            i += 1
    return out


def plain(word):
    """Spanish is shown as written, accent marks included: they show the learner the stress."""
    return word


# ---------- Pronunciation tips: (heard, expected) -> tip ----------
_R = "Spanish r is a quick tap of the tongue tip (like the 'tt' in American 'butter'); rr is rolled."
_B = "b and v are the same sound in Spanish, a soft 'b' with the lips barely touching; there is no 'v'."
_X = "j, and g before e or i, are a rasp from the back of the throat, like the 'ch' in Scottish 'loch'."
tips = {
    ("ɹ", "r"): _R,
    ("l", "r"): _R,
    ("v", "b"): _B,
    ("f", "b"): _B,
    ("h", "x"): _X,
    ("dʒ", "x"): _X,
    ("g", "x"): _X,
    ("k", "x"): _X,
    ("k", "s"): "c before e or i is not a 'k': 'th' in Spain (cielo = 'THYEH-lo'), 's' in Latin America.",
    ("z", "s"): "Spanish s is always voiceless, as in 'see', never a buzzing 'z'.",
    ("n", "ɲ"): "ñ is 'ny' as in 'canyon': año = 'AH-nyo'.",
    ("dʒ", "j"): "y and ll are like the 'y' in 'yes', a little stronger; never the English 'j'.",
    ("ʃ", "tʃ"): "ch is the English 'ch' in 'church'.",
    ("dʒ", "g"): "g before a, o, u (and gu before e, i) is a hard 'g' as in 'go'.",
    ("w", "g"): "Here the g is pronounced: a soft 'g', not just a 'w'.",
    ("h", "s"): "Pronounce the s clearly; don't let it fade to a breath.",
    ("æ", "a"): "Spanish a is open, as in 'father', never as in 'cat'.",
}

# ---------- Matching heard sounds to words ----------
match_prompt = """You help a Spanish pronunciation trainer. You receive the speech sounds a learner
actually made, as space-separated IPA phoneme symbols from a phoneme recognizer.

Split the symbols into words and, for each word, give the real Spanish word the learner was most
likely attempting, judged by SOUND ONLY.

Rules:
- Copy the symbols exactly. Each word's "sounds" must be a run of the given symbols, in order,
  and all words together must reproduce the full sequence: nothing added, removed, or changed.
- Match by sound, not by grammar. Keep the word the learner actually said. Never fix grammar.
- Allow for pronunciation errors typical of English speakers (an English r, a 'v' for b or v,
  vowels reduced to 'uh' or slid into 'ay' and 'oh-oo', an English 'h' for j) and for the
  Latin American pronunciation of z and soft c as 's'.
- Write the words in modern Spanish spelling, with all accent marks (á é í ó ú ñ ü).
- If no Spanish word is plausible for some sounds, use "" for word.
- translation: the English meaning of the matched words."""

# ---------- The grammar check: a communication aid, not a grammar course ----------
grammar_prompt = """You help an English-speaking learner talk to a character in modern Spanish.
The text is what the learner said or typed (if spoken, it was matched word by word to Spanish by
sound only, so ignore punctuation and capitalization).

Your job is to help them communicate, not to teach grammar:
first work out what the learner is trying to say, then give the correct Spanish for it.

Analyze the Spanish EXACTLY as given. Do not assume the learner meant something correct.
NEVER report punctuation, capitalization or the opening marks ¿ ¡ as a mistake. A missing accent
mark in TYPED text is a mistake only if it changes the word (si / sí, el / él, tu / tú, esta / está).
Latin American usage (ustedes for vosotros, vocabulary of the Americas) is correct, never a mistake.
Both tú and usted are correct ways to address the character.

1. corrected: natural, correct modern Spanish for what the learner was trying to say, with
   accent marks and normal punctuation. Change as little as possible.
2. mistakes: every error that matters for being understood or that a Spanish speaker would
   clearly notice (wrong word, wrong verb form or tense, ser / estar, gender or number agreement,
   wrong preposition). 'original' is the learner's word(s) exactly as given, 'correction' is the
   fixed form, 'explanation' is ONE short plain-English sentence saying what to say instead
   (e.g. "Use estar for where something is: está en casa").
   'severity': minor (small slip, still understandable), moderate (understandable with effort),
   or major (changes or hides the meaning).
3. translation: natural English translation of corrected.
4. recognizable: false if the text is not recognizable Spanish at all (then leave mistakes empty
   and say so in translation)."""

praise_sounds = "Every word sounded right. ¡Muy bien!"
praise_grammar = "No mistakes. ¡Perfecto!"

# ---------- How characters write it (part of their prompt) ----------
writing_rules = """- Use modern Spanish spelling with all accent marks (á é í ó ú ñ ü), never old spellings
  such as dixo, hazer or mesmo, even if you are a man of another century.
- Use modern Spanish grammar; old courtesies and turns of phrase are fine, old verb forms are not.
- Write numbers as Spanish words, never as numerals."""

# ---------- The voice ----------
# Kokoro reads Spanish natively (the Spanish of Spain). The text is read as written, accent marks
# included: they tell the voice where the stress is.
voice_lang = "e"


def voice_text(text):
    """Spanish text for the voice: as written, with spaces tidied."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


# ElevenLabs reads Spanish natively: the same text as Kokoro.
elevenlabs_lang = "es"
elevenlabs_text = voice_text
