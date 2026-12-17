"""File:      conversation.py
Location:  cicero_app_v10/views/conversation.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-14
Version:   10.2.2

Conversation: speak (or type) to a character; he answers in his language, aloud, with his face.
The characters come from personas.json, their languages from languages/.

Last modified: 2026-12-14 (10.2.2: debug line in the console for EVERY update handed to the head (clock time,
                           reply, sentences with sound sizes, or none, and the mood), matching the browser
                           console's lines; for finding the lost first sentence, to be removed afterwards)
Earlier:       2026-12-14 (10.2.1: debug line in the console each time sentences of his reply are sent to the
                           head: which reply (the same id the browser console shows), which sentences)
Earlier:       2026-12-14 (10.2.0: the character is the one in the address (e.g. .../dali, made in app.py);
                           the plain address goes to the first character of the list at his own
                           address. Choosing another character in "Talk with" goes to his address.
                           An address names its character even if the demo list does not have him
                           (he is added to the list). Configure opens Configuration on this
                           character. Console lines for both)
Earlier:       2026-12-11 (10.1.0: his voice may be a Kokoro or an ElevenLabs voice: the page hands
                           cicero_talk his own words and his language profile, and cicero_talk does
                           the rest. If his voice cannot speak, the page says so and points to
                           Configuration (Voice tab); the reply stays as text; the details go to the
                           console. No other voice is used)
Earlier:       2026-12-06 (9.3.0: the page uses the character's pronoun (personas.json): Ask him / Ask
                           her, About him / About her, "…is thinking about his / her answer")
Earlier:       2026-11-24 (9.2.0: a character not made in Character Creator 5 (e.g. from Mixamo or Meshy): a
                           note under "Talk with" says he speaks without moving his lips; no lip
                           movements are made for him (no Rhubarb); one console line when he is chosen)
Earlier:       2026-11-24 (9.1.0: demo lists: a one-word link (e.g. ?latin) shows only that demo list's
                           characters in "Talk with"; the plain link shows the default set; an unknown
                           word shows a short note and the default set. The word is kept for the whole
                           visit (Configure and Back keep it). Lists: Configuration, Demos tab)
Earlier:       2026-11-20 (9.0.2: each sentence of his answer is voiced as soon as it is complete, while
                           the rest of the answer is still arriving, so he starts talking earlier)
Earlier:       2026-11-20 (9.0.1: each sentence's sound is sent to the browser only once (the page used to
                           send all of the reply's sentences again with every new one))
Earlier:       2026-11-20 (9.0.0: faster replies. He answers without waiting for the grammar check
                           (spoken: he answers what was heard; typed: he answers what was typed, also
                           English); the check runs in the background and its result appears under the
                           learner's words when it is ready. His reply is voiced one sentence at a time:
                           he starts talking as soon as the first sentence is ready, and the next ones
                           are made while he talks. Debug lines in the console for every step, with the
                           clock time, how long the step took and the time since the learner spoke)
Earlier:       2026-11-03 (7.3.0: his face reacts as soon as his mood is known: his answer is fetched in the
                           background, piece by piece; its first line is his mood about what the
                           learner said, and the page redraws with his face reacting at once; the
                           reply text follows when the whole answer is in)
Earlier:       2026-11-03 (7.2.7: debug lines in the console for each turn: what the user said, what the
                           character feels, what he answers, each with the clock time)
Earlier:       2026-11-03 (7.2.6: the name in the "Talk with" list is 1.5rem, the size of Streamlit's "####" titles)
Earlier:       2026-11-03 (7.2.5: the character's name in the "Talk with" list is as large and bold as the
                           page's titles (What to do, Ask him); 7.2.4's style did not reach the text)
Earlier:       2026-11-03 (7.2.3: "Talk with" and the character list on one line)
Earlier:       2026-11-03 (7.2.2: the middle column is wider, the right column narrower (columns 1.6 : 2.6 : 2.4))
Earlier:       2026-11-03 (7.2.1: About him in the middle column; "Talk with" under his face; Send text,
                           Clear and Configure on one line under the typing box; "Ask him" scrolls when
                           it is long; st.iframe instead of the retired components.html)
Earlier:       2026-11-03 (v7.2: one Configure button instead of the Calibrate links (the Listening
                           page is linked from the Configuration page))
Earlier:       2026-11-03 (v7.1: the voice is chosen in Configuration (its Voice tab); Calibrate
                           links: Configuration, Listening)
Earlier:       2026-11-03 (v7: his reply carries his mood: the text appears and his face reacts as
                           soon as the reply arrives, and his voice follows on the next pass; Play
                           repeats a reply with its mood. The voice is chosen in Configuration
                           (saved in personas.json): the voice dropdown and re-voicing are gone from
                           this page. Calibrate links: Mouth & motion, Voice, Listening)
Earlier:       2026-10-25 (v6: "Ask him" buttons send their text without a grammar check: the
                           phrases are prepared, so there is nothing to correct)
Earlier:       2026-10-23 (v5: the reply uses the language's model; the timing line names it)
Earlier:       2026-10-21 (v4: typed English is translated into his language, and he receives
                           the translation; any character from personas.json, each with his own language,
                           voice, head, avatar and "About him"; Latin is no longer built in)
Earlier:       2026-10-21 (Play buttons; voice dropdown in the left column; patience warning;
                           changing the voice re-voices the latest reply; voice and recognizer
                           load when the page opens; "Ask him" suggestions are buttons;
                           typed Latin gets the same grammar check as speech;
                           "Ask him": English line above each Latin button; Calibrate links moved
                           to the bottom of the left column)
Earlier:       2026-10-20 (Kokoro voice with a voice dropdown; timing line under each reply)

Page layout (desktop), three columns, no sidebar:
  left   = patience warning, what to do, "Ask him" list (each English line above its button; the
           button sends its text to the character as if typed; scrolls when it is long)
  middle = the character's face, "Talk with" (character choice), record button, typing field,
           Send text · Clear · Configure on one line, About him
  right  = the conversation in strict time order (oldest at top, newest at bottom), in a
           fixed-height window that scrolls itself to the newest message after every update

One turn, in three steps, so everything appears as soon as it is ready:
  step 1: record -> listen (sounds, words, pronunciation) -> show what they said; the grammar check
          starts in the background (typed text: only the grammar check, in the background)
  step 2: the character's answer (OpenAI), fetched piece by piece: its first line is his mood about
          what was said -> his face reacts at once; then the whole answer -> show the reply
  step 3: one sentence per pass: voice (Kokoro or ElevenLabs) -> lip timing (Rhubarb) -> he says it; the first
          sentence plays while the next is made
  When the grammar check is done, its result appears under the learner's words (Details).
  Each reply shows how long each of these took, under the reply; the console shows every step.
  The learner's feedback is shown, never spoken. Colours come from .streamlit/config.toml only.
"""
import html
import threading
import time
import traceback

import streamlit as st

import cicero_listen as listen
import cicero_talk as talk
import languages
from cicero_head import cicero_speak, mouth_cues, skeleton, skeleton_note
from common import APP_DIR


# ---------- State ----------
def reset():
    st.session_state.messages = []          # {"role": user/assistant/warning/error, "content", ...}
    st.session_state.friend = talk.new_friend_state()
    st.session_state.head_parts = []        # what the head says: the latest reply's sentences (wavs) so far
    st.session_state.head_turn = None       # which reply they belong to
    st.session_state.head_more = False      # True = more of its sentences are still being made
    st.session_state.head_sent = 0          # how many of head_parts the browser already has
    st.session_state.play_count = 0         # raised by a Play button: the head says head_parts again
    st.session_state.turn_t0 = None         # when the learner last spoke (for the console timings)
    st.session_state.head_mood = None       # the mood the head shows (latest reply, or a replayed one)
    st.session_state.pending = False        # True = the learner has spoken, the answer is still to come
    st.session_state.voice_pending = False  # True = his reply is shown, its voice is still to come
    st.session_state.answer_job = None      # his answer while it is being fetched (step 2)


if "messages" not in st.session_state or "head_parts" not in st.session_state:
    reset()


def ask_suggestion(text):
    """An "Ask him" button: send its text to the character. No grammar check: the button phrases
    are prepared in advance, so there is nothing to correct."""
    st.session_state.messages.append({"role": "user", "content": text, "feedback": None})
    st.session_state.turn_t0 = time.perf_counter()
    st.session_state.pending = True

lcfg = listen.settings()


def chosen():
    """"Talk with": another character was chosen; this run goes to his address (below)."""
    st.session_state.go_to = st.session_state.talk_with


PAGES = st.session_state.character_pages      # one page per character (app.py)
go = st.session_state.pop("go_to", None)
if go and go != st.session_state.page_character:
    print(f"[{time.strftime('%H:%M:%S')}] Talk with: {go} -> address /{talk.PERSONAS[go]['link']}", flush=True)
    st.switch_page(PAGES[go])

# ---------- Page: what to do | face | conversation ----------
help_col, face_col, chat_col = st.columns([1.6, 2.6, 2.4], gap="large")

with face_col:
    face_box = st.container()            # his face is drawn here, above "Talk with" (once he is known)
    talk_label, talk_pick = st.columns([1, 3], vertical_alignment="center")   # "Talk with" and the list, one line
    talk_label.markdown("**Talk with:**")
    if st.query_params:                  # a one-word link (?latin): its demo list, kept for the visit
        st.session_state.demo_word = next(iter(st.query_params)).strip().lower() or None
    shown, demo_note = talk.visible_characters(st.session_state.get("demo_word"))
    character = st.session_state.page_character        # whose address this is
    if character is None:                # the plain address: the first character, at his own address
        print(f"[{time.strftime('%H:%M:%S')}] Plain address -> {shown[0]} "
              f"(address /{talk.PERSONAS[shown[0]]['link']})", flush=True)
        st.switch_page(PAGES[shown[0]])
    if character not in shown:           # his address names him: he is in the list even if the demo
        shown = [character] + shown      # list does not have him
    st.session_state.talk_with = character
    character = talk_pick.selectbox("Talk with", shown, label_visibility="collapsed",
                                    key="talk_with", on_change=chosen)
    if demo_note:
        st.caption(demo_note)
    st.markdown("<style>.st-key-talk_with *, .st-key-talk_with input "        # his name: a title, as large as
                "{ font-size: 1.5rem !important; font-weight: 700 !important; }</style>",   # "#### What to do"
                unsafe_allow_html=True)
    persona = talk.PERSONAS[character]
    if st.session_state.get("last_character") != character:
        reset()
        st.session_state.last_character = character
    face_note = skeleton_note(character, persona["head_model"])   # None: made in CC5, his face moves
    has_face = face_note is None
    if face_note:
        st.caption(face_note)

pron = talk.PRONOUNS[persona["pronoun"]]          # his / her words on the page
lang = languages.get(persona["language"])          # everything about his language
AVATAR = str(APP_DIR / persona["avatar"])

with help_col:
    st.warning("This page is slow. After you speak or type, it can take a while before "
               f"{character} answers. Please be patient.")
voice_id = persona["default_voice"]                 # his voice: chosen in Configuration > Voice tab
# shown when his voice cannot speak (the details go to the console)
VOICE_HELP = (f"{character}'s voice can't speak right now. Choose another voice for "
              f"{pron['object']} in Configuration (Voice tab).")


def debug(text):
    """A debug line in the console: the clock time, the text, and the time since the learner spoke."""
    t0 = st.session_state.get("turn_t0")
    since = f"   [{time.perf_counter() - t0:5.1f} s since you spoke]" if t0 else ""
    print(f"[{time.strftime('%H:%M:%S')}] {text}{since}", flush=True)


if st.session_state.get("demo_logged", "-") != st.session_state.get("demo_word"):
    st.session_state.demo_logged = st.session_state.get("demo_word")
    debug(f"Link: {'?' + st.session_state.demo_logged if st.session_state.demo_logged else 'plain'}"
          f" -> {', '.join(shown)}" + (f"  ({demo_note})" if demo_note else ""))
if st.session_state.get("skeleton_logged") != character:
    st.session_state.skeleton_logged = character
    skel = skeleton(persona["head_model"])
    debug(f"{character}: {persona['head_model']}, skeleton {skel['type']}"
          + (f" (bone names start with \"{skel['prefix']}\")" if skel.get("prefix") is not None else "")
          + (f". {face_note}" if face_note else ""))


# ---------- The grammar check, in the background (he does not wait for it) ----------
def start_grammar(msg, typed):
    """Start the grammar check for the learner's message msg. It runs in the background (only the
    language model, no Streamlit calls), and merge_grammar puts its result on the page."""
    job = {"done": False, "seconds": None}
    fb = msg["feedback"]

    def run():
        t0 = time.perf_counter()
        if typed:
            msg["feedback"] = listen.check_typed(msg["content"], lcfg, lang)   # errors kept inside
        else:
            listen.add_grammar(fb, lang)                                       # errors kept inside
        job["seconds"] = time.perf_counter() - t0
        job["done"] = True

    msg["grammar_job"] = job
    threading.Thread(target=run, daemon=True).start()


def merge_grammar():
    """Finished grammar checks: their result goes under the learner's words (on this pass)."""
    for m in st.session_state.messages:
        job = m.get("grammar_job")
        if not job or not job["done"]:
            continue
        del m["grammar_job"]
        fb = m["feedback"]
        g = fb.get("grammar")
        debug(f"Grammar check done in {job['seconds']:.2f} s"
              + (f" (failed: {fb['grammar_error']})" if fb.get("grammar_error") else ""))
        if fb.get("typed"):
            if g and g["english"]:           # typed English: shown with its translation
                m["english_typed"] = m["content"]
                m["translated"] = g["corrected"]
        else:
            u = listen.understand(fb, lcfg, lang)
            if u["status"] == "rubbish":     # not a sensible sentence: keep the word-for-word English
                m["rubbish"] = True
            elif u["status"] == "ok":
                m["english"] = u["english"]


# ---------- Rendering ----------
def play(i):
    """Play button: the head says reply i again, with his face and the mood he had."""
    msg = st.session_state.messages[i]
    st.session_state.head_parts = list(msg["parts"])
    st.session_state.head_turn = msg["turn"]
    st.session_state.head_more = False
    st.session_state.head_sent = 0           # Play starts over: all its sentences are sent
    st.session_state.play_count += 1
    if msg.get("mood"):
        st.session_state.head_mood = {**msg["mood"], "id": f"play-{st.session_state.play_count}"}


def render(msg, i):
    # Notices and errors: shown with Streamlit's standard assistant (robot) icon, not his face
    if msg["role"] == "warning":
        with st.chat_message("assistant"):
            st.warning(msg["content"])
        return
    if msg["role"] == "error":
        with st.chat_message("assistant"):
            st.error("Something failed:")
            st.code(msg["content"], language="text")
        return
    avatar = AVATAR if msg["role"] == "assistant" else None
    with st.chat_message(msg["role"], avatar=avatar):
        if msg["role"] == "assistant":
            native, english = talk.split_reply(msg["content"])
            if native:
                st.markdown("<div style='font-style:italic;font-size:1.1rem'>"
                            + html.escape(native).replace("\n", "<br>") + "</div>",
                            unsafe_allow_html=True)
            if english:
                st.markdown(english)
            if msg.get("parts") and not msg.get("voicing"):
                st.button("▶ Play", key=f"play_{i}", on_click=play, args=(i,))
            if msg.get("timing"):
                st.markdown(
                    "<div style='font-size:0.85rem; border:1px solid #7a7a7a; border-radius:6px; "
                    "padding:3px 8px; margin-top:4px'>⏱ " + html.escape(msg["timing"]) + "</div>",
                    unsafe_allow_html=True)
        else:
            fb = msg.get("feedback")
            if fb and not fb.get("typed"):   # spoken: like his replies, with the English below it
                st.markdown("<div style='font-style:italic;font-size:1.1rem'>"
                            + html.escape(msg["content"]) + "</div>", unsafe_allow_html=True)
                if msg.get("english"):
                    st.markdown(msg["english"] + (" *(word for word)*" if msg.get("rubbish") else ""))
                if msg.get("rubbish"):
                    st.warning(f"Grammar: not a sensible {lang.name} sentence. See Details.")
            elif msg.get("english_typed"):   # typed in English: as typed, then its translation
                st.markdown(msg["english_typed"])
                st.markdown(f"*In {lang.name}:*")
                st.markdown("<div style='font-style:italic;font-size:1.1rem'>"
                            + html.escape(msg["translated"]) + "</div>", unsafe_allow_html=True)
            else:                        # typed in his language: shown as typed
                st.markdown(msg["content"])
            if fb and not msg.get("english_typed"):     # English is translated, not graded
                g = fb.get("grammar") or {}
                gs = g.get("grammar_score")
                if fb.get("typed"):          # typed: grammar only (no sounds to judge)
                    scores = f"grammar {gs if gs is not None else '–'}"
                else:
                    r = listen.pronounce.analyze(fb["symbols"], fb["match"], lang, fb["certainty"],
                                                 lcfg["vowel_length"]) if fb.get("match") else {}
                    ps = r.get("score")
                    scores = (f"pronunciation {ps if ps is not None else '–'} · "
                              f"grammar {gs if gs is not None else '–'}")
                with st.expander(f"Details ({scores})"):
                    listen.show_feedback(fb, lcfg, lang)


ASK_ROW = 76               # pixels per "Ask him" sentence (English line + button)
ASK_MAX = 420              # pixels: a longer "Ask him" list scrolls inside this height


def what_to_do():
    st.markdown("#### What to do")
    st.markdown(
        "1. Press **Start recording**.\n"
        f"2. Say something in {lang.name}, then pause.\n"
        "3. Listen to the answer.\n\n"
        "Or type in the box and press **Enter**.\n\n"
        "Open **Details** under your words for grammar tips "
        "(and pronunciation tips when you speak).")
    if persona["try"]:
        st.markdown(f"#### Ask {pron['object']}")
        # each sentence takes about ASK_ROW pixels; a long list scrolls inside ASK_MAX
        with st.container(height=min(ASK_MAX, ASK_ROW * len(persona["try"]) + 16), border=False):
            for n, t in enumerate(persona["try"]):     # English, then its button in his language
                st.caption(t["english"])
                st.button(t["text"], key=f"try_{n}", on_click=ask_suggestion, args=(t["text"],),
                          use_container_width=True)


with face_box:
    # debug (for finding the lost first sentence; to be removed): every update handed to the head,
    # in the same words as the browser console's "update:" lines
    _new = len(st.session_state.head_parts) - st.session_state.head_sent
    _reply = f"{st.session_state.head_turn}-{st.session_state.play_count}"
    _mood = st.session_state.head_mood
    debug("Head update: "
          + (f"reply {_reply}: sentence {st.session_state.head_sent + 1}"
             + (f"-{len(st.session_state.head_parts)}" if _new > 1 else "")
             + (" (more coming)" if st.session_state.head_more else " (last)")
             + ", sound " + " + ".join(f"{len(bytes(w)):,} bytes" for w in st.session_state.head_parts[st.session_state.head_sent:])
             if _new > 0 else
             f"reply {_reply}: no new sentences (first {st.session_state.head_sent + 1})" if st.session_state.head_parts
             else "no reply")
          + f" · mood {_mood['name'] + ' ' + _mood['id'] if _mood else 'none'}")
    cicero_speak(model=persona["head_model"], character=character,
                 mood=st.session_state.head_mood, height=460,
                 key=f"head_{persona['head_model']}", play_count=st.session_state.play_count,
                 parts=st.session_state.head_parts[st.session_state.head_sent:] if st.session_state.head_parts
                 else None, first=st.session_state.head_sent,
                 turn=st.session_state.head_turn, more=st.session_state.head_more)
    st.session_state.head_sent = len(st.session_state.head_parts)   # sent once, never again
with face_col:
    audio = listen.voice_recorder(silence_seconds=lcfg["silence_seconds"],
                                  threshold=lcfg["threshold"], key="conversation_recorder")
    with st.form("typed", clear_on_submit=True, border=False):
        typed = st.text_input("Or type", label_visibility="collapsed",
                              placeholder=f"Type to {character} in {lang.name} or English, then press Enter")
        # one line: Send text · Clear · Configure. Each is True only on the run it was pressed;
        # Enter in the typing box counts as the first one, Send text.
        b_send, b_clear, b_conf = st.columns(3)
        sent = b_send.form_submit_button("Send text", use_container_width=True)
        clear = b_clear.form_submit_button("Clear", use_container_width=True)
        configure = b_conf.form_submit_button("Configure", use_container_width=True)
    st.markdown(f"#### About {pron['object']}")
    st.markdown(persona["about"])
if clear:                                # start the conversation over, same character
    reset()
    st.rerun()
if configure:                            # all settings: mouth, life, emotions, hair, voice, listening
    st.session_state.cal_open = character            # Configuration opens on this character
    debug(f"Configure: {character}")
    st.switch_page("views/calibrate_head.py")

CHAT_HEIGHT = 680          # pixels; the conversation window scrolls inside this height

# Scrolls the conversation window to its newest message. It finds the marker placed after the
# last message, walks up to the scrolling window around it and scrolls that to the bottom.
# Tried several times because Streamlit draws the messages a moment after this runs.
SCROLL_TO_NEWEST = """
<script>
(function () {
  const doc = window.parent.document;
  function down() {
    const end = doc.getElementById("chat-end");
    if (!end) return;
    // The NEAREST scrolling box around the marker is the conversation window. It is chosen by
    // its style, not by whether it is full yet: otherwise, while the conversation is still short,
    // the search ran past it and scrolled the whole PAGE, pushing the newest message off screen.
    let el = end.parentElement;
    while (el && !/(auto|scroll)/.test(window.parent.getComputedStyle(el).overflowY)) {
      el = el.parentElement;
    }
    if (el && el !== doc.scrollingElement && el !== doc.body && el !== doc.documentElement) {
      el.scrollTop = el.scrollHeight;
    }
  }
  [0, 100, 300, 700, 1500, 3000].forEach(t => setTimeout(down, t));
})();
</script>
<!-- messages: %d -->
"""

merge_grammar()                          # finished grammar checks: shown on this pass

with chat_col:
    window = st.container(height=CHAT_HEIGHT)
    with window:
        if not st.session_state.messages:
            st.caption("Your conversation will appear here.")
        for i, m in enumerate(st.session_state.messages):   # strict time order: oldest first, newest last
            render(m, i)
        status_box = st.empty()     # where the next message will appear; shows progress until then
        st.markdown('<div id="chat-end"></div>', unsafe_allow_html=True)
    # the message count is in the HTML, so this runs again every time a message is added
    st.iframe(SCROLL_TO_NEWEST % len(st.session_state.messages), height=1)

with help_col:
    what_to_do()


_status_count = [0]


def status(text):
    """Show progress at the bottom of the conversation, where the next message will appear.
    The next message takes this spot (it is drawn there on the following pass)."""
    _status_count[0] += 1
    with status_box.container():
        st.info("⏳ " + text)
        st.iframe(SCROLL_TO_NEWEST % (1000 + _status_count[0]), height=1)   # keep it in view


def note(kind, text):
    """A notice ('warning') or failure ('error') becomes a permanent line in the conversation."""
    st.session_state.messages.append({"role": kind, "content": text})


def chat_history():
    """Only what was said, for the character: notices and errors are not part of the conversation."""
    return [m for m in st.session_state.messages if m["role"] in ("user", "assistant")]


# ---------- Step 2: the character answers the last thing the learner said (mood, then text) ----------
# His answer is fetched in the background, piece by piece. Its first line is his mood about what
# the learner said: as soon as that line is in, the page redraws with his face reacting (2a);
# the reply text follows on the next redraw, when the whole answer is in (2b).
def show_mood(mood):
    """His face shows this mood from the next redraw on (a new id starts a new reaction)."""
    st.session_state.head_mood = {**mood, "id": f"reply-{len(st.session_state.messages)}-{time.time()}"}
    debug(f"{character} feels: {mood['name']} {mood['strength']:.2f}")


def start_answer():
    last = chat_history()[-1]
    user_text = last["content"]          # he answers this at once; the grammar check runs alongside
    debug(f"User: {user_text}")
    turn = f"reply-{time.time():.3f}"    # this reply's id (the head and the Play button use it)
    reply = talk.friend_turn(persona, st.session_state.friend, user_text)
    if reply is not None:                # the prepared friend question: no AI, no mood line
        mood = {"name": "neutral", "strength": 0.0}
        show_mood(mood)
        finish_answer(reply, mood, "", new_voicing(turn))
        return
    # the AI's answer, in the background; job["text"] grows as the answer arrives
    job = {"text": "", "done": False, "error": None, "mood": None, "seconds": None,
           "voicing": new_voicing(turn)}
    system, history = talk.system_prompt(persona, st.session_state.friend, lang), chat_history()

    def fetch():                         # runs in the background: no Streamlit calls in here
        t0 = time.perf_counter()
        try:
            job["text"] = talk.ask(system, history, lang, on_text=lambda t: job.__setitem__("text", t))
        except Exception:
            job["error"] = traceback.format_exc()
        job["seconds"] = time.perf_counter() - t0
        job["done"] = True

    threading.Thread(target=fetch, daemon=True).start()
    st.session_state.answer_job = job


def finished_sentences(text):
    """The sentences of his answer (in his language) that are already complete, while the answer
    is still arriving. A sentence counts once the next one has begun; the last one only when its
    << >> block is closed. A short piece is not final yet: split_sentences may still join the next
    piece to it."""
    i = text.find("<<")
    if i < 0:
        return []
    native = text[i + 2:]
    j = native.find(">>")
    if j >= 0:                           # his whole sentence block is in
        return talk.split_sentences(native[:j])
    ends = list(talk.SENTENCE_END_RE.finditer(native))
    if not ends:
        return []
    out = talk.split_sentences(native[:ends[-1].start()])
    if out and len(out[-1]) < talk.MIN_SENTENCE:
        out = out[:-1]
    return out


def wait_answer():
    """2a: wait for his mood line, show it on his face (returns; the page redraws).
    2b: while the rest arrives, each sentence is voiced as soon as it is complete, and he starts
    talking (returns after each one; the page redraws). When the whole answer is in, it is shown."""
    job = st.session_state.answer_job
    status(f"{character} is thinking about {pron['possessive']} answer…")
    if job["mood"] is None:
        while job["mood"] is None and not job["done"]:
            job["mood"] = talk.read_mood(job["text"], final=False)
            if job["mood"] is None:
                time.sleep(0.05)
        if job["mood"] is not None:      # his face reacts now; the rest of his answer follows
            show_mood(job["mood"])
            return
    v = job["voicing"]
    while not job["done"]:
        ready = finished_sentences(job["text"])
        if len(ready) > len(v["parts"]) and not job.get("voice_failed"):
            try:                         # a sentence is complete: voice it now, he starts talking
                voice_next(v, ready[len(v["parts"])], more=True, answer_coming=True)
            except Exception:            # no early voice: the answer still comes; step 3 tries again
                job["voice_failed"] = True
                debug("Voice failed while the answer was arriving: " + traceback.format_exc())
                continue
            return
        time.sleep(0.05)
    debug(f"Answer complete ({lang.chat_model['model']}, {job['seconds']:.2f} s)")
    st.session_state.answer_job = None
    if job["error"]:
        note("error", job["error"])
        return
    mood = job["mood"]
    if mood is None:                     # no mood line at the start: read the whole answer
        mood = talk.read_mood(job["text"])   # missing: neutral, with a console warning
        show_mood(mood)
    finish_answer(job["text"], mood, f"answer ({lang.chat_model['model']}) {job['seconds']:.2f} s", v)


def new_voicing(turn):
    """One reply's voice, sentence by sentence: made while the answer arrives and after it."""
    return {"turn": turn, "sentences": [], "parts": [], "voice_s": 0.0, "lip_s": 0.0, "first_ready": None}


def voice_next(v, sentence, more, answer_coming=False):
    """Voice one more sentence of the reply (voice + lip movements) and hand it to the head."""
    k = len(v["parts"])
    if k == 0:
        if not talk.voice_ready(voice_id, lang):
            status(f"Loading {character}'s voice (first time after a restart)…")
            t0 = time.perf_counter()
            talk.prepare_voice(voice_id, lang)
            debug(f"Voice loaded in {time.perf_counter() - t0:.2f} s")
        status(f"{character} is finding {pron['possessive']} voice…")
    t0 = time.perf_counter()
    wav = talk.speak(sentence, voice_id, lang)
    tv = time.perf_counter() - t0
    t0 = time.perf_counter()
    if has_face:
        mouth_cues(wav)                  # cached, so the head starts speaking it at once
    tl = time.perf_counter() - t0
    v["sentences"].append(sentence)
    v["parts"].append(wav)
    v["voice_s"] += tv
    v["lip_s"] += tl
    if k == 0:
        v["first_ready"] = tv + tl
    debug(f"Sentence {k + 1}: voice {tv:.2f} s, " + (f"lip movements {tl:.2f} s" if has_face else "no lip movements")
          + (" -> he starts talking" if k == 0 else " -> queued")
          + (" (the rest of his answer is still coming)" if answer_coming else ""))
    if st.session_state.head_turn != v["turn"]:       # a new reply: nothing of it is in the browser yet
        st.session_state.head_sent = 0
    st.session_state.head_parts = list(v["parts"])
    st.session_state.head_turn = v["turn"]
    st.session_state.head_more = more


def voice_timing(msg):
    """The line under the reply: the answer's time, then the voice's."""
    v = msg["voicing_record"]
    n = len(v["parts"])
    parts = [msg["answer_timing"]] if msg["answer_timing"] else []
    if v["first_ready"] is not None:
        parts.append(f"first sentence ready {v['first_ready']:.2f} s")
    if n and not msg["voicing"]:
        parts.append(f"voice ({voice_id}) {v['voice_s']:.2f} s" + (f" · lip movements {v['lip_s']:.2f} s" if has_face else "")
                     + (f" ({n} sentences)" if n > 1 else ""))
    msg["timing"] = " · ".join(parts)


def finish_answer(reply, mood, timing, v):
    """His reply text appears on the next redraw; the sentences not voiced yet follow, one per pass.
    v: the reply's voicing, with the sentences already voiced while the answer arrived."""
    native, _ = talk.split_reply(reply)
    sentences = talk.split_sentences(native) if native else []
    if v["sentences"] and sentences[:len(v["sentences"])] != v["sentences"]:
        debug("WARNING: the sentences voiced early differ from the finished answer; continuing after them")
    sentences = v["sentences"] + sentences[len(v["sentences"]):]
    for m in st.session_state.messages:     # an earlier reply still being voiced stops here (new turn)
        if m.get("voicing"):
            m["voicing"] = False
    msg = {"role": "assistant", "content": reply, "parts": v["parts"], "sentences": sentences,
           "voicing": len(v["parts"]) < len(sentences), "voicing_record": v, "turn": v["turn"],
           "voice": voice_id, "mood": mood, "answer_timing": timing, "timing": timing}
    st.session_state.messages.append(msg)
    debug(f"{character} responds: {native}  ({len(sentences)} sentence(s), "
          f"{len(v['parts'])} already voiced)")
    voice_timing(msg)
    st.session_state.head_more = msg["voicing"]
    st.session_state.voice_pending = msg["voicing"]


# ---------- Step 3: the rest of his voice, one sentence per pass (he talks while the next is made) ----------
def answer_voice():
    msg = [m for m in st.session_state.messages if m["role"] == "assistant"][-1]
    v = msg["voicing_record"]
    k, n = len(v["parts"]), len(msg["sentences"])
    more = k + 1 < n
    voice_next(v, msg["sentences"][k], more=more)
    msg["voicing"] = more
    voice_timing(msg)
    st.session_state.voice_pending = more


# ---------- Page open: load the voice and the sound recognizer now, not at the first answer ----------
def preload():
    """Each model loads once per app start; later page opens find them in memory at once.
    A status line shows only while something is actually loading. If his voice cannot be made
    ready, the page says so (VOICE_HELP) and the rest still loads."""
    shown, voice_problem = False, False
    if not talk.voice_ready(voice_id, lang):
        status(f"Loading {character}'s voice (first time after a restart)…")
        try:
            talk.prepare_voice(voice_id, lang)
        except Exception:
            voice_problem = True
            debug(f"Voice {voice_id} could not be made ready: " + traceback.format_exc())
        shown = True
    if not listen.hearing_loaded():
        status("Loading the sound recognizer (first time after a restart, about a minute)…")
        listen.load_hearing()
        shown = True
    if voice_problem:
        status_box.warning(VOICE_HELP)
    elif shown:
        status_box.empty()


try:
    preload()
except Exception:                     # shown where the status line was; the page still works
    with status_box.container():
        st.error("Loading failed:")
        st.code(traceback.format_exc(), language="text")


# ---------- Step 1: what the learner said (shown at once, then step 2 runs) ----------
# A new recording: listen; the character answers what was heard (the grammar check runs alongside)
if audio is not None and st.session_state.get("last_audio_id") != audio.id:
    st.session_state.last_audio_id = audio.id
    st.session_state.turn_t0 = time.perf_counter()
    debug("Recording received")
    path = listen.save_recording(audio.getvalue())
    try:
        result = listen.analyze_recording(path, lcfg, lang, status, grammar=False)
        times = result.get("times", {})
        debug(f"Sounds recognized in {times.get('recognize', 0):.2f} s, matched to words in "
              f"{times.get('match', 0):.2f} s")
        u = listen.understand(result, lcfg, lang)
        if u["status"] == "ok":
            # he answers what was heard; the grammar check runs alongside (merge_grammar)
            msg = {"role": "user", "content": u["text"], "english": u["english"], "feedback": result}
            st.session_state.messages.append(msg)
            start_grammar(msg, typed=False)
            st.session_state.pending = True
        elif u["status"] == "error":
            note("error", "Not understood. " + u["reason"])
        else:
            note("warning", f"I couldn't make out any {lang.name} ({u['reason']}) "
                            "Try again, a little louder or slower.")
    except Exception:
        note("error", traceback.format_exc())
    st.rerun()

# Typed message. Use `sent`, not just the text: after st.rerun() the field can still hold the
# text (the form clears it only at the end of a run), which used to repeat the answer forever.
if sent and typed and typed.strip():
    st.session_state.turn_t0 = time.perf_counter()
    debug(f"Typed: {typed.strip()}")
    msg = {"role": "user", "content": typed.strip(), "feedback": None}
    st.session_state.messages.append(msg)
    start_grammar(msg, typed=True)       # alongside: he answers what was typed
    st.session_state.pending = True
    st.rerun()

# Step 2 runs on the next pass, after the page already shows what the learner said
if st.session_state.pending:
    st.session_state.pending = False
    try:
        start_answer()
    except Exception:
        note("error", traceback.format_exc())
    if not st.session_state.answer_job:
        st.rerun()

# Step 2a / 2b: while his answer is being fetched (each redraw waits for its next part)
if st.session_state.answer_job:
    try:
        wait_answer()
    except Exception:
        note("error", traceback.format_exc())
        st.session_state.answer_job = None
    st.rerun()

# Step 3 runs on the pass after that, when his reply is already shown and his face has reacted
if st.session_state.voice_pending:
    try:
        answer_voice()
    except Exception:                    # no voice: the reply stays as text; what to do is shown
        msg = [m for m in st.session_state.messages if m["role"] == "assistant"][-1]
        msg["voicing"] = False
        st.session_state.voice_pending = st.session_state.head_more = False
        note("warning", VOICE_HELP)
        debug("Voice failed: " + traceback.format_exc())
    st.rerun()

# Last: grammar checks still running (his answer did not wait for them): wait, then show them
waiting = [m["grammar_job"] for m in st.session_state.messages if m.get("grammar_job")]
if waiting:
    while not all(j["done"] for j in waiting):
        time.sleep(0.1)
    st.rerun()
