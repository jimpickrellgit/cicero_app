"""
File:      fast_listen_test.py
Location:  cicero_app_v10/fast_listen_test.py (the app folder, next to app.py)
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-17
Version:   1.0.0

A test on its own: it changes nothing in the app and nothing the app uses. It only reads.

Question: how much faster could a character answer if the learner's words came from ordinary
speech-to-text instead of today's two steps (recognize the sounds, then match the sounds to
words)? The pronunciation tips would still come from today's two steps, run afterwards.

What it does, for the newest recordings the app has kept (the recordings folder):
  1. Today's way: the sound recognizer (pronounce.hear), then matching the sounds to words
     (pronounce.match_words, an OpenAI request), exactly as the app does it.
  2. OpenAI speech-to-text (TRANSCRIBE_MODEL), one request with the recording.
  3. faster-whisper on this computer (WHISPER_SIZE), the speech-to-text library the app
     already has installed (the app uses its audio reader).
For each recording it prints the time each way took and the words each way found, so the
three can be compared side by side. The answer, voice and lips are the same either way, so
they are not part of this test.

Run (in the app folder, the same Python the app uses):
    python fast_listen_test.py
Settings: the constants below. Make a few recordings in the app first (speak to a Spanish
character); each one is kept in the recordings folder.

Last modified: 2026-12-17 (1.0.0: first version)
"""

import importlib.util
import time
from pathlib import Path

from common import RECORDINGS_DIR, openai_key
import languages

VERSION = "1.0.0"
APP = Path(__file__).resolve().parent

LANGUAGE = "spanish"                       # the language profile the recordings are in
WHISPER_LANGUAGE = "es"                    # the same language, as speech-to-text names it
HOW_MANY = 3                               # how many of the newest recordings to test
TRANSCRIBE_MODEL = "gpt-4o-mini-transcribe"   # OpenAI's speech-to-text model
WHISPER_SIZE = "small"                     # faster-whisper model: tiny, base, small, medium


def saved_time(path):
    return path.stat().st_mtime


def load_pronounce():
    """The app's pronounce.py, read straight from its file (the rest of the app is not started)."""
    spec = importlib.util.spec_from_file_location("pronounce", APP / "cicero_listen" / "pronounce.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def todays_way(path, pronounce, hearing, lang):
    t0 = time.perf_counter()
    symbols, certainty = pronounce.hear(path, hearing)
    t_hear = time.perf_counter() - t0
    if not symbols:
        return {"times": f"recognize {t_hear:.2f} s, no sounds heard", "total": t_hear, "words": ""}
    t0 = time.perf_counter()
    match = pronounce.match_words(symbols, lang)
    t_match = time.perf_counter() - t0
    words = " ".join(w["word"] for w in match["words"])
    return {"times": f"recognize {t_hear:.2f} s + match {t_match:.2f} s",
            "total": t_hear + t_match, "words": words}


def openai_way(path, client):
    t0 = time.perf_counter()
    with open(path, "rb") as f:
        reply = client.audio.transcriptions.create(model=TRANSCRIBE_MODEL, file=f, language=WHISPER_LANGUAGE)
    t = time.perf_counter() - t0
    return {"times": f"{t:.2f} s", "total": t, "words": reply.text.strip()}


def whisper_way(path, whisper):
    t0 = time.perf_counter()
    segments, info = whisper.transcribe(path, language=WHISPER_LANGUAGE)
    words = " ".join(s.text.strip() for s in segments)     # the work happens while reading the segments
    t = time.perf_counter() - t0
    return {"times": f"{t:.2f} s", "total": t, "words": words}


def main():
    print(f"fast_listen_test {VERSION}  ·  folder: {APP}")
    if RECORDINGS_DIR.is_dir():
        recordings = sorted(RECORDINGS_DIR.glob("*.webm"), key=saved_time)[-HOW_MANY:]
    else:
        recordings = []
    if not recordings:
        print(f"ERROR: no recordings in {RECORDINGS_DIR}. Speak to a Spanish character in the app first.")
        return 1
    lang = languages.get(LANGUAGE)

    print("Loading the sound recognizer (as the app does) ...", flush=True)
    t0 = time.perf_counter()
    pronounce = load_pronounce()
    hearing = pronounce.load_hearing()
    print(f"  loaded in {time.perf_counter() - t0:.1f} s, running on {hearing['device']}")

    from openai import OpenAI
    client = OpenAI(api_key=openai_key())

    print(f"Loading faster-whisper '{WHISPER_SIZE}' ...", flush=True)
    t0 = time.perf_counter()
    from faster_whisper import WhisperModel
    whisper = WhisperModel(WHISPER_SIZE, device="auto", compute_type="default")
    print(f"  loaded in {time.perf_counter() - t0:.1f} s")

    totals = {"today": [], "openai": [], "whisper": []}
    for path in recordings:
        print(f"\n=== {path.name}")
        for name, label in (("today", "Today's way (sounds + matching)"),
                            ("openai", f"OpenAI speech-to-text ({TRANSCRIBE_MODEL})"),
                            ("whisper", f"faster-whisper on this computer ({WHISPER_SIZE})")):
            try:
                if name == "today":
                    r = todays_way(str(path), pronounce, hearing, lang)
                elif name == "openai":
                    r = openai_way(str(path), client)
                else:
                    r = whisper_way(str(path), whisper)
            except Exception as e:                      # one line, then the next way
                print(f"  ERROR: {label}: {e}")
                continue
            totals[name].append(r["total"])
            print(f"  {label}: {r['times']}")
            print(f"      {r['words']}")

    print("\nAverage time to the learner's words:")
    for name, label in (("today", "Today's way"), ("openai", "OpenAI speech-to-text"),
                        ("whisper", "faster-whisper")):
        if totals[name]:
            print(f"  {label:<24} {sum(totals[name]) / len(totals[name]):.2f} s  ({len(totals[name])} recordings)")
        else:
            print(f"  {label:<24} no result")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
