"""File:      style.py
Location:  cicero_app_v4/style.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-10-21
Version:   v4

One look for every page. app.py calls apply() once; the pages need nothing.

Last modified: 2026-10-21 (v4: Streamlit's own "Press Enter to submit form" hint hidden: the
                           typing box's own text already says it, and the two drew over each other)
Earlier:       2026-10-21 (buttons are plain outlines: no drop shadow, no press-down movement)

The model is the Start recording button: cream button, dark-red outline and text, no shadow,
solid red only while something is active. Everything else follows it:
  buttons                      -> that same button
  Calibrate / Back links       -> plain red text links
  typing boxes, lists          -> white with a clear border, red border while typing in it
  notices                      -> one style, a coloured bar on the left: red = problem,
                                  brown = progress / information / done
The colours are the theme's (.streamlit/config.toml). The two components that draw their own
pages (record button, talking head) use the same colours in their own index.html.
"""
import streamlit as st

RED = "#8a1c1c"
CREAM = "#fbf7f0"
TEXT = "#2a1a10"
LINE = "#b9a68c"        # borders of boxes
BROWN = "#8a6d4b"       # bar of non-problem notices

CSS = f"""
<style>
/* ---------- Buttons: every Streamlit button, the same as the record button ---------- */
button[data-testid^="stBaseButton-primary"], button[data-testid^="stBaseButton-secondary"],
button[data-testid^="stBaseButton-tertiary"], button[data-testid^="baseButton-primary"],
button[data-testid^="baseButton-secondary"] {{
  background: {CREAM} !important; color: {RED} !important;
  border: 2px solid {RED} !important; border-radius: 10px !important;
  box-shadow: none !important;
  font-weight: 600 !important; padding: 0.4rem 1.1rem !important;
  transition: background 150ms ease;
}}
button[data-testid^="stBaseButton-"] p, button[data-testid^="baseButton-"] p {{
  color: {RED} !important; font-weight: 600 !important;
}}
button[data-testid^="stBaseButton-primary"]:hover, button[data-testid^="stBaseButton-secondary"]:hover,
button[data-testid^="stBaseButton-tertiary"]:hover, button[data-testid^="baseButton-primary"]:hover,
button[data-testid^="baseButton-secondary"]:hover {{
  background: color-mix(in srgb, {RED} 10%, {CREAM}) !important;
}}
button[data-testid^="stBaseButton-"]:active, button[data-testid^="baseButton-"]:active {{
  background: color-mix(in srgb, {RED} 20%, {CREAM}) !important;
}}
button[data-testid^="stBaseButton-"]:disabled, button[data-testid^="baseButton-"]:disabled {{
  opacity: 0.5;
}}

/* ---------- Page links (Calibrate, Back): plain red text links, never cut short ---------- */
[data-testid="stPageLink-NavLink"] {{ padding: 0 !important; background: none !important; }}
[data-testid="stPageLink-NavLink"] span, [data-testid="stPageLink-NavLink"] p {{
  color: {RED} !important; font-weight: 600 !important; white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
}}
[data-testid="stPageLink-NavLink"]:hover span, [data-testid="stPageLink-NavLink"]:hover p {{ text-decoration: underline; }}

/* ---------- Typing boxes and drop-down lists: white, clearly bordered ---------- */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div,
[data-testid="stFileUploaderDropzone"] {{
  background: #fff !important; border: 2px solid {LINE} !important; border-radius: 10px !important;
}}
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea, [data-baseweb="base-input"] {{
  background: #fff !important; color: {TEXT} !important;
}}
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:focus-within {{ border-color: {RED} !important; }}

/* Streamlit's "Press Enter to submit form" hint inside the typing box: hidden, because the box's
   own placeholder text already says it and the two were drawn on top of each other. */
[data-testid="InputInstructions"] {{ display: none !important; }}

/* ---------- Notices: one style, a coloured bar on the left ---------- */
[data-testid="stAlertContainer"] {{
  background: #fff !important; color: {TEXT} !important;
  border: 1px solid {LINE} !important; border-left: 6px solid {BROWN} !important;
  border-radius: 10px !important;
}}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]),
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{
  border-left-color: {RED} !important;
}}
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] div {{ color: {TEXT} !important; }}

/* ---------- Middle column (the one with the typing box): less blank space between items ---------- */
[data-testid="stColumn"]:has([data-testid="stForm"]) [data-testid="stVerticalBlock"],
[data-testid="column"]:has([data-testid="stForm"]) [data-testid="stVerticalBlock"] {{ gap: 0.4rem !important; }}
[data-testid="stColumn"]:has([data-testid="stForm"]) hr,
[data-testid="column"]:has([data-testid="stForm"]) hr {{ margin: 0.5rem 0 !important; }}

/* ---------- Sliders, ticks, radio buttons: the same red ---------- */
input[type="checkbox"], input[type="radio"], input[type="range"] {{ accent-color: {RED}; }}
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)