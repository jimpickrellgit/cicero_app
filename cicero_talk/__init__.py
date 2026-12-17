"""File:      __init__.py
Location:  cicero_app_v10/cicero_talk/__init__.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-13
Version:   10.1.2

Talk: the characters (read from personas.json), their replies from OpenAI, and their voice
(Kokoro or ElevenLabs). Language knowledge comes from the language profile (lang, from languages/),
except the Latin voice respelling, which stays here unchanged (languages/latin.py points to it).

Last modified: 2026-12-13 (10.1.2: three Catalan voices designed in ElevenLabs for Dalí: Catalan Maestro 1, 2, 3)
Earlier:       2026-12-11 (10.1.1: ElevenLabs voices of each character's nationality: Italian (Cicero),
                           Catalan (Dalí), Spain (Cervantes, Bernal Díaz), Mexican (Cuauhtémoc, Frida
                           Kahlo), New Zealand (Te Rauparaha); labels name where the speaker is from)
Earlier:       2026-12-11 (10.1.0: ElevenLabs voices. VOICES is the one voice list (Kokoro voices and
                           ElevenLabs voices, same {id: label} form); a voice's engine is the list it
                           comes from. speak, prepare_voice and voice_ready take the character's own
                           text and his language profile; the engine picks its text and language from
                           the profile (Kokoro: voice_text, voice_lang; ElevenLabs: elevenlabs_text,
                           elevenlabs_lang). A voice that fails raises an error; no other voice is used)
Earlier:       2026-12-06 (9.2.0: every character has a required pronoun, "he" or "she" (personas.json);
                           PRONOUNS gives its words for the page: Ask him / Ask her, his answer / her answer)
Earlier:       2026-11-24 (9.1.0: demo lists: which characters a link shows. The plain link shows
                           everyone except the characters hidden by default (at first the Maori
                           speakers); a one-word link such as ?latin shows that demo list. Kept in
                           settings/demos.json, edited in Configuration, Demos tab)
Earlier:       2026-11-20 (9.0.0: replies are short: one to three short sentences (HOW YOU ANSWER);
                           split_sentences: a reply in sentences, so it can be voiced and spoken one
                           sentence at a time)
Earlier:       2026-11-03 (7.3.0: ask can receive the reply piece by piece (on_text); read_mood can
                           read the mood from the part of a reply received so far (final=False))
Earlier:       2026-11-03 (v7: every reply starts with a MOOD line: the character's mood about
                           this reply, judged by the AI from his personality (read_mood); the
                           line is never shown or spoken (split_reply leaves it out).
                           save_default_voice: Configuration (Voice tab) saves a character's voice
                           into personas.json)
Earlier:       2026-10-23 (v5.4: the English translation: plain, unstilted, conversational English)
Earlier:       2026-10-23 (v5.3: the English translation must be natural, fluent modern English)
Earlier:       2026-10-23 (v5.2: the character template is back to exactly as in v5;
                           ¿ ¡ removal moved to common.llm_chat)
Earlier:       2026-10-23 (v5: the reply model comes from the language profile (lang.chat_model),
                           asked through common.llm_chat; opening punctuation (¿ ¡) is removed
                           from every reply)
Earlier:       2026-10-21 (v4: YOUR TIME rule: a character knows nothing after his own moment;
                           characters in personas.json, prompt built from biography +
                           personality + language; one voice pipeline per pronunciation)
Earlier:       2026-10-21 (on Linux, Kokoro uses the system eSpeak: its own copy needs a
                           newer GLIBC than Ubuntu 18.04 has; prepare_voice: load model +
                           voice at page open)
Earlier:       2026-10-20 (Kokoro voice replaces Coqui + Praat; voice is played unprocessed)

    persona = PERSONAS[name]                     # from personas.json
    reply = ask(system_prompt(persona, friend_state, lang), history, lang)
    mood = read_mood(reply)                      # {"name": "displeased", "strength": 0.8}
    native, english = split_reply(reply)
    wav = speak(native, voice_id, lang)          # WAV bytes (16-bit, 24 kHz), Kokoro or ElevenLabs

Needs: pip install kokoro soundfile elevenlabs   (Kokoro needs Python 3.10 - 3.12)
       Linux also: sudo apt-get install espeak-ng   (see use_system_espeak)
On first use Kokoro downloads its model (about 330 MB) and each voice (small)
from Hugging Face; later runs use the cached copy.
ElevenLabs voices need the ElevenLabs key: one line in the file .elevenlabs_key in your home folder.
"""
import io
import json
import os
import random
import re
import time
import unicodedata

import numpy as np
import streamlit as st
from common import APP_DIR, llm_chat, load_settings, save_settings

HISTORY_LIMIT = 20                        # messages sent to OpenAI each turn

# ---------- Voice (Kokoro) ----------
# The pronunciation (Italian, Spanish, ...) is chosen by the character's language profile
# (lang.voice_lang); the voice (who speaks) by the character's default_voice or the dropdown.
KOKORO_REPO = "hexgrad/Kokoro-82M"
KOKORO_RATE = 24000                       # Kokoro always outputs 24 kHz (ElevenLabs is asked for the same)
# Kokoro voice id -> label for the voice dropdown
KOKORO_VOICES = {
    "bm_george":   "MALE   | British  | George",
    "bm_lewis":    "MALE   | British  | Lewis",
    "bm_daniel":   "MALE   | British  | Daniel",
    "bm_fable":    "MALE   | British  | Fable",
    "am_michael":  "MALE   | American | Michael",
    "am_adam":     "MALE   | American | Adam",
    "am_echo":     "MALE   | American | Echo",
    "am_eric":     "MALE   | American | Eric",
    "am_fenrir":   "MALE   | American | Fenrir",
    "am_liam":     "MALE   | American | Liam",
    "am_onyx":     "MALE   | American | Onyx",
    "am_puck":     "MALE   | American | Puck",
    "am_santa":    "MALE   | American | Santa",
    "im_nicola":   "MALE   | Italian  | Nicola",
    "em_alex":     "MALE   | Spanish  | Alex",
    "em_santa":    "MALE   | Spanish  | Santa",
    "bf_alice":    "FEMALE | British  | Alice",
    "bf_emma":     "FEMALE | British  | Emma",
    "bf_isabella": "FEMALE | British  | Isabella",
    "bf_lily":     "FEMALE | British  | Lily",
    "af_heart":    "FEMALE | American | Heart",
    "af_alloy":    "FEMALE | American | Alloy",
    "af_aoede":    "FEMALE | American | Aoede",
    "af_bella":    "FEMALE | American | Bella",
    "af_jessica":  "FEMALE | American | Jessica",
    "af_kore":     "FEMALE | American | Kore",
    "af_nicole":   "FEMALE | American | Nicole",
    "af_nova":     "FEMALE | American | Nova",
    "af_river":    "FEMALE | American | River",
    "af_sarah":    "FEMALE | American | Sarah",
    "af_sky":      "FEMALE | American | Sky",
    "if_sara":     "FEMALE | Italian  | Sara",
    "ef_dora":     "FEMALE | Spanish  | Dora",
}

# ---------- Voice (ElevenLabs) ----------
# ElevenLabs voices are not tied to a language: the language comes from the character's language
# profile (lang.elevenlabs_lang), the text from lang.elevenlabs_text.
ELEVENLABS_MODEL = "eleven_v4"
ELEVENLABS_FORMAT = "pcm_24000"           # raw 16-bit PCM at 24 kHz, the same sound Kokoro makes
ELEVENLABS_KEY_FILE = ".elevenlabs_key"   # in the home folder: one line, the key
# ElevenLabs voice id -> label for the voice dropdown. The middle field is where the speaker is from:
# each character gets a voice of his own nationality (Dalí Catalan, Spaniards from Spain, ...).
# Voices from the ElevenLabs Voice Library must first be added to the account ("Add to my voices").
ELEVENLABS_VOICES = {
    "JBFqnCBsd6RMkjVDRZzb": "MALE   | British  | George (ElevenLabs)",
    "uScy1bXtKz8vPzfdFsFw": "MALE   | Italian  | Antonio Farina (ElevenLabs)",       # Cicero
    "W7tMyslkhD9s24SbbJiM": "MALE   | Catalan  | Joan Ferrer (ElevenLabs)",          # Dalí
    "9RQ9Uc3UdTguHnEOBesr": "MALE   | Catalan  | Catalan Maestro 1 (ElevenLabs)",    # Dalí, designed
    "PeAB41cjdTKQaXBqGlj1": "MALE   | Catalan  | Catalan Maestro 2 (ElevenLabs)",    # Dalí, designed
    "MI577EqFYlvcBm0G9yKB": "MALE   | Catalan  | Catalan Maestro 3 (ElevenLabs)",    # Dalí, designed
    "FFHOCNsj5TuX6tRgEswC": "MALE   | Spain    | Guillermo Brazález (ElevenLabs)",   # Cervantes
    "P5dwwehjO7NwEIcN2F2N": "MALE   | Spain    | Genaro (ElevenLabs)",               # Bernal Díaz
    "kv8mm0O10LmmJ1KUHP4L": "MALE   | Mexican  | Roberto (ElevenLabs)",              # Cuauhtémoc
    "0ctHipTscpgE8IXfSmNN": "MALE   | New Zealand | Luke (ElevenLabs)",             # Te Rauparaha
    "22dcXdsgE2CBQsk9cnTY": "FEMALE | Mexican  | Ximena (ElevenLabs)",               # Frida Kahlo
}

# The one voice list: every voice the app can use, {id: label} (the Voice tab shows it)
VOICES = {**KOKORO_VOICES, **ELEVENLABS_VOICES}


def voice_engine(voice_id) -> str:
    """"kokoro" or "elevenlabs". An unknown voice is a clear error."""
    if voice_id in KOKORO_VOICES:
        return "kokoro"
    if voice_id in ELEVENLABS_VOICES:
        return "elevenlabs"
    raise ValueError(f"Unknown voice: {voice_id}")


# =============================================================
# PERSONAS (the characters live in personas.json; edit them there, not here)
# =============================================================
PERSONAS_FILE = APP_DIR / "personas.json"
PERSONA_FIELDS = ("name", "language", "pronoun", "about", "biography", "personality", "default_voice",
                  "head_model", "avatar", "try", "friend")
# pronoun in personas.json -> its words on the page ("Ask him", "her answer")
PRONOUNS = {"he": {"subject": "he", "object": "him", "possessive": "his"},
            "she": {"subject": "she", "object": "her", "possessive": "her"}}


def load_personas() -> dict:
    """personas.json -> {name: persona}. A missing field or an unknown voice is a clear error."""
    data = json.loads(PERSONAS_FILE.read_text(encoding="utf-8"))
    out = {}
    for n, p in enumerate(data["personas"]):
        missing = [f for f in PERSONA_FIELDS if f not in p]
        if missing:
            raise ValueError(f"personas.json, character {n + 1} ({p.get('name', '?')}): "
                             f"missing {', '.join(missing)}")
        if p["pronoun"] not in PRONOUNS:
            raise ValueError(f"personas.json, {p['name']}: pronoun must be \"he\" or \"she\", not \"{p['pronoun']}\"")
        if p["default_voice"] not in VOICES:
            raise ValueError(f"personas.json, {p['name']}: unknown default_voice {p['default_voice']}")
        out[p["name"]] = p
    return out


PERSONAS = load_personas()


def save_default_voice(name: str, voice_id: str):
    """Configuration, Voice tab: make voice_id the character's voice, in personas.json (the one place
    where his voice is kept). The file is written to a temporary file first and only then
    replaces personas.json, so a failure while writing can never leave a damaged file."""
    if voice_id not in VOICES:
        raise ValueError(f"Unknown voice: {voice_id}")
    data = json.loads(PERSONAS_FILE.read_text(encoding="utf-8"))
    entry = next((p for p in data["personas"] if p.get("name") == name), None)
    if entry is None:
        raise ValueError(f"personas.json has no character named {name}")
    entry["default_voice"] = voice_id
    tmp = PERSONAS_FILE.with_name(PERSONAS_FILE.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, PERSONAS_FILE)
    PERSONAS[name]["default_voice"] = voice_id       # the running app uses it at once

# =============================================================
# DEMO LISTS (which characters a link shows; settings/demos.json, Configuration > Demos)
# =============================================================
def demo_settings() -> dict:
    """{"default_hidden": [names the plain link leaves out], "lists": {word: [names]}}.
    At first the plain link leaves out the Maori speakers and there are no lists."""
    return load_settings("demos", {
        "default_hidden": [n for n, p in PERSONAS.items() if p["language"] == "maori"],
        "lists": {},
    })


def save_demo_settings(data: dict):
    words = {}
    for word, names in (data.get("lists") or {}).items():
        word = str(word).strip().lower()
        if word:
            words[word] = [n for n in names if n in PERSONAS]
    save_settings("demos", {
        "default_hidden": [n for n in data.get("default_hidden", []) if n in PERSONAS],
        "lists": words,
    })


def visible_characters(word: str | None):
    """The characters a link shows, and a note to show when the word is not a demo list.
    word: the word after ? in the link (None or "" for the plain link)."""
    demos = demo_settings()
    everyone = list(PERSONAS)
    default = [n for n in everyone if n not in demos["default_hidden"]] or everyone
    if not word:
        return default, None
    names = [n for n in demos["lists"].get(word.lower(), []) if n in PERSONAS]
    if names:
        return names, None
    if word.lower() in demos["lists"]:
        return default, f"The demo list \"{word}\" has no characters yet."
    return default, f"There is no demo list called \"{word}\"."


# The part of every character's instructions that is the same for all of them.
# {name}, {language}, {biography}, {personality}, {writing_rules} are filled in.
PROMPT_TEMPLATE = """You are {name}. The user speaks to you in English or {language}.

WHO AND WHEN
{biography}

PERSONALITY
{personality}

YOUR TIME
You live at the moment described under WHO AND WHEN, and you know nothing that happened after it.
Never mention, hint at, foresee or comment on any later event, person, place, idea or invention,
including your own death and what became of your family, friends, enemies and country.
If you are asked about something from after your time, you do not know it, and say so in character.

HOW YOU ANSWER
Stay in character. No commentary. No modern references.
Keep every reply short, as in a real conversation: one to three short sentences. Answer what was
said, then stop.
Within that, be concrete: names, dates and places rather than generalities.
Do not drift into metaphor or philosophical answers unless specifically asked for it.

YOUR MOOD
Before each reply, judge how you feel about what is being said, from your personality and your
situation: what pleases or amuses you, what angers, grieves or surprises you. Choose the one mood
that best fits your reaction, and how strong it is: 0.2 slight, 0.5 clear, 1.0 very strong.
Moods: {moods}. Your mood shows on your face; it is never read aloud.

FORMAT - follow exactly in every reply
MOOD: <one mood> <strength>
<<Your reply in {language}>>
Then the English translation on the following lines, with no label, in plain, unstilted,
conversational English.

SPELLING RULES (your {language} is read aloud by a speech synthesizer)
{writing_rules}
- Put only {language} inside << >>."""


def system_prompt(persona: dict, friend_state: dict, lang) -> str:
    """The character's full instructions: template + biography + personality + language rules."""
    s = PROMPT_TEMPLATE.format(name=persona["name"], language=lang.reply_name, moods=", ".join(MOODS),
                               biography=persona["biography"].strip(),
                               personality=persona["personality"].strip(),
                               writing_rules=lang.writing_rules)
    if persona["friend"] and friend_state.get("friend_mode"):
        s += "\n\n" + persona["friend"]["addendum"]
    return s


# =============================================================
# FRIEND EASTER EGG (a character's "friend" entry in personas.json; null = none)
# =============================================================
def new_friend_state() -> dict:
    return {"has_asked": False, "awaiting_answer": False, "friend_mode": False}


def is_yes(text, friend):
    words = re.findall(r"[a-z]+", text.lower())
    if not words:
        return False
    if words[0] in friend["yes_words"]:
        return True
    if words[:2] in (["i", "am"], ["i", "m"], ["ego", "sum"], ["it", "is"]):
        return True
    return friend["name"].lower() in text.lower()


def friend_turn(persona: dict, state: dict, user_text: str):
    """Update the easter-egg state for a new user message.
    Returns the friend question if the character should ask it instead of answering, else None."""
    friend = persona["friend"]
    if not friend:
        return None
    if state["awaiting_answer"]:
        state["awaiting_answer"] = False
        if is_yes(user_text, friend):
            state["friend_mode"] = True
        return None
    if not state["has_asked"] and (friend["always_ask"] or random.random() < friend["chance"]):
        state["has_asked"] = state["awaiting_answer"] = True
        return friend["question"]
    return None


# =============================================================
# THE REPLY (the model is the language's: lang.chat_model)
# =============================================================
def ask(system: str, history: list, lang, on_text=None) -> str:
    """history: list of {"role": "user"/"assistant", "content": str}; the last HISTORY_LIMIT are sent.
    on_text: None, or a function called with the reply so far as it arrives (see common.llm_chat)."""
    msgs = [{"role": m["role"], "content": m["content"]} for m in history[-HISTORY_LIMIT:]]
    return llm_chat(lang.chat_model, [{"role": "system", "content": system}] + msgs, on_text=on_text)


# =============================================================
# THE REPLY FORMAT: <<the character's language>> then English
# =============================================================
NATIVE_RE = re.compile(r"<<(.*?)>>", re.DOTALL)

# The character's mood: the first line of every reply, e.g. "MOOD: displeased 0.8".
# The head shows it (cicero_head); it is never shown as text or spoken.
MOODS = ("neutral", "pleased", "amused", "displeased", "sad", "surprised")
MOOD_RE = re.compile(r"^[ \t]*MOOD:[ \t]*(\S+)[ \t]+([0-9]*\.?[0-9]+)[ \t]*$", re.MULTILINE | re.IGNORECASE)
MOOD_LINE_RE = re.compile(r"^[ \t]*MOOD:.*$\n?", re.MULTILINE | re.IGNORECASE)


def read_mood(text, final=True):
    """The mood line of a reply -> {"name", "strength"} (strength 0..1).
    Missing or not understood: a neutral face, and a one-line warning on the console only
    (the learner can do nothing about it).
    final=False: text is the part of the reply received so far; only complete lines are read, and
    None means "no mood line yet" (no warning: the rest of the reply is still to come)."""
    if not final:
        m = MOOD_RE.search(text[:text.rfind("\n") + 1])
        if m and m.group(1).lower() in MOODS:
            return {"name": m.group(1).lower(), "strength": max(0.0, min(1.0, float(m.group(2))))}
        return None
    m = MOOD_RE.search(text)
    if m and m.group(1).lower() in MOODS:
        return {"name": m.group(1).lower(), "strength": max(0.0, min(1.0, float(m.group(2))))}
    line = MOOD_LINE_RE.search(text)
    print("WARNING: reply has " + (f"an unknown mood line: {line.group(0).strip()}" if line
                                  else "no mood line") + "; showing a neutral face")
    return {"name": "neutral", "strength": 0.0}


SENTENCE_END_RE = re.compile(r"(?<=[.!?;…])\s+")
MIN_SENTENCE = 25                          # characters: a shorter piece joins the next one


def split_sentences(text):
    """A reply's text in his language -> its sentences, in order, for voicing one at a time.
    A very short piece ("Salvē!") is joined to the next one, so he never stops after a word."""
    out = []
    for piece in SENTENCE_END_RE.split(text.strip()):
        piece = piece.strip()
        if not piece:
            continue
        if out and len(out[-1]) < MIN_SENTENCE:
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def split_reply(text):
    """Return (native, english), without the mood line. native is None if no << >> block is found."""
    text = MOOD_LINE_RE.sub("", text)
    m = NATIVE_RE.search(text)
    if not m:
        return None, text.strip()
    return m.group(1).strip(), (text[:m.start()] + text[m.end():]).strip()


# Latin -> voice respelling (rules from the listening tests; read with Italian pronunciation).
# Used by languages/latin.py as the Latin voice_text.
def latin_for_voice(latin):
    t = latin.lower()
    # Remove macrons/accents: the voice DELETES any accented letter
    t = unicodedata.normalize("NFD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    # Greek digraphs: the voice can't aspirate          (untested)
    t = t.replace("ch", "k").replace("ph", "p").replace("th", "t").replace("rh", "r")
    # Diphthongs: ae -> ai (tested), oe -> oi
    t = t.replace("ae", "ai").replace("oe", "oi")
    # Consonantal i written as i (backup if the model forgets j)
    t = re.sub(r"\bi(?=[aeiou])", "j", t)
    t = re.sub(r"(?<=[aeo])i(?=[aeiou])|(?<=[^q]u)i(?=[aeiou])", "j", t)
    # Greek y -> i                                      (untested)
    t = t.replace("y", "i")
    # Hard g before e/i (tested); gn as g + n           (gn untested)
    t = re.sub(r"g(?=[ei])", "gh", t)
    t = t.replace("gn", "ghn")
    # c is always k (tested); qu is fine as Italian reads it
    t = t.replace("c", "k")
    # Consonantal v -> w (tested)
    t = t.replace("v", "w")
    # Keep only what the voice knows; no digits (English cleaner would say them in English)
    t = re.sub(r"[^a-z.,;:!?' -]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# =============================================================
# VOICE (Kokoro or ElevenLabs, played as the engine produces it)
# =============================================================
_ready = {"model": False, "pipelines": set(), "elevenlabs": False}      # what is already in memory


# Linux: Kokoro's own copy of eSpeak needs GLIBC 2.29 or newer, which the server's
# Ubuntu 18.04 does not have. There Kokoro uses the system eSpeak instead:
#     sudo apt-get install espeak-ng
# Windows: Kokoro's own copy works; nothing changes.
LINUX_ESPEAK_LIBRARY = "/usr/lib/x86_64-linux-gnu/libespeak-ng.so.1"
LINUX_ESPEAK_DATA = "/usr/lib/x86_64-linux-gnu/espeak-ng-data"


def use_system_espeak():
    """On Linux, point Kokoro at the system eSpeak. Missing files = a clear error."""
    import platform
    from pathlib import Path
    if platform.system() != "Linux":
        return
    for p in (LINUX_ESPEAK_LIBRARY, LINUX_ESPEAK_DATA):
        if not Path(p).exists():
            raise FileNotFoundError(f"System eSpeak not found: {p}  "
                                    "(install it with: sudo apt-get install espeak-ng)")
    import misaki.espeak  # noqa: F401  (this import selects Kokoro's own copy; overridden next)
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    EspeakWrapper.set_library(LINUX_ESPEAK_LIBRARY)
    EspeakWrapper.set_data_path(LINUX_ESPEAK_DATA)


@st.cache_resource(show_spinner=False)
def load_model():
    """The Kokoro model, loaded once and shared by every pronunciation."""
    use_system_espeak()
    import torch
    from kokoro import KModel
    device = "cuda" if torch.cuda.is_available() else "cpu"
    m = KModel(repo_id=KOKORO_REPO).to(device).eval()
    _ready["model"] = True
    return m


@st.cache_resource(show_spinner=False)
def load_voice(lang_code):
    """A Kokoro pipeline for one pronunciation (lang.voice_lang: "i" Italian, "e" Spanish, ...).
    Voices load into it on first use."""
    from kokoro import KPipeline
    pipe = KPipeline(lang_code=lang_code, repo_id=KOKORO_REPO, model=load_model())
    _ready["pipelines"].add(lang_code)
    return pipe


@st.cache_resource(show_spinner=False)
def elevenlabs_client():
    """The ElevenLabs connection, made once. The key is required: a missing key file is a clear error."""
    from pathlib import Path
    from elevenlabs.client import ElevenLabs
    key_file = Path.home() / ELEVENLABS_KEY_FILE
    if not key_file.exists():
        raise FileNotFoundError(f"ElevenLabs key file not found: {key_file}")
    client = ElevenLabs(api_key=key_file.read_text(encoding="utf-8").strip())
    _ready["elevenlabs"] = True
    return client


def prepare_voice(voice_id, lang):
    """Get this voice ready now, so a reply does not wait for it.
    Kokoro: load the model, the pronunciation (lang.voice_lang) and the voice.
    ElevenLabs: make the connection (reads the key)."""
    if voice_engine(voice_id) == "elevenlabs":
        elevenlabs_client()
        return
    load_voice(lang.voice_lang).load_voice(voice_id)


def voice_ready(voice_id, lang) -> bool:
    """True once this voice can speak at once (Kokoro: model, pronunciation and voice in memory;
    ElevenLabs: connection made)."""
    if voice_engine(voice_id) == "elevenlabs":
        return _ready["elevenlabs"]
    return lang.voice_lang in _ready["pipelines"] and voice_id in load_voice(lang.voice_lang).voices


def voice_loaded(lang_code) -> bool:
    """True once the model and this pronunciation are in memory (False only on first use)."""
    return _ready["model"] and lang_code in _ready["pipelines"]


def speak(text, voice_id, lang):
    """Say text (the character's own words, in his language) with the voice voice_id;
    return WAV bytes (16-bit, 24 kHz). The engine takes its text and language from the profile:
    Kokoro lang.voice_text + lang.voice_lang, ElevenLabs lang.elevenlabs_text + lang.elevenlabs_lang.
    A failure is raised, never answered with another voice."""
    import soundfile as sf
    if voice_engine(voice_id) == "elevenlabs":
        said = lang.elevenlabs_text(text)
        print(f"[{time.strftime('%H:%M:%S')}] ElevenLabs request: voice {voice_id}, "
              f"language {lang.elevenlabs_lang}, model {ELEVENLABS_MODEL}: {said}", flush=True)
        audio = elevenlabs_client().text_to_speech.convert(
            text=said, voice_id=voice_id, model_id=ELEVENLABS_MODEL,
            language_code=lang.elevenlabs_lang, output_format=ELEVENLABS_FORMAT)
        pcm = b"".join(audio)
        print(f"[{time.strftime('%H:%M:%S')}] ElevenLabs answer: {len(pcm)} bytes of sound "
              f"({len(pcm) / 2 / KOKORO_RATE:.1f} s)", flush=True)
        if not pcm:
            raise RuntimeError("ElevenLabs produced no audio")
        samples = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2")
        buf = io.BytesIO()
        sf.write(buf, samples, KOKORO_RATE, format="WAV", subtype="PCM_16")
        return buf.getvalue()
    pipe = load_voice(lang.voice_lang)
    chunks = [np.asarray(a, dtype=np.float32) for _, _, a in pipe(lang.voice_text(text), voice=voice_id)]
    if not chunks:
        raise RuntimeError("Kokoro produced no audio")
    buf = io.BytesIO()
    sf.write(buf, np.concatenate(chunks), KOKORO_RATE, format="WAV", subtype="PCM_16")
    return buf.getvalue()
