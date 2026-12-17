"""File:      common.py
Location:  cicero_app_v7/common.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-11-03
Version:   7.3.0

Shared helpers: the OpenAI key, the app's one way to ask a language model, and the settings folder.

Everything any module saves (mouth shapes, voice, listening) lives in settings/,
one JSON file per module, so the whole configuration is one folder to back up.

Last modified: 2026-11-03 (7.3.0: llm_chat can receive the reply piece by piece as it is written
                           (on_text), so a page can use its first line before the rest is in)
Earlier:       2026-10-23 (v5.1: opening punctuation (¿ ¡) is removed here from every model reply)
Earlier:       2026-10-23 (v5: llm_chat, the one function every language-model request goes
                           through; the model comes from the language profile)
"""
import json
import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
SETTINGS_DIR = Path(os.environ.get("CICERO_SETTINGS", APP_DIR / "settings"))
RECORDINGS_DIR = APP_DIR / "recordings"
KEY_FILE = Path.home() / ".openai_key"          # one line: the key, nothing else


def openai_key() -> str:
    """OPENAI_API_KEY environment variable if set, otherwise the one-line key file."""
    key = os.environ.get("OPENAI_API_KEY")
    if key:
        return key.strip()
    return KEY_FILE.read_text(encoding="utf-8").strip()


# ---------- Language models ----------
# A model setting comes from a language profile (lang.chat_model, lang.check_model):
#     {"model": "gpt-4o", "effort": "none"}            a model without thinking
#     {"model": "gpt-5.6-luna", "effort": "low"}       a thinking model, and how long it may think
EFFORTS = ("none", "low", "medium", "high")
# Spanish-style opening marks: no sound, not Nahuatl or Latin. Removed in code, not by asking the model.
OPENING_PUNCT = str.maketrans("", "", "¿¡")


def llm_chat(model: dict, messages: list, schema: dict = None, exact: bool = False, on_text=None) -> str:
    """Send messages to the model described by `model`; return the reply text, with opening
    punctuation (¿ ¡) removed: this is the one place every model text passes through.
    schema: a JSON schema ({"name", "strict", "schema"}) the reply must follow, or None.
    exact:  same input, same answer (temperature 0). Thinking models do not accept a temperature,
            so for them exact has no effect: their effort setting is sent instead.
    on_text: None, or a function called with the reply so far each time a piece of it arrives
             (the model sends the reply piece by piece, "streaming"); the full reply is returned."""
    from openai import OpenAI
    if set(model) != {"model", "effort"} or model["effort"] not in EFFORTS:
        raise ValueError(f"Bad model setting {model}: needs 'model' and 'effort' (one of {', '.join(EFFORTS)})")
    extra = {}
    if model["effort"] == "none":
        if exact:
            extra["temperature"] = 0
    else:
        extra["reasoning_effort"] = model["effort"]
    if schema:
        extra["response_format"] = {"type": "json_schema", "json_schema": schema}
    client = OpenAI(api_key=openai_key())
    if on_text is None:
        resp = client.chat.completions.create(model=model["model"], messages=messages, **extra)
        return (resp.choices[0].message.content or "").translate(OPENING_PUNCT)
    text = ""
    for chunk in client.chat.completions.create(model=model["model"], messages=messages, stream=True, **extra):
        if chunk.choices and chunk.choices[0].delta.content:
            text += chunk.choices[0].delta.content
            on_text(text.translate(OPENING_PUNCT))
    return text.translate(OPENING_PUNCT)


def load_settings(name: str, defaults: dict) -> dict:
    """settings/<name>.json merged over the defaults (new defaults appear automatically)."""
    path = SETTINGS_DIR / f"{name}.json"
    data = dict(defaults)
    if path.exists():
        data.update(json.loads(path.read_text(encoding="utf-8")))
    return data


def save_settings(name: str, data: dict) -> Path:
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    path = SETTINGS_DIR / f"{name}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
