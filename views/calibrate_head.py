"""File:      calibrate_head.py
Location:  cicero_app_v10/views/calibrate_head.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-14
Version:   10.2.0

Configuration: the talking-head tuner, for any character (chosen in the top row).
Tabs in the panel: Mouth, Life (his own speaking style), Emotions, Hair, Voice, Listening, Body, Demos.
With the Listening tab open, a test recorder is shown under the tuner.
Under Play, the Speak row: one of his "Ask him" sentences (a drop-down list), or an uploaded wav.
Save settings writes settings/mouth_shapes.json, his voice into personas.json, and the
listening settings into settings/listening.json, the demo lists into settings/demos.json.
All characters share the CC5 rig, so the mouth shapes, hair and emotions are shared; the
speaking style and the voice are his own.

Last modified: 2026-12-14 (10.2.0: opened with Configure, it shows the conversation page's character (every
                           time, not only the first); Back goes to the address of the character
                           configured last (e.g. .../dali))
Earlier:       2026-12-11 (10.1.0: the Voice tab lists every voice (Kokoro and ElevenLabs, talk.VOICES);
                           his sentence is made by cicero_talk from his own words and his language
                           profile. If the chosen voice cannot speak, the status line says so and asks
                           for another voice; the details go to the console. No other voice is used)
Earlier:       2026-11-24 (9.1.0: Demos tab: which characters the plain link shows, and the one-word demo
                           lists (?latin and so on); Save settings writes settings/demos.json)
Earlier:       2026-11-03 (7.2.6: top row: Back and his name above his face, "Configuration" above the panel; no
                           "Character:" label)
Earlier:       2026-11-03 (7.2.5: the character's name in the Character list is a title: 1.5rem, bold)
Earlier:       2026-11-03 (7.2.4: his sentence is made only once the tuner says his head is on screen,
                           so the busy server does not hold up the head's own loading)
Earlier:       2026-11-03 (7.2.3: the page is drawn first (tuner, tabs, Speak row), then his sentence is
                           made, with a visible status line ("Loading his voice…", "Making his
                           sentence…"), so the page never looks frozen; sentences are kept for the
                           whole app run)
Earlier:       2026-11-03 (7.2.1: Listening is a tab here (it was a page of its own); its test recorder
                           is under the tuner while the tab is open)
Earlier:       2026-11-03 (v7.7: a voice clicked in the Voice tab is used for his sentence (Play / Speak
                           row), not played by itself; Listening link in the top row; the Voice tab's
                           own "Speak it" is gone)
Earlier:       2026-11-03 (v7.6: the top row is one line: Back · Configuration · Character: [list])
Earlier:       2026-11-03 (v7.5: the test sentence is chosen from a drop-down list of all his "Ask him"
                           sentences, in his language and his saved voice)
Earlier:       2026-11-03 (v7.4: "his last reply" removed from the Speak row)
Earlier:       2026-11-03 (v7.3: choose the character here; the test sentence is his first "Ask him"
                           sentence, in his language and his saved voice; the Speak choices are
                           buttons in the tuner, under Play)
Earlier:       2026-11-03 (v7.2: the Speak line is under the tuner, near the bottom of the window)
Earlier:       2026-11-03 (v7.1: called Configuration; compact top row (Back, title, Speak); the
                           tuner fills the window's height; Voice tab: choose his voice and hear
                           it on his face; Save stores it in personas.json)
Earlier:       2026-11-03 (v7: the tuner knows the character, for his own speaking style;
                           tabs Mouth, Life, Emotions, Hair)
Earlier:       2026-10-21 (v4: uses the current character's head model)
"""
import time
import traceback

import streamlit as st

import cicero_listen as listen
import cicero_talk as talk
import languages
from cicero_head import SHAPES_FILE, cicero_speak
from common import SETTINGS_DIR, save_settings

# This page only: less empty space above the top row, so the tuner gets more of the window
st.markdown("<style>[data-testid='stMainBlockContainer'], .block-container "
            "{ padding-top: 1.2rem !important; }</style>", unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def made_sentences() -> dict:
    """Sentences already made, {(text, voice): wav}, kept for the whole app run (every visitor)."""
    return {}


# ---------- Top row: Back · his name (above his face) · Configuration (above the panel) ----------
names = list(talk.PERSONAS)
if "cal_open" in st.session_state:                   # opened with Configure: that page's character
    st.session_state.cal_character = st.session_state.pop("cal_open")
elif "cal_character" not in st.session_state:        # opened some other way: the last character talked to
    st.session_state.cal_character = st.session_state.get("last_character", names[0])
back, pick, title = st.columns([0.7, 2.3, 4], vertical_alignment="center")
# the tuner's panel is 580 px wide at the right edge: the title starts where the panel starts
title.markdown("<div style='width:580px; max-width:100%; margin-left:auto'><h3 style='margin:0'>Configuration</h3></div>",
               unsafe_allow_html=True)
status_box = st.empty()               # what is being made right now (shown under the top row)
name = pick.selectbox("Character", names, key="cal_character", label_visibility="collapsed")
back.page_link(st.session_state.character_pages[name], label="← Back")   # to the character configured last
st.markdown("<style>.st-key-cal_character *, .st-key-cal_character input "     # his name: a title
            "{ font-size: 1.5rem !important; font-weight: 700 !important; }</style>", unsafe_allow_html=True)
persona = talk.PERSONAS[name]
lang = languages.get(persona["language"])

# ---------- What he says (chosen in the tuner's Speak row, under Play) ----------
src_key = f"cal_src_{name}"                           # each character remembers his own choice
src = st.session_state.get(src_key, "sentence")
sentences = [{"text": t["text"], "english": t["english"]} for t in persona["try"]]   # his "Ask him" list
chosen = st.session_state.get(f"cal_sentence_{name}", 0)          # which sentence of the list
voice_now = st.session_state.get(f"cal_voice_{name}", persona["default_voice"])   # chosen in the Voice tab
wav, to_make = None, None
if src == "sentence" and sentences:
    text = sentences[chosen]["text"]
    wav = made_sentences().get((text, voice_now))
    if wav is None:
        to_make = text                                # made after the page is drawn (see the end)
elif src == "upload":
    wav = st.session_state.get(f"cal_upload_{name}")
autoplay = st.session_state.pop("cal_new", False) if wav is not None else False   # a new choice: he says it at once
plays = st.session_state.setdefault("cal_plays", 0)  # raised by each choice, so the same sentence plays again

voices = dict(choices=talk.VOICES, current=persona["default_voice"])
sources = dict(current=src, sentences=sentences, chosen=chosen)
lcfg = st.session_state.get("cal_listen") or listen.settings()   # listening settings as they are now
listening = dict(values=lcfg, defaults=listen.LISTEN_DEFAULTS, vowel_modes=listen.pronounce.VOWEL_LENGTH_MODES)
# One tuner per character (his own head, style and voice); it fills the window down to the bottom
asked = cicero_speak(wav, model=persona["head_model"], character=name, tune=True, autoplay=autoplay,
                     height="window", key=f"tuner_{name}", voices=voices, sources=sources, play_count=plays,
                     listening=listening,
                     demos=dict(settings=talk.demo_settings(),
                                characters=[dict(name=n, language=p["language"]) for n, p in talk.PERSONAS.items()]))

# ---------- What the tuner asked for ----------
if asked.get("ready"):                               # his head is on screen: his sentence can be made now
    st.session_state[f"cal_ready_{name}"] = True
if asked.get("saved_listening"):                     # Save settings: the listening settings
    save_settings("listening", asked["saved_listening"])
    st.session_state.cal_listen = asked["saved_listening"]
if asked.get("saved_demos"):                         # Save settings: the demo lists
    talk.save_demo_settings(asked["saved_demos"])
if asked.get("saved_voice") and asked["saved_voice"] != persona["default_voice"]:
    talk.save_default_voice(name, asked["saved_voice"])
    st.rerun()                                       # the sentence is remade in his new voice
if asked.get("tab"):                                 # the Listening tab opened or left: show / hide the test
    st.session_state.cal_tab = asked["tab"]
    st.rerun()
if asked.get("listen"):                              # Listening tab: values changed (used by the test at once)
    st.session_state.cal_listen = asked["listen"]
    st.rerun()
if asked.get("source"):                              # Speak row: a sentence chosen in the list
    st.session_state[f"cal_sentence_{name}"] = int(asked["source"].split(":")[1])   # "sentence:N"
    st.session_state[src_key] = "sentence"
    st.session_state.cal_new = True
    st.session_state.cal_plays += 1
    st.rerun()
if asked.get("upload"):                              # Speak row: Upload a wav…
    st.session_state[f"cal_upload_{name}"] = asked["upload"]
    st.session_state[src_key] = "upload"
    st.session_state.cal_new = True
    st.session_state.cal_plays += 1
    st.rerun()
if asked.get("try_voice"):                           # Voice tab, a voice clicked: his sentence is remade
    st.session_state[f"cal_voice_{name}"] = asked["try_voice"]   # in it; ▶ Play or the Speak row plays it
    if src != "upload":
        st.session_state[src_key] = "sentence"
    st.rerun()

# ---------- Listening tab open: the test recorder, under the tuner ----------
if st.session_state.get("cal_tab") == "listening":
    st.markdown(f"#### Test: say something in {lang.name}")
    if not listen.hearing_loaded():
        with st.spinner("Loading the sound recognizer (first time after a restart, about a minute)…"):
            listen.load_hearing()
    audio = listen.voice_recorder(silence_seconds=lcfg["silence_seconds"], threshold=lcfg["threshold"],
                                  key="cal_recorder")
    if audio is not None:
        if st.session_state.get("cal_result_id") != audio.id:          # a new recording: analyze it
            path = listen.save_recording(audio.getvalue())
            progress = st.empty()
            st.session_state.cal_result = listen.analyze_recording(path, lcfg, lang,
                                                                   lambda t: progress.info("⏳ " + t))
            progress.empty()
            st.session_state.cal_result_id = audio.id
        result = st.session_state.cal_result
        st.audio(audio.getvalue(), format=audio.mime)
        listen.show_feedback(result, lcfg, lang, details=True)
        u = listen.understand(result, lcfg, lang)
        if u["status"] == "ok":
            st.success(f"Understood. {name} would answer: **{u['text']}**")
        elif u["status"] == "rubbish":
            st.warning(f"Not a sensible sentence. {name} would react to what was said: **{u['text']}**")
        else:
            st.error(f"Not understood: {u['reason']}")

st.caption(f"Settings: {SHAPES_FILE} · {SETTINGS_DIR / 'listening.json'} · {SETTINGS_DIR / 'demos.json'} · "
           f"voice: {talk.PERSONAS_FILE}")

# ---------- Last: make his sentence, now that the whole page is on screen ----------
if to_make is not None and st.session_state.get(f"cal_ready_{name}"):
    try:
        if not talk.voice_ready(voice_now, lang):
            status_box.info(f"⏳ Loading {name}'s voice (the first time after a restart takes a while)…")
            talk.prepare_voice(voice_now, lang)
        status_box.info(f"⏳ Making {name}'s sentence in {lang.name}…")
        made_sentences()[(to_make, voice_now)] = talk.speak(to_make, voice_now, lang)
    except Exception:                                 # this voice cannot speak: say so, ask for another
        print(f"[{time.strftime('%H:%M:%S')}] Voice {voice_now} failed for {name}: "
              + traceback.format_exc(), flush=True)
        status_box.warning(f"This voice can't speak right now. Choose another voice for {name} in the Voice tab.")
    else:
        st.rerun()                                    # the tuner gets the sentence; status line gone
