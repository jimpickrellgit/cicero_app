"""File:      app.py
Location:  cicero_app_v10/app.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-12-14
Version:   10.2.0

Cicero: listen + talk + animate in one app.

Last modified: 2026-12-14 (10.2.0: every character has his own address, made from "link" in personas.json
                           (e.g. .../dali); the plain address opens the first character of the list.
                           A character without "link" is reported on the page and in the console)
Earlier:       2026-12-11 (10.1.0: the app's version follows its folder (cicero_app_v10); this version
                           adds ElevenLabs voices (see cicero_talk))
Earlier:       2026-11-21 (9.0.3: the note about Kokoro's warnings says what they are, that they are
                           normal, and that nothing is wrong, for someone who knows nothing about them)
Earlier:       2026-11-21 (9.0.2: at program start, the console says that Kokoro's warnings may be
                           ignored (9.0.1, which hid them, is undone: nothing is hidden))
Earlier:       2026-11-21 (9.0.0: the app's version follows its folder (cicero_app_v9); until now it
                           still carried version 7.2.x from cicero_app_v7)
Earlier:       2026-11-21 (7.2.4: at program start, the console also lists the app's own files (.py and
                           .html) with the version from each file's header)
Earlier:       2026-11-21 (7.2.3: once per program start, the console shows: program start, the app's
                           version, the app's folder, the Python program and the Streamlit version)
Earlier:       2026-11-03 (7.2.2: version 7.2.2 (Configuration: tab names, Emotion Motion tab))
Earlier:       2026-11-03 (7.2.1: the app's version is shown in the top-right corner of every page;
                           Listening is a tab of Configuration, so it is no longer a page of its own)
Earlier:       2026-11-03 (v7.1: "Mouth & motion" is now called Configuration; the voice is chosen
                           there, in its Voice tab, so there is no separate Voice page)
Earlier:       2026-10-20 (Voice calibration page removed: Kokoro voice needs no tuning)

Run (the port is chosen here, not in the code):
    streamlit run app.py --server.port 8501

Microphone access needs HTTPS (or localhost). On the server, add your certificate:
    --server.sslCertFile <cert.pem> --server.sslKeyFile <key.pem>
"""
import sys
from pathlib import Path

import streamlit as st

# Always use THIS folder's modules. Without this, Python can pick up a same-named module
# from another folder on its search path (e.g. an older copy of the app) and run old code.
APP_DIR = Path(__file__).resolve().parent
OWN = {"common", "style", "cicero_head", "cicero_listen", "cicero_talk"}
if sys.path[0] != str(APP_DIR):
    sys.path.insert(0, str(APP_DIR))
for name, mod in list(sys.modules.items()):
    file = getattr(mod, "__file__", None) or ""
    if name.split(".")[0] in OWN and not Path(file).resolve().is_relative_to(APP_DIR):
        del sys.modules[name]          # loaded from somewhere else: drop it, re-import from here

st.set_page_config(page_title="Cicero", page_icon="🏛️", layout="wide",
                   initial_sidebar_state="collapsed")

import style                       # noqa: E402  (after set_page_config, which must come first)
style.apply()                      # one look for buttons, boxes and notices on every page

APP_VERSION = "10.2.0"            # the app's version, shown in the top-right corner of every page


@st.cache_resource(show_spinner=False)
def _program_start():
    """Runs once per program start (Streamlit runs this file again on every click)."""
    import time
    t = time.strftime('%H:%M:%S')
    print(f"[{t}] PROGRAM START: Cicero talking heads, version {APP_VERSION}", flush=True)
    print(f"[{t}] Folder: {APP_DIR}", flush=True)
    print(f"[{t}] Python: {sys.executable}  ·  Streamlit {st.__version__}", flush=True)
    print(f"[{t}] Files and their versions:", flush=True)
    skip = {"vendor", "rhubarb", "settings", "__pycache__", ".streamlit", ".git"}
    files = sorted(f for f in APP_DIR.rglob("*") if f.suffix in (".py", ".html")
                   and not skip & set(f.relative_to(APP_DIR).parts))
    for f in files:
        version = "(no Version line in its header)"
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines()[:30]:
            if line.strip().startswith("Version:"):
                version = line.split("Version:", 1)[1].strip()
                break
        print(f"[{t}]   {str(f.relative_to(APP_DIR)):<45} {version}", flush=True)
    for line in (
            "NOTE: In a moment, two warnings will appear below, ending in \"warnings.warn(\" and",
            "      \"WeightNorm.apply(module, name, dim)\". They are normal and nothing is wrong.",
            "      They come from Kokoro, the program that makes the characters' voices, when it starts up:",
            "      notes from inside Kokoro about how it was built, not problems with this app.",
            "      The app works as it should. You can ignore them."):
        print(f"[{t}] {line}", flush=True)
    return True


_program_start()
st.markdown(f"<div style='position:fixed; top:0.55rem; right:4.5rem; z-index:999999; font-size:0.8rem; "
            f"color:#6e5a45; pointer-events:none'>Version {APP_VERSION}</div>", unsafe_allow_html=True)

import cicero_talk as talk        # noqa: E402  (the characters, from personas.json)

# One address per character: the conversation page, with his "link" word (e.g. .../dali)
missing = [name for name, p in talk.PERSONAS.items() if not p.get("link")]
if missing:
    import time
    text = ", ".join(missing)
    print(f"[{time.strftime('%H:%M:%S')}] ERROR: personas.json: no \"link\" (the word in the address) "
          f"for: {text}", flush=True)
    st.error(f"personas.json: no \"link\" (the word in the address) for: {text}")
    st.stop()
character_pages = {name: st.Page("views/conversation.py", title=name, icon="🏛️", url_path=p["link"])
                   for name, p in talk.PERSONAS.items()}
st.session_state.character_pages = character_pages     # the pages use these to go to a character

pages = {
    "": [st.Page("views/conversation.py", title="Conversation", icon="🏛️", default=True)],
    "Characters": list(character_pages.values()),
    "Calibrate": [
        st.Page("views/calibrate_head.py", title="Configuration", icon="⚙️"),
    ],
}
# No sidebar: Configuration is opened with the Configure button on the conversation page.
page = st.navigation(pages, position="hidden")
# whose address this is (None: the plain address, which opens the first character of the list)
st.session_state.page_character = next(
    (name for name, p in character_pages.items() if p.url_path == page.url_path), None)
page.run()
