"""File:      __init__.py
Location:  cicero_app_v10/languages/__init__.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-11
Version:   10.1.0

The language profiles. One file per language holds everything about that language:
how it is spelled and pronounced, pronunciation tips, the instructions for matching heard
sounds to words and for the grammar check, how characters must write it, and how the voice
reads it. The engines (cicero_listen, cicero_talk) contain no language knowledge of their own.

    import languages
    lang = languages.get("maori")      # a character's "language" in personas.json

Adding a language: write languages/<name>.py with the same names as maori.py and nahuatl.py,
and add it to LANGUAGES below.

What every profile provides:
    name, reply_name           e.g. "Māori", "te reo Māori" (used in texts and prompts)
    standard, standard_short   the pronunciation standard, e.g. "classical Latin", "classical"
    same                       sound variants that count as one sound (for comparing)
    sounds(word)               expected pronunciation of a written word: [(sound, is_long), ...]
    plain(word)                the word as shown to the learner
    tips                       {(heard sound, expected sound): tip text}
    match_prompt               instructions for matching heard sounds to words
    grammar_prompt             instructions for the grammar check
    praise_sounds, praise_grammar   shown when everything was right
    writing_rules              how characters must write the language (their prompt)
    voice_lang                 Kokoro pronunciation used for the voice ("i" Italian, "e" Spanish)
    voice_text(text)           the text respelled so that pronunciation reads it well
    elevenlabs_lang            ElevenLabs language for the voice ("it" Italian, "es" Spanish, "mi" Māori)
    elevenlabs_text(text)      the text ElevenLabs reads in that language (respelled or as written)
    chat_model                 the model for the character's replies, e.g.
                                   {"model": "gpt-5.6-luna", "effort": "low"}
    check_model                the model for the grammar check and for matching sounds to words
                               (effort: "none" for models without thinking, else low/medium/high;
                                every request goes through common.llm_chat)

Last modified: 2026-12-11 (10.1.0: every profile also says how ElevenLabs voices read it: elevenlabs_lang,
                           elevenlabs_text)
Earlier:       2026-11-03 (7.4.0: Spanish)
Earlier:       2026-10-23 (v5: Nahuatl; each language names its models: chat_model, check_model)
Earlier:       2026-10-21 (new in v4)
"""
from . import latin, maori, nahuatl, spanish

LANGUAGES = {"latin": latin, "maori": maori, "nahuatl": nahuatl, "spanish": spanish}


def get(code):
    """The profile for a language code. An unknown code is an error, never a guess."""
    if code not in LANGUAGES:
        raise KeyError(f"Unknown language '{code}'. Known: {', '.join(sorted(LANGUAGES))}")
    return LANGUAGES[code]
