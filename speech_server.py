"""File:      speech_server.py
Location:  cicero_app_v10/speech_server.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-05
Version:   1.0.0

The characters' conversation for other programs (the Unity game), over HTTP: the same as the
Conversation page's "Ask him" buttons. A sentence is sent to the character (no grammar check),
he answers in his language with his mood, and his answer is voiced one sentence at a time, so
the first sentence can play while the next ones are made. Nothing in the app is copied or
changed: everything is done by the app's own modules (cicero_talk, languages).

Run, in the app's environment (youtube), from this folder (the port is chosen here, not in the code):
    python speech_server.py --port 8510

Requests:
    GET  /characters                  the characters the plain link shows, with their "Ask him" lists
    POST /ask                         his answer. Send JSON:
                                          {"character": "Cicero",
                                           "history": [{"role": "user"/"assistant", "content": "..."}, ...],
                                           "friend": the "friend" value from the previous answer, or null}
                                      the last message in history is the user's. Returns JSON:
                                          {"turn", "character", "reply", "native", "english", "mood",
                                           "sentences", "friend", "seconds", "model"}
    GET  /ask?character=Cicero&text=Salvē      the same for one message, to test in a browser
    GET  /voice/<turn>/<n>.wav        sentence n (0 = the first) of that answer, in his voice (WAV)

Errors are answered with JSON {"error": "..."} and one line on the console.
"""
import argparse
import json
import socket
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Always use THIS folder's modules (as app.py does), never a same-named module from another copy.
APP_DIR = Path(__file__).resolve().parent
OWN = {"common", "style", "cicero_head", "cicero_listen", "cicero_talk", "languages"}
if sys.path[0] != str(APP_DIR):
    sys.path.insert(0, str(APP_DIR))
for _name, _mod in list(sys.modules.items()):
    _file = getattr(_mod, "__file__", None) or ""
    if _name.split(".")[0] in OWN and not Path(_file).resolve().is_relative_to(APP_DIR):
        del sys.modules[_name]

VERSION = "1.0.0"
KEEP_ANSWERS = 50           # the voices of this many recent answers are kept for /voice
VOICE_WAIT = 120            # seconds a /voice request waits for its sentence to be made


def log(text):
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


log(f"PROGRAM START: speech server, version {VERSION}")
log(f"Folder: {APP_DIR}")
log(f"Python: {sys.executable}")
for _line in (
        "NOTE: While the voices load, warnings may appear below, ending in \"warnings.warn(\" and",
        "      \"WeightNorm.apply(module, name, dim)\". They are normal and nothing is wrong.",
        "      They come from Kokoro, the program that makes the characters' voices, when it starts up.",
        "      Streamlit may also print \"No runtime found, using MemoryCacheStorageManager\": also",
        "      normal. This program uses the app's own modules outside a Streamlit page, and that",
        "      line only says so. You can ignore all of these."):
    log(_line)

import cicero_talk as talk      # noqa: E402  (after the path guard above)
import languages                # noqa: E402

_voice_lock = threading.Lock()  # one sentence is voiced at a time
_answers = {}                   # turn -> {"character", "wavs", "errors", "ready"}
_answers_lock = threading.Lock()


# ---------- The characters ----------
def characters():
    """The characters the plain link shows (the Configuration's Demos tab decides), as on the web page."""
    shown, _ = talk.visible_characters(None)
    return [{"name": n, "language": talk.PERSONAS[n]["language"], "about": talk.PERSONAS[n]["about"],
             "try": [{"text": t["text"], "english": t["english"]} for t in talk.PERSONAS[n]["try"]]}
            for n in shown]


def preload():
    """Load every shown character's voice now, so the first answer does not wait for it."""
    for c in characters():
        p = talk.PERSONAS[c["name"]]
        lang = languages.get(p["language"])
        t0 = time.perf_counter()
        talk.prepare_voice(p["default_voice"], lang.voice_lang)
        log(f"Voice ready: {c['name']} ({p['default_voice']}, {lang.name}) in {time.perf_counter() - t0:.2f} s")


# ---------- One answer ----------
def answer(name, history, friend):
    """His answer to the last message in history, as on the Conversation page (friend question, or
    his reply from the language's model), split into sentences. Voicing starts at once, in order."""
    if name not in talk.PERSONAS:
        raise ValueError(f"Unknown character: {name}")
    if not history or history[-1].get("role") != "user" or not str(history[-1].get("content", "")).strip():
        raise ValueError("history must end with the user's message")
    persona = talk.PERSONAS[name]
    lang = languages.get(persona["language"])
    friend = friend or talk.new_friend_state()
    user_text = history[-1]["content"]
    log(f"{name} is asked: {user_text}")

    t0 = time.perf_counter()
    reply = talk.friend_turn(persona, friend, user_text)
    if reply is not None:                       # the prepared friend question: no AI, no mood line
        mood, model = {"name": "neutral", "strength": 0.0}, "friend question"
    else:
        reply = talk.ask(talk.system_prompt(persona, friend, lang), history, lang)
        mood, model = talk.read_mood(reply), lang.chat_model["model"]
    seconds = time.perf_counter() - t0
    native, english = talk.split_reply(reply)
    sentences = talk.split_sentences(native) if native else []
    turn = uuid.uuid4().hex[:12]
    log(f"{name} answers ({model}, {seconds:.2f} s, mood {mood['name']} {mood['strength']:.2f}, "
        f"{len(sentences)} sentence(s)): {native}")
    log(f"   English: {english}")
    start_voicing(turn, persona, lang, sentences)
    return {"turn": turn, "character": name, "reply": reply, "native": native, "english": english,
            "mood": mood, "sentences": sentences, "friend": friend, "seconds": round(seconds, 2),
            "model": model}


def start_voicing(turn, persona, lang, sentences):
    """Voice the sentences in order, in the background; /voice hands each one out when it is ready."""
    n = len(sentences)
    entry = {"character": persona["name"], "wavs": [None] * n, "errors": [None] * n,
             "ready": [threading.Event() for _ in range(n)]}
    with _answers_lock:
        _answers[turn] = entry
        while len(_answers) > KEEP_ANSWERS:
            _answers.pop(next(iter(_answers)))

    def run():
        for k, sentence in enumerate(sentences):
            t0 = time.perf_counter()
            try:
                with _voice_lock:
                    wav = talk.speak(lang.voice_text(sentence), persona["default_voice"], lang.voice_lang)
                entry["wavs"][k] = wav
                log(f"   Sentence {k + 1}/{n} voiced in {time.perf_counter() - t0:.2f} s "
                    f"({len(wav) // 1024} KB): {sentence}")
            except Exception as e:
                entry["errors"][k] = str(e)
                log(f"   ERROR voicing sentence {k + 1}/{n}: {e}")
            entry["ready"][k].set()

    threading.Thread(target=run, daemon=True).start()


def voice(turn, k):
    """Sentence k of an answer as WAV bytes, waiting until it is made."""
    with _answers_lock:
        entry = _answers.get(turn)
    if entry is None:
        raise KeyError(f"No answer {turn} (only the last {KEEP_ANSWERS} answers are kept)")
    if not 0 <= k < len(entry["wavs"]):
        raise KeyError(f"Answer {turn} has no sentence {k} (it has {len(entry['wavs'])})")
    if not entry["ready"][k].wait(timeout=VOICE_WAIT):
        raise TimeoutError(f"Sentence {k + 1} of answer {turn} was not ready after {VOICE_WAIT} s")
    if entry["errors"][k]:
        raise RuntimeError(f"Sentence {k + 1} could not be voiced: {entry['errors'][k]}")
    return entry["wavs"][k], entry["character"]


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    # The standard per-request lines are replaced by this program's own plain lines (log).
    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")          # the browser (WebGL) version
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, code, obj):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def fail(self, code, what, e):
        log(f"ERROR {what}: {e}")
        self.send_json(code, {"error": str(e)})

    def do_OPTIONS(self):
        self.send(204, b"", "text/plain")

    def do_GET(self):
        url = urlparse(self.path)
        parts = url.path.strip("/").split("/")
        try:
            if url.path == "/characters":
                chars = characters()
                log(f"Characters sent to {self.client_address[0]}: {', '.join(c['name'] for c in chars)}")
                self.send_json(200, {"characters": chars})
            elif url.path == "/ask":
                q = parse_qs(url.query)
                name, text = q.get("character", [""])[0], q.get("text", [""])[0]
                self.send_json(200, answer(name, [{"role": "user", "content": text}], None))
            elif len(parts) == 3 and parts[0] == "voice" and parts[2].endswith(".wav"):
                k = int(parts[2][:-4])
                wav, name = voice(parts[1], k)
                log(f"   Sentence {k + 1} of {name}'s answer sent to {self.client_address[0]}")
                self.send(200, wav, "audio/wav")
            else:
                self.send_json(404, {"error": f"Unknown request: {url.path}"})
        except (KeyError, ValueError) as e:
            self.fail(400, url.path, e)
        except Exception as e:
            self.fail(500, url.path, e)

    def do_POST(self):
        url = urlparse(self.path)
        try:
            if url.path != "/ask":
                self.send_json(404, {"error": f"Unknown request: {url.path}"})
                return
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            self.send_json(200, answer(data.get("character", ""), data.get("history") or [], data.get("friend")))
        except (KeyError, ValueError) as e:
            self.fail(400, url.path, e)
        except Exception as e:
            self.fail(500, url.path, e)


def main():
    p = argparse.ArgumentParser(description="The characters' conversation over HTTP (for the Unity game).")
    p.add_argument("--port", type=int, required=True, help="the port to listen on, e.g. 8510")
    port = p.parse_args().port

    preload()
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    log(f"Ready on port {port}.")
    log(f"   On this computer:     http://localhost:{port}/characters")
    try:
        addresses = sorted({a for a in socket.gethostbyname_ex(socket.gethostname())[2]
                            if not a.startswith("127.")})
    except OSError:
        addresses = []
    for a in addresses:
        log(f"   From the Quest:       http://{a}:{port}   (same Wi-Fi as this computer)")
    log("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("Stopped.")


if __name__ == "__main__":
    main()
