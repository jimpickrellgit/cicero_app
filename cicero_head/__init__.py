"""File:      __init__.py
Location:  cicero_app_v9/cicero_head/__init__.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-07
Version:   9.5.0

Talking head for Streamlit (any CC5 character; the model file comes from the character).

    from cicero_head import cicero_speak
    cicero_speak("sentence.wav", model="cicero.glb", character="Cicero",
                 mood={"name": "displeased", "strength": 0.8, "id": "7"})   # lips in sync, scowling
    cicero_speak(parts=[wav1, wav2], turn="reply-4", more=True, ...)     # a reply, sentence by sentence

Last modified: 2026-12-07 (9.5.0: mouth shapes and emotion faces per character: Save settings stores the
                           shown character's under "_face" -> his name; the other characters' are taken
                           from the file as it is now, so saving one never changes another's)
Earlier:       2026-12-07 (9.4.1: eye_colors removed again (no iris tinting in the face panel))
Earlier:       2026-12-07 (9.4.0: iris colours from CC5's material file. An .fbx exported from CC5 has
                           a grey iris texture; CC5 colours it with its eye shader, whose settings are
                           in the .json CC5 exports next to the .fbx (same name). eye_colors(model) reads
                           each eye's Iris Color and Iris Color Brightness from it and the face panel
                           tints the iris with them. No .json: the face panel says so and the iris
                           stays as exported)
Earlier:       2026-12-06 (9.3.1: skeleton_note without "he"/"his", so it reads right for any character)
Earlier:       2026-11-24 (9.3.0: characters not made in Character Creator 5. skeleton(model) reads the bone
                           names in the model file: "cc5" (CC_Base_Head), "mixamo" (Mixamo-compatible: a
                           bone <prefix>Hips with <prefix>Head, from Mixamo, Meshy or elsewhere) or "unknown";
                           skeleton_note says so in plain words. The face panel is told (skeleton): only
                           a CC5 character gets lip movements, blinks and emotion faces; no Rhubarb for
                           the others (no face shapes to move))
Earlier:       2026-11-24 (9.2.0: demos input: the tuner's Demos tab (which characters each link shows);
                           Save settings returns them as saved_demos)
Earlier:       2026-11-24 (9.1.0: the head's files (the .fbx and its texture folder) are listed with size and
                           date for the face panel, which keeps them in the browser's storage and
                           downloads only what is new or changed)
Earlier:       2026-11-20 (9.0.1: first: parts are sent only once; the caller passes only the parts not
                           sent yet and the position of the first of them)
Earlier:       2026-11-20 (9.0.0: speech in parts: parts (a list of wavs, one per sentence), turn (the
                           reply's id) and more (parts still to come); he starts with the first part
                           and plays each next one as it arrives; mouth cues per part, cached)
Earlier:       2026-11-03 (7.2.4: the tuner reports when his head is on screen: {"ready": True})
Earlier:       2026-11-03 (7.2.1: listening input: the tuner's Listening tab; it reports a tab change,
                           listening values as they change, and the listening values when saved)
Earlier:       2026-11-03 (v7.6: Voice tab: a click on a voice asks for it (try_voice); no Speak it text)
Earlier:       2026-11-03 (v7.5: the Speak row's sentence is chosen from a drop-down list)
Earlier:       2026-11-03 (v7.4: the Speak row has no "last reply" choice any more)
Earlier:       2026-11-03 (v7.3: sources input: the tuner's Speak row under Play; it asks for a
                           sentence (test sentence, last reply) or sends an uploaded wav)
Earlier:       2026-11-03 (v7.2: reserve: with height="window", pixels left free below the tuner)
Earlier:       2026-11-03 (v7.1: voices input: the tuner's Voice tab; cicero_speak returns what the
                           tuner asked for (a voice to try, a voice saved); height="window" fills
                           the browser window)
Earlier:       2026-11-03 (v7: mood input: the head shows the character's mood (a new mood id
                           starts a new reaction); character input: each character has his own
                           speaking style (the Life settings), saved in mouth_shapes.json under
                           "_style"; the emotion recipes are saved there as "_emotions")
Earlier:       2026-10-21 (v4: model file is an input; earlier: play_count for Play buttons)

Works on Windows (build) and Linux (deploy). Needs Rhubarb Lip Sync:
put it in  the app's rhubarb/ folder (any subfolder), or set the RHUBARB environment
variable to the full path of the rhubarb / rhubarb.exe program.
"""
import base64
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

_HERE = Path(__file__).parent
_component = components.declare_component("cicero_head", path=str(_HERE / "frontend"))
# Saved tuning lives in the app's settings folder (CICERO_SETTINGS overrides it).
SHAPES_FILE = Path(os.environ.get("CICERO_SETTINGS", _HERE.parent / "settings")) / "mouth_shapes.json"
_OLD_SHAPES_FILE = _HERE / "mouth_shapes.json"          # where earlier versions saved it

# Rhubarb mouth shape -> CC5 morph strengths + jaw angle (degrees).
# Saved tuning in mouth_shapes.json overrides this.
DEFAULT_SHAPES = {
    "X": {"jaw": 0, "morphs": {}},                                   # rest
    "A": {"jaw": 0, "morphs": {"V_Explosive": 1.0}},                 # M B P
    "B": {"jaw": 3, "morphs": {"V_Affricate": 0.5, "V_Wide": 0.2}},  # K S T ...
    "C": {"jaw": 7, "morphs": {"V_Open": 0.4, "V_Wide": 0.3}},       # E, short A
    "D": {"jaw": 12, "morphs": {"V_Open": 0.8}},                     # AA
    "E": {"jaw": 7, "morphs": {"V_Tight_O": 0.5, "V_Open": 0.3}},    # O
    "F": {"jaw": 3, "morphs": {"V_Tight_O": 1.0}},                   # U W
    "G": {"jaw": 2, "morphs": {"V_Dental_Lip": 1.0}},                # F V
    "H": {"jaw": 7, "morphs": {"V_Open": 0.4, "V_Tongue_up": 1.0}},  # L
}


def load_shapes() -> dict:
    for f in (SHAPES_FILE, _OLD_SHAPES_FILE):
        if f.exists():
            return json.loads(f.read_text())
    return DEFAULT_SHAPES


def speaking_style(shapes: dict, character: str) -> dict:
    """The character's speaking style (head movement, nods, blinks, looking around).
    A character who has not been tuned yet starts from the single shared set saved before v7
    ("_life"); once his style is saved, it is his own ("_style" -> his name)."""
    styles = shapes.get("_style", {})
    return styles[character] if character in styles else shapes.get("_life", {})


def find_rhubarb() -> str:
    """Locate the rhubarb program (env var, lipsync/rhubarb/ folder, or PATH)."""
    env = os.environ.get("RHUBARB")
    if env and Path(env).is_file():
        return env
    exe = "rhubarb.exe" if platform.system() == "Windows" else "rhubarb"
    for p in sorted((_HERE.parent / "rhubarb").rglob(exe)):
        if p.is_file():
            return str(p)
    found = shutil.which("rhubarb")
    if found:
        return found
    raise FileNotFoundError(
        f"Rhubarb not found. Put it in {_HERE.parent / 'rhubarb'} (any subfolder), "
        "or set the RHUBARB environment variable to the rhubarb program."
    )


@st.cache_data(show_spinner=False)
def _cues_for(wav_bytes: bytes) -> list:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "speech.wav"
        out = Path(tmp) / "cues.json"
        wav.write_bytes(wav_bytes)
        exe = find_rhubarb()
        if platform.system() != "Windows":
            os.chmod(exe, os.stat(exe).st_mode | 0o111)   # make sure it is executable
        subprocess.run(
            [exe, "-f", "json", "-r", "phonetic", "-q", "-o", str(out), str(wav)],
            check=True, capture_output=True,
        )
        return json.loads(out.read_text())["mouthCues"]


@st.cache_data(show_spinner=False)
def _loudness(wav_bytes: bytes, rate: int = 50) -> list:
    """Loudness of the speech, `rate` values per second, scaled 0..1 (drives nods and brow raises)."""
    try:
        import io
        import wave
        import numpy as np
        with wave.open(io.BytesIO(wav_bytes)) as w:
            ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            raw = w.readframes(n)
        if sw != 2:
            return []
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32)
        if ch > 1:
            x = x.reshape(-1, ch).mean(axis=1)
        hop = max(1, sr // rate)
        frames = len(x) // hop
        rms = np.sqrt((x[: frames * hop].reshape(frames, hop) ** 2).mean(axis=1))
        peak = rms.max() or 1.0
        return [round(float(v), 3) for v in rms / peak]
    except Exception:
        return []          # no loudness -> no accents, everything else still works


def mouth_cues(wav) -> list:
    """Timed mouth shapes for a wav (path or bytes). Cached, so repeats are instant."""
    data = Path(wav).read_bytes() if isinstance(wav, (str, Path)) else bytes(wav)
    return _cues_for(data)


# Mixamo-compatible bone names: <prefix>Hips, as stored in an .fbx (binary: the name ends in \x00\x01Model;
# text .fbx and .glb: the name is in quotes). The prefix may be empty, mixamorig:, mixamorig1: and so on.
_HIPS_RE = re.compile(rb'([A-Za-z0-9_:]*)Hips(?=\x00\x01Model|")')


@st.cache_data(show_spinner=False)
def _skeleton_of(path: str, size: int, mtime: float) -> dict:
    data = Path(path).read_bytes()
    if b"CC_Base_Head" in data:
        return {"type": "cc5", "prefix": None}
    for m in _HIPS_RE.finditer(data):
        prefix = m.group(1)
        if prefix.startswith(b"Model::"):           # text .fbx: "Model::mixamorig:Hips"
            prefix = prefix[len(b"Model::"):]
        if re.search(re.escape(prefix + b"Head") + rb'(?=\x00\x01Model|")', data):
            return {"type": "mixamo", "prefix": prefix.decode("ascii")}
    return {"type": "unknown", "prefix": None}


def skeleton(model: str) -> dict:
    """What skeleton the character's model file has, from its bone names:
    {"type": "cc5"}                       made in Character Creator 5 (bone CC_Base_Head)
    {"type": "mixamo", "prefix": "..."}   Mixamo-compatible (bones <prefix>Hips and <prefix>Head;
                                          Mixamo, Meshy or any tool that uses Mixamo's names)
    {"type": "unknown"}                   neither
    Read once per file version (size and date), so a new export is read again."""
    p = _HERE / "frontend" / model
    info = p.stat()
    return _skeleton_of(str(p), info.st_size, info.st_mtime)


def skeleton_note(name: str, model: str):
    """One plain sentence for a character not made in CC5 (None for a CC5 character)."""
    kind = skeleton(model)["type"]
    if kind == "cc5":
        return None
    if kind == "mixamo":
        return f"{name} was not made in Character Creator 5: no lip movements or emotion faces."
    return (f"{name} was not made in Character Creator 5 and the skeleton is not Mixamo-compatible: "
            "no lip movements, no head or body motion.")


def model_files(model: str) -> list:
    """An .fbx head's files, for the face panel: the .fbx first, then every file in its texture folder
    (the folder CC5 exported next to it: same name, ending .fbm; capitals do not matter), each with its
    size and a version (size and date), so the browser can keep them and notice a new export.
    A .glb head: an empty list (it is loaded as before)."""
    front = _HERE / "frontend"
    if not model.lower().endswith(".fbx"):
        return []
    files = [front / model]
    folder = Path(model).stem.lower() + ".fbm"
    for d in front.iterdir():
        if d.is_dir() and d.name.lower() == folder:
            files += sorted(p for p in d.rglob("*") if p.is_file())
    out = []
    for p in files:
        info = p.stat()
        out.append({"path": p.relative_to(front).as_posix(), "size": info.st_size,
                    "ver": f"{info.st_size}-{int(info.st_mtime)}"})
    return out


def cicero_speak(wav=None, *, model: str, character: str, mood: dict = None, height=480,
                 autoplay: bool = True, key: str = "cicero", tune: bool = False, life: bool = True,
                 play_count: int = 0, voices: dict = None, reserve: int = 0, sources: dict = None,
                 listening: dict = None, parts: list = None, turn: str = None, more: bool = False,
                 first: int = 0, demos: dict = None):
    """Show the character. Pass a wav (file path or bytes) to make him say it.
    model: the character's .glb or .fbx file in cicero_head/frontend/ (required; missing = clear error).
    A CC5 character gets lip movements, blinks and emotion faces; any other speaks with a still face
    (see skeleton).
    character: his name; his speaking style is loaded and saved under it.
    mood: {"name", "strength", "id"} from his reply, or None. Each new id starts a new reaction:
    strongest at once, easing while he talks, fading slowly afterwards.

    Call it with wav=None to just show him idle. The 3D model loads once and
    stays loaded; each new wav plays as soon as it arrives.
    play_count: raise it by one to make him say the wav again (a Play button),
    even if it is the same wav he just said.
    height: pixels, or "window": from where it starts down to the bottom of the browser window,
    leaving `reserve` pixels free below it (for the page's own controls under the tuner).
    tune=True shows the tuning panel (Mouth, Life, Emotions, Hair, Voice tabs).
    voices (tuner only): {"choices": {id: label}, "current": id} for the Voice tab.
    sources (tuner only): the Speak row under Play: {"current": "sentence"/"upload"/"voice",
    "sentences": [{"text", "english"}, ...] (his "Ask him" list), "chosen": index in it}.
    listening (tuner only): the Listening tab: {"values": the settings now, "defaults": their
    defaults, "vowel_modes": {key: label}}.
    demos (tuner only): the Demos tab: {"settings": {"default_hidden": [names], "lists": {word: [names]}},
    "characters": [{"name", "language"}, ...]}.
    life=False turns off blinking, eye glances and head movement.
    parts (conversation): his reply as a list of wavs (bytes), one per sentence, in order. Pass only
    the parts not sent yet, with first = the position of the first of them in the reply (0 for a
    new reply or a Play), the same turn (the reply's id), and more=True while parts are still to
    come. Parts sent once stay in the browser, so they are never sent again. He starts with the first part at once and plays each
    next one when the one before ends. play_count (a Play button) starts the reply over.

    Returns what the tuner asked for on this pass (else empty):
        {"try_voice": id}              Voice tab, a voice clicked: the caller makes his sentence in it (not played)
        {"source": "sentence:N"}       Speak row: sentence N of the list chosen; the caller makes the wav
        {"upload": wav bytes}          Speak row, "Upload a wav…"
        {"tab": name}                  the Listening tab was opened or left
        {"listen": values}             Listening tab: values changed (not saved yet)
        {"saved_voice": id, "saved_listening": values, "saved_demos": settings}   Save settings: the caller saves them
    """
    if not (_HERE / "frontend" / model).is_file():
        raise FileNotFoundError(f"Head model not found: {_HERE / 'frontend' / model}")
    if mood is not None and not {"name", "strength", "id"} <= set(mood):
        raise ValueError(f"cicero_speak: mood needs name, strength and id, got {mood}")
    shapes = load_shapes()
    skel = skeleton(model)
    face = skel["type"] == "cc5"                       # only a CC5 face has the shapes Rhubarb's cues drive
    args = dict(skeleton=skel, skeleton_note=skeleton_note(character, model),
                model=model, model_files=model_files(model), height=height, autoplay=autoplay, audio=None, cues=[], nonce=None,
                tune=tune, life=life, shapes=shapes, env=[], env_rate=50,
                character=character, style=speaking_style(shapes, character), mood=mood, voices=voices, reserve=reserve,
                sources=sources, listening=listening, demos=demos)
    if wav is not None:
        data = Path(wav).read_bytes() if isinstance(wav, (str, Path)) else bytes(wav)
        args.update(
            audio="data:audio/wav;base64," + base64.b64encode(data).decode(),
            cues=_cues_for(data) if face else [],
            env=_loudness(data),
            nonce=f"{hashlib.md5(data).hexdigest()}-{play_count}",
        )
    if parts is not None:
        if not turn:
            raise ValueError("cicero_speak: parts need a turn (the reply's id)")
        plist = []
        for w in parts:
            data = bytes(w)
            plist.append(dict(audio="data:audio/wav;base64," + base64.b64encode(data).decode(),
                              cues=_cues_for(data) if face else [], env=_loudness(data), env_rate=50))
        args.update(parts=plist, first=first, more=more, nonce=f"{turn}-{play_count}")
    result = _component(key=key, default=None, **args)

    # "Save settings" in the tuning panel sends the shapes (mouth, hair, emotions), this character's own
    # mouth shapes and emotion faces ("_face") and his speaking style back here. The other characters'
    # styles and faces are taken from the file as it is now, so saving one character never changes another's.
    if result and result.get("savedAt") and result["savedAt"] != st.session_state.get("_cicero_saved_at"):
        st.session_state["_cicero_saved_at"] = result["savedAt"]
        data = result["shapes"]
        now = load_shapes()
        data["_style"] = {**now.get("_style", {}), character: result["style"]}
        data["_face"] = {**now.get("_face", {}), character: data["_face"][character]}
        if "_life" in now:
            data["_life"] = now["_life"]           # the pre-v7 shared set, kept as the starting point
        SHAPES_FILE.parent.mkdir(parents=True, exist_ok=True)
        SHAPES_FILE.write_text(json.dumps(data, indent=2))
        return {k: v for k, v in (("saved_voice", result.get("voice")),
                                  ("saved_listening", result.get("listening")),
                                  ("saved_demos", result.get("demos"))) if v}
    # The tuner's other requests (Voice tab "Speak it", the Speak row): each is handled once
    if result and result.get("at") and result["at"] != st.session_state.get("_cicero_event_at"):
        st.session_state["_cicero_event_at"] = result["at"]
        if result.get("try_voice"):
            return {"try_voice": result["try_voice"]}
        if result.get("source"):
            return {"source": result["source"]}
        if result.get("upload"):
            return {"upload": base64.b64decode(result["upload"])}
        if result.get("tab"):
            return {"tab": result["tab"]}
        if result.get("listen"):
            return {"listen": result["listen"]}
        if result.get("ready"):
            return {"ready": True}
    return {}
