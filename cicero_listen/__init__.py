"""File:      __init__.py
Location:  cicero_app_v9/cicero_listen/__init__.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-11-20
Version:   9.0.0

Listen: the learner's spoken language -> sounds, matched words, pronunciation tips, grammar.
Every function takes the language profile (lang, from languages/), so the same code serves
Latin, Maori and any language added later.

From the Latin Speaking Trainer (app.py v14). The page code became functions:

    result = analyze_recording(path, settings, lang)  # slow part: recognizer + 2 OpenAI calls
    result = analyze_recording(path, settings, lang, progress, grammar=False)
    add_grammar(result, lang)                          # the grammar check on its own, later
    result = check_typed(text, settings, lang)         # typed text: the same grammar check only
    show_feedback(result, settings, lang)              # the results display (both kinds)
    u = understand(result, settings, lang)             # what the character answers, and why

Last modified: 2026-11-20 (9.0.0: the grammar check can run separately (analyze_recording(grammar=False),
                           then add_grammar), so a character can answer before it is done; understand
                           answers what was heard while the grammar check is still to come; the
                           result records how long recognizing and matching took (times))
Earlier:       2026-10-23 (v5.2: unrecognized sounds are shown in place in "What you seem to be
                           saying"; the grammar check and the character get the gap marked
                           (unrecognized), which the grammar check must keep, never guess;
                           nothing recognized = no grammar check)
Earlier:       2026-10-23 (v5: the grammar-check model comes from the language profile
                           (lang.check_model), asked through common.llm_chat; the
                           "grammar_model" listening setting is gone)
Earlier:       2026-10-21 (v4: typed English is recognized and translated into the character's
                           language instead of being "corrected"; language profile as input)
Earlier:       2026-10-21 (typed Latin gets the same grammar check and display: check_typed,
                           show_grammar shared by spoken and typed feedback)
"""
import difflib
import html
import json
import re
import time

import streamlit as st

from common import RECORDINGS_DIR, llm_chat, load_settings
from . import pronounce
from .recorder import voice_recorder  # noqa: F401  (re-exported for the pages)

# ---------- Settings (Calibrate > Listening saves these to settings/listening.json) ----------
LISTEN_DEFAULTS = {
    "vowel_length": pronounce.DEFAULT_VOWEL_LENGTH,   # off / clear / all
    "silence_seconds": 3.0,                           # recording stops after this much quiet
    "threshold": 0.015,                               # mic level that counts as sound
    "sense_threshold": 60,                            # grammar score below this = not a sensible sentence
}


def settings() -> dict:
    return load_settings("listening", LISTEN_DEFAULTS)


# ---------- The grammar check: the instructions are in each language profile (lang.grammar_prompt) ----------
# Added to every language's instructions, so English is handled the same way for all of them.
ENGLISH_RULE = """

ENGLISH INSTEAD OF {language}
If the text is plainly English (not an attempt at {language}), set english to true, put the
natural {language} translation of it in corrected, leave mistakes empty, set recognizable to
true and put the English itself in translation. Write the {language} as follows:
{writing_rules}
Otherwise set english to false.

UNRECOGNIZED SOUNDS
"(unrecognized)" marks sounds that matched no word. Keep it exactly as it is, in place, in
corrected and in translation. Never guess what it was and never count it as a mistake."""
RESPONSE_SCHEMA = {
    "name": "language_feedback",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["english", "corrected", "mistakes", "recognizable", "translation"],
        "properties": {
            "english": {"type": "boolean"},
            "corrected": {"type": "string"},
            "recognizable": {"type": "boolean"},
            "translation": {"type": "string"},
            "mistakes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["original", "correction", "explanation", "severity"],
                    "properties": {
                        "original": {"type": "string"},
                        "correction": {"type": "string"},
                        "explanation": {"type": "string"},
                        "severity": {"type": "string", "enum": ["minor", "moderate", "major"]},
                    },
                },
            },
        },
    },
}
DEDUCTION = {"minor": 5, "moderate": 10, "major": 20}


# ---------- Models (loaded once, reused across recordings and pages) ----------
_ready = {"hearing": False}


@st.cache_resource(show_spinner=False)
def load_hearing():
    h = pronounce.load_hearing()
    _ready["hearing"] = True
    return h


def hearing_loaded() -> bool:
    """True once the recognizer is in memory (False only on the first use after a restart)."""
    return _ready["hearing"]


# ---------- Processing ----------
def save_recording(audio_bytes: bytes) -> str:
    """Keep every recording so it can be replayed or run through pronounce.py."""
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    path = RECORDINGS_DIR / (time.strftime("%Y-%m-%d_%H-%M-%S") + ".webm")
    path.write_bytes(audio_bytes)
    return str(path)


def clean(word):
    """Lowercase and strip punctuation, for comparing words."""
    return re.sub(r"[^\w]", "", word.lower())


def clean_words(text):
    return [clean(w) for w in text.split() if clean(w)]


def check_grammar(text, lang):
    """One request (model: lang.check_model) -> corrected text, mistakes, grammar score, translation.
    English input: english=True, corrected = the translation into the language, no score."""
    reply = llm_chat(lang.check_model, [
        {"role": "system", "content": lang.grammar_prompt + ENGLISH_RULE.format(
            language=lang.reply_name, writing_rules=lang.writing_rules)},
        {"role": "user", "content": f"Learner said: {text}"},
    ], schema=RESPONSE_SCHEMA, exact=True)
    result = json.loads(reply)
    # A "mistake" that differs only in punctuation or capitals is not a mistake for a speaker.
    result["mistakes"] = [m for m in result["mistakes"]
                          if clean_words(m["original"]) != clean_words(m["correction"])]
    # The score is computed here from the kept mistakes, so it always matches the list.
    if result["english"]:
        result["mistakes"] = []
        result["grammar_score"] = None          # English is not graded: it is translated
    elif not result["recognizable"]:
        result["grammar_score"] = 0
    else:
        result["grammar_score"] = max(0, 100 - sum(DEDUCTION[m["severity"]] for m in result["mistakes"]))
    return result


def analyze_recording(path, cfg, lang, progress, grammar=True):
    """Everything for one recording. Errors are kept and shown, never hidden.
    progress(text) is called before each slow step, so the page can say what is happening.
    grammar=False: stop before the grammar check; add_grammar(result, lang) does it later.
    result["times"]: seconds each step took ("recognize", "match")."""
    result = {"error": None, "grammar": None, "grammar_error": None, "match": None, "path": path,
              "times": {}}
    if not hearing_loaded():
        progress("Loading the sound recognizer (first time after a restart, about a minute)…")
    hearing = load_hearing()
    progress("Recognizing the sounds you made…")
    t0 = time.perf_counter()
    symbols, certainty = pronounce.hear(path, hearing)
    result["times"]["recognize"] = time.perf_counter() - t0
    result["symbols"], result["certainty"] = symbols, certainty
    if not symbols:
        return result
    progress(f"Matching your sounds to {lang.name} words…")
    t0 = time.perf_counter()
    try:
        match = pronounce.match_words(symbols, lang)
    except Exception as e:
        result["error"] = f"Matching the sounds to {lang.name} failed: {e}"
        return result
    result["times"]["match"] = time.perf_counter() - t0
    result["match"] = match
    if grammar:
        progress("Checking your grammar…")
        add_grammar(result, lang)
    return result


def add_grammar(result, lang):
    """The grammar check for an analyzed recording (nothing recognized = no check). Errors are kept
    and shown, never hidden. Uses only the language model, never Streamlit, so it can run in the
    background while the character is already answering."""
    if not result.get("match"):
        return result
    analysis = pronounce.analyze(result["symbols"], result["match"], lang, result["certainty"])
    if analysis["words"] is not None and analysis["recognized"]:
        t0 = time.perf_counter()
        try:
            result["grammar"] = check_grammar(analysis["sentence"], lang)
        except Exception as e:
            result["grammar_error"] = str(e)
        result.setdefault("times", {})["grammar"] = time.perf_counter() - t0
    return result


def check_typed(text, cfg, lang):
    """Typed text: the same grammar check as for speech (check_grammar), nothing else.
    Errors are kept and shown, never hidden."""
    result = {"typed": True, "text": text, "grammar": None, "grammar_error": None}
    try:
        result["grammar"] = check_grammar(text, lang)
    except Exception as e:
        result["grammar_error"] = str(e)
    return result


def understand(result, cfg, lang):
    """Decide what to do with a recording. Returns a dict:
        status  "ok"      good, or only small mistakes: the character answers the corrected text;
                          grammar check still to come: he answers what was heard
                "rubbish" real words but not a sensible sentence: the character answers what was
                          actually said (so he reacts to it in character); shown as heard,
                          word-for-word English
                "none"    nothing usable heard: the character does not answer
                "error"   the grammar check itself failed: the character does not answer
        text    what the character answers (None for none/error)
        english the English shown under the learner's words
        reason  a short explanation for rubbish/none/error
    "Not a sensible sentence" = the grammar check calls it unrecognizable, or its grammar score is
    below cfg["sense_threshold"] (Calibrate > Listening)."""
    out = {"status": "none", "text": None, "english": None, "reason": None}
    if not result.get("symbols"):
        out["reason"] = "No speech sounds were heard."
        return out
    if result.get("error") or result.get("match") is None:
        out["reason"] = result.get("error") or f"The sounds could not be matched to {lang.name} words."
        return out
    r = pronounce.analyze(result["symbols"], result["match"], lang, result["certainty"], cfg["vowel_length"])
    heard = r["sentence"] if r.get("recognized") else ""
    if not heard:
        out["reason"] = f"No {lang.name} words were recognized."
        return out
    if result.get("grammar_error"):
        out.update(status="error", reason="The grammar check failed: " + result["grammar_error"])
        return out
    if result.get("grammar") is None:     # the grammar check is still to come: answer what was heard
        out.update(status="ok", text=heard, english=result["match"].get("translation"))
        return out
    g = result.get("grammar") or {}
    if not g.get("recognizable") or g.get("grammar_score", 0) < cfg["sense_threshold"]:
        out.update(status="rubbish", text=heard, english=result["match"].get("translation"),
                   reason=f"Not a sensible {lang.name} sentence.")
        return out
    out.update(status="ok", text=g["corrected"], english=g.get("translation"))
    return out


# ---------- Display (the trainer's results page, as a function) ----------
CHANGED_COLOR = "rgba(255,213,0,.35)"   # semi-transparent: works in light and dark theme


def chip(text, color):
    return (
        f'<span style="background:{color};padding:2px 6px;border-radius:4px;margin-right:4px;'
        f'font-family:Georgia,serif;font-size:1.25rem">{html.escape(text)}</span>'
    )


def big(text):
    return f'<div style="font-size:1.35rem;font-family:Georgia,serif">{html.escape(text)}</div>'


def mark_changes(said_words, corrected_text):
    """Mark which words of the corrected sentence differ from what was said."""
    corrected = corrected_text.split()
    matcher = difflib.SequenceMatcher(a=[clean(w) for w in said_words], b=[clean(w) for w in corrected])
    changed = [True] * len(corrected)
    for block in matcher.get_matching_blocks():
        for j in range(block.b, block.b + block.size):
            changed[j] = False
    return list(zip(corrected, changed))


def show_grammar(grammar, grammar_error, said_text, lang):
    """The grammar part of the feedback, the same for spoken and typed text.
    said_text: what the learner said (spoken: the matched words; typed: the text as typed)."""
    st.markdown("**Grammar**")
    if grammar_error:
        st.error(f"Grammar check failed: {grammar_error}")
        return
    if not grammar:
        return
    st.markdown(" ".join(chip(w, CHANGED_COLOR if changed else "transparent")
                         for w, changed in mark_changes(said_text.split(), grammar["corrected"])),
                unsafe_allow_html=True)
    st.caption(f"Correct {lang.name} for what you were saying. Highlighted = changed from what you said.")
    if not grammar["recognizable"]:
        st.error(f"Not graded: what you said is not recognizable {lang.name}.")
    elif not grammar["mistakes"]:
        st.success(lang.praise_grammar)
    for m in grammar["mistakes"]:
        st.markdown(f"🔤 ~~{html.escape(m['original'])}~~ → **{html.escape(m['correction'])}**  \n"
                    f"{html.escape(m['explanation'])}")
    st.markdown(f"**Translation:** {grammar['translation']}")


def show_feedback(result, cfg, lang, details=False):
    """Scores, what you said, what you seem to be saying, how to fix it, grammar, translation.
    Recomputed from the stored result (cheap), so a changed vowel-length setting shows at once.
    Typed text (check_typed) has no sounds, so it shows the grammar part only."""
    if result.get("typed"):
        grammar = result.get("grammar")
        st.metric("Grammar", grammar["grammar_score"] if grammar else "–")
        show_grammar(grammar, result.get("grammar_error"), result["text"], lang)
        return
    if not result.get("symbols"):
        st.warning("I didn't hear any speech sounds. Try again, a little louder.")
        return
    r = pronounce.analyze(result["symbols"], result["match"], lang, result["certainty"], cfg["vowel_length"])
    grammar = result.get("grammar")

    col1, col2 = st.columns(2)
    col1.metric("Pronunciation", r["score"] if r["score"] is not None else "–")
    col2.metric("Grammar", grammar["grammar_score"] if grammar else "–")
    st.caption(f"Pronunciation: the share of your sounds that matched {lang.standard} "
               "(vowel length not counted).")

    st.markdown("**What you said**")
    st.markdown(big(f"/{r['heard_ipa']}/"), unsafe_allow_html=True)
    st.caption(f"roughly: “{r['heard_rough']}”")
    if details:
        st.write(f"Recognizer output, unchanged: /{' '.join(result['symbols'])}/")
        if r["unsure"]:
            st.write("Not clearly heard: " + ", ".join(
                f"[{sym}] {c[0]:.0%} (next best [{c[1]}] {c[2]:.0%})" for sym, c in r["unsure"]))
        else:
            st.write("The recognizer was confident about every sound.")

    if result.get("error"):
        st.error(result["error"])
        return
    if r["problem"]:
        st.error("The word matcher changed the heard sounds, so its result is not used.\n\n"
                 f"heard: {r['problem'][0]}\n\nreturned: {r['problem'][1]}")
        return

    st.markdown("**What you seem to be saying**")
    st.markdown(big(r["sentence_shown"]), unsafe_allow_html=True)
    st.caption(f"“{r['translation']}”")

    st.markdown(f"**How to fix it ({lang.standard})**")
    if all(w["tips"] == [] for w in r["words"]):
        st.success(lang.praise_sounds)
    for w in r["words"]:
        if w["tips"] is None:
            st.markdown(f"**/{w['said_ipa']}/** (“{w['said_rough']}”): I couldn't match this to a {lang.name} word.")
        elif not w["tips"]:
            st.markdown(f"✅ **{w['plain']}**: good. You said /{w['said_ipa']}/ (“{w['said_rough']}”).")
        else:
            st.markdown(
                f"🗣️ **{w['plain']}**: you said **/{w['said_ipa']}/** (“{w['said_rough']}”); "
                f"{lang.standard_short} is **/{w['target_ipa']}/** (“{w['target_rough']}”).\n\n"
                + "\n".join(f"- {t}" for t in w["tips"])
            )

    show_grammar(grammar, result.get("grammar_error"), r["sentence"], lang)
