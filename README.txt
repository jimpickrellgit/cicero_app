File:      README.txt
Location:  cicero_app_v6/README.txt
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-10-24
Version:   v6

Historical characters - listen + talk + animate, in their own languages
=======================================================================

Run (conda env "youtube"; choose the port when you start it):
  streamlit run app.py --server.port 8501
  (server, for the microphone you need HTTPS:
   add --server.sslCertFile <cert.pem> --server.sslKeyFile <key.pem>)

Pages
  Conversation                 talk to a character: record or type in his language, or press
                               an "Ask him" button; feedback under each of your turns
  Calibrate > Mouth & motion   mouth shapes + life motion (the head tuner)
  Calibrate > Listening        vowel-length feedback, silence timeout, mic level, test bench
                               (choose the language to test)

Characters and languages (v5)
  personas.json             THE CHARACTERS: name, language, about (for the learner),
                            biography + personality (for OpenAI), voice, head model,
                            avatar, "Ask him" phrases, friend easter egg. Edit freely.
  languages/                ONE FILE PER LANGUAGE: pronunciation rules, tips, matching and
                            grammar-check instructions, spelling rules for the character,
                            voice respelling.
                              latin.py   points to the Latin rules where they always were
                                         (cicero_listen/pronounce.py, cicero_talk)
                              maori.py   te reo Māori (first version: tune by ear)
                              nahuatl.py Classical Nahuatl (new in v5, first version: tune by ear)
  Add a character:  a new entry in personas.json.
  Add a language:   a new file in languages/ (same names as nahuatl.py), listed in
                    languages/__init__.py, then a character that uses it.

Language models (v5)
  Each language file names its own models: chat_model (the character's replies) and
  check_model (grammar check + matching heard sounds to words), e.g.
      chat_model = {"model": "gpt-5.6-luna", "effort": "low"}
  effort "none" = a model without thinking (gpt-4o family); low/medium/high = how long a
  thinking model may think. Every request goes through one function: common.llm_chat.
    Latin, Māori   gpt-4o-mini replies, gpt-4o checks (unchanged from v4)
    Nahuatl        gpt-5.6-luna, low effort (gpt-4o is useless for Nahuatl: nahuatl_test.py)
  The reply's timing line shows which model answered.

Folders
  app.py, views/            the pages
  common.py                 OpenAI key (~/.openai_key, one line) and settings helpers
  cicero_listen/            listening engine: pronounce.py, recorder, grammar check
  cicero_talk/              talking engine: characters, replies, voice (Kokoro)
  cicero_head/              3D head + lipsync; head models (.glb or .fbx) in cicero_head/frontend/
                            (v6: .fbx loads with three.js's FBXLoader; keep CC5's texture folder
                            next to the .fbx; the head shows what it found: mouth shapes, jaw bone)
  rhubarb/                  timing tool: Windows 1.14 and Linux 1.10
  settings/                 everything you calibrate: mouth_shapes.json, listening.json
  recordings/               every learner recording (.webm)

Linux server needs (once):  sudo apt-get install espeak-ng

Test pronounce.py on its own (from this folder):
  python -m cicero_listen.pronounce --language latin recordings/<file>.webm
  python -m cicero_listen.pronounce --language maori recordings/<file>.webm
