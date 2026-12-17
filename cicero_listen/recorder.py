"""
Jim Pickrel 2026
file recorder.py

Record button for Streamlit: outlined button with a press animation, turns into
"Stop recording" while recording, and stops by itself after a few seconds of
silence with a polite message.

    from recorder import voice_recorder
    audio = voice_recorder()          # None until something has been recorded
    if audio is not None:
        data = audio.getvalue()       # bytes (webm/opus), same as st.audio_input
"""
import base64
from dataclasses import dataclass
from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component(
    "voice_recorder", path=str(Path(__file__).parent / "recorder_frontend")
)


@dataclass
class Recording:
    data: bytes
    mime: str
    reason: str   # "silence" or "button"
    id: int       # changes with every new recording

    def getvalue(self) -> bytes:
        return self.data


def voice_recorder(silence_seconds: float = 3.0, threshold: float = 0.015, key: str = "voice_recorder"):
    """threshold: microphone level that counts as sound. Raise it in a noisy room."""
    value = _component(silence_seconds=silence_seconds, threshold=threshold, key=key, default=None)
    if not value or not value.get("audio"):
        return None
    return Recording(
        data=base64.b64decode(value["audio"]),
        mime=value.get("mime", "audio/webm"),
        reason=value.get("reason", "button"),
        id=value["id"],
    )
