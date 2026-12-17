"""File:      latin.py
Location:  cicero_app_v10/languages/latin.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-11
Version:   10.1.0

The Latin profile. To keep Cicero exactly as he was in v3, it does not copy or rewrite the
Latin rules: it points to them where they have always been (cicero_listen/pronounce.py for
pronunciation, cicero_talk for the voice respelling). Only the grammar-check instructions
and the short texts moved here, word for word.

See languages/__init__.py for what a profile provides.

Last modified: 2026-12-11 (10.1.0: ElevenLabs voices: ElevenLabs has no Latin, so it reads the same
                           respelled Latin with Italian pronunciation)
Earlier:       2026-10-23 (v5: chat_model and check_model: the models this language uses)
Earlier:       2026-10-21 (new in v4)
"""
from cicero_listen import pronounce as _p
from cicero_talk import latin_for_voice as _latin_for_voice

name = "Latin"
reply_name = "classical Latin"
standard = "classical Latin"
standard_short = "classical"

same = _p.SAME                     # includes 'ng' -> 'n': Latin has no separate 'ng' sound
sounds = _p.classical_sounds
tips = _p.TIPS


def plain(word):
    """Latin is shown without macrons."""
    return "".join(_p.LONG.get(c, c) for c in word)


match_prompt = _p.MATCH_PROMPT

grammar_prompt = """You are a Latin teacher reviewing a learner's SPOKEN Latin.
The text is what the learner said, matched word by word to Latin by sound only,
so ignore punctuation and capitalization.

Analyze the Latin EXACTLY as given. Do not assume the learner meant something correct.

The learner SPOKE, so punctuation and capitalization are not theirs to get wrong.
Add whatever punctuation and capitalization they would have used if typing, and NEVER
report punctuation or capitalization as a mistake.

1. corrected: the best possible correct Latin for what the learner was trying to say,
   with normal punctuation. Change as little as possible.
2. mistakes: every grammatical or lexical error (never punctuation or capitalization).
   'original' is the learner's word(s) exactly as given, 'correction' is the fixed form,
   'explanation' is one short sentence a learner understands
   (e.g. "Subject must be nominative: puella, not puellam").
   'severity': minor (small slip), moderate (wrong ending, case, agreement, tense),
   or major (wrong word, broken sentence structure).
3. translation: natural English translation of corrected.
4. recognizable: false if the text is not recognizable Latin at all (then leave mistakes empty
   and say so in translation)."""

praise_sounds = "Every word sounded right. Bene!"
praise_grammar = "No grammar mistakes. Bene fecisti!"

writing_rules = """- Mark every long vowel with a macron: ā ē ī ō ū.
- Write consonantal u as v (valē, vir) and consonantal i as j (jam, Jūlius, jūstitia).
- Write numbers as Latin words, never as numerals."""

voice_lang = "i"                   # Italian pronunciation reads the respelled Latin
voice_text = _latin_for_voice
elevenlabs_lang = "it"             # ElevenLabs has no Latin: Italian reads the respelled Latin
elevenlabs_text = _latin_for_voice

# ---------- Language models (asked through common.llm_chat) ----------
# The same models Cicero used in v4: replies gpt-4o-mini, grammar check and matching gpt-4o.
chat_model = {"model": "gpt-4o-mini", "effort": "none"}     # the character's replies
check_model = {"model": "gpt-4o", "effort": "none"}         # grammar check + matching sounds to words
