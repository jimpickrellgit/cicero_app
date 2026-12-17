"""File:      pronounce.py
Location:  cicero_app_v5/cicero_listen/pronounce.py
Copyright (c) 2026 Jim Pickrell. All rights reserved.
Date:      2026-10-23
Version:   v5.2

Pronunciation feedback for a spoken language, without forcing speech into any language.
The language-specific rules (expected pronunciation, tips, matching prompt) come from a
language profile in languages/ (lang). The Latin rules below stay here unchanged; the
Latin profile (languages/latin.py) points to them.

Last modified: 2026-10-23 (v5.2: unrecognized sounds stay in the sentence, in place, as a marker,
                           instead of being left out)
Earlier:       2026-10-23 (v5: the matching model comes from the language profile
                           (lang.check_model), asked through common.llm_chat)
Earlier:       2026-10-21 (v4: language profile as input instead of fixed Latin rules)

  1. WHAT YOU SAID      - the sounds actually made, from a phoneme recognizer that
                          knows no language and has no dictionary. Never altered.
  2. WHAT YOU SEEM TO   - the heard sounds matched word by word to the nearest real
     BE SAYING            Latin word forms (by sound only; grammar is not fixed).
  3. HOW TO FIX IT      - the heard sounds compared, sound by sound, with how those
                          Latin words are pronounced (classical), using fixed rules.

Setup (once):
  pip install torch transformers huggingface_hub openai
  (first run downloads the ~2 GB phoneme model; faster-whisper's audio
   decoder, already installed for the app, is used to read the recording)

Usage (from the app folder):
  python -m cicero_listen.pronounce --language latin recordings\\file.webm
  python -m cicero_listen.pronounce --language latin --sounds "v iː n iː v iː d iː v iː tʃ iː"

Needs your OpenAI key in ~/.openai_key (read by common.py) for step 2.
"""
import argparse
import difflib
import json
import os
import sys
import unicodedata

VERSION = "16 (2026-10-23, v5.2: unrecognized sounds shown in place)"   # bump on every change, so a run shows which file is in use
PHONEME_MODEL = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"

# ======================================================================
# 1. Hearing: audio -> phonemes (language-independent)
# ======================================================================

def load_hearing():
    """Load the phoneme recognizer once. Returns everything hear() needs."""
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoFeatureExtractor, AutoModelForCTC
    from transformers.utils import logging as hf_logging
    # Loading this model prints a long "weights not used / newly initialized" warning. It is a
    # known naming change in newer PyTorch (weight_g/weight_v -> parametrizations) that the
    # library converts on load; correct output shows the weights are in place. Hide only that noise.
    hf_logging.set_verbosity_error()

    extractor = AutoFeatureExtractor.from_pretrained(PHONEME_MODEL)
    model = AutoModelForCTC.from_pretrained(PHONEME_MODEL).eval()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    with open(hf_hub_download(PHONEME_MODEL, "vocab.json"), encoding="utf-8") as f:
        id_to_symbol = {i: s for s, i in json.load(f).items()}
    return {"extractor": extractor, "model": model, "device": device,
            "id_to_symbol": id_to_symbol, "pad": model.config.pad_token_id}


def hear(path, hearing=None):
    """Return (symbols, certainty): the phoneme symbols heard, in order, and for each one
    (probability, runner-up symbol, runner-up probability), averaged over its audio frames."""
    import torch
    from faster_whisper.audio import decode_audio   # only its audio file reader is used

    hearing = hearing or load_hearing()
    extractor, model, device = hearing["extractor"], hearing["model"], hearing["device"]
    id_to_symbol, pad = hearing["id_to_symbol"], hearing["pad"]
    audio = decode_audio(path, sampling_rate=16000)

    inputs = extractor(audio, sampling_rate=16000, return_tensors="pt")
    with torch.no_grad():
        probs = torch.softmax(model(inputs.input_values.to(device)).logits[0].float(), -1).cpu()
    ids = probs.argmax(-1).tolist()

    # Standard CTC decoding: merge repeats, drop the blank symbol.
    # Each symbol keeps the audio frames it came from, to measure how sure the model was.
    groups, previous = [], None
    for frame, i in enumerate(ids):
        if i != pad:
            s = id_to_symbol.get(i, "")
            if s and not (s.startswith("<") and s.endswith(">")):
                if i == previous and groups:
                    groups[-1][2].append(frame)
                else:
                    groups.append((s, i, [frame]))
        previous = i

    symbols, certainty = [], []
    for s, i, frames in groups:
        p = probs[frames].mean(0)
        p[i] = 0
        p[pad] = 0
        alt = int(p.argmax())
        symbols.append(s)
        certainty.append((float(probs[frames, i].mean()), id_to_symbol.get(alt, "?"), float(p[alt])))
    return symbols, certainty


# ======================================================================
# Sound inventory: normalizing symbols so heard and expected can be compared
# ======================================================================

# Closed and open vowels are kept apart: e (Italian 'bene') vs ɛ ('bed'), i ('machine') vs
# ɪ ('sit'), o (Italian 'sole') vs ɔ (Italian 'notte'), u ('food') vs ʊ ('book').
# Classical Latin long vowels are closed, short vowels open.
VOWELS = set("aeiouyəæʌɛɪɔʊʏ")
AFFRICATES = {"tʃ", "dʒ", "ts", "dz"}
# Variants that sound the same for our purpose -> one base symbol.
SAME = {"ɑ": "a", "ɐ": "a", "ɒ": "ɔ", "ɨ": "ɪ", "ɜ": "ə", "ɘ": "ə", "ɵ": "o", "ɯ": "u", "ɡ": "g", "ɾ": "r", "ɫ": "l", "ŋ": "n"}
SPLIT = {"ɚ": ["ə", "ɹ"], "ɝ": ["ə", "ɹ"]}


def normalize(symbols, same, with_source=False):
    """Phoneme symbols -> list of (base sound, is_long). Word separators '|' are dropped.
    same: the language's table of sound variants that count as one (lang.same; Latin: SAME).
    with_source=True adds the index of the heard symbol each sound came from."""
    out = []
    for n, sym in enumerate(symbols):
        if sym == "|":
            continue
        long = "ː" in sym
        core = "".join(c for c in sym.replace("ː", "")
                       if not unicodedata.category(c).startswith("M") and c not in "ʰʲʷˠˤ̃ˑ")
        if not core:
            continue
        if core in AFFRICATES:
            parts = [core]
        else:
            parts = []
            for c in core:                  # diphthongs like "aɪ" become two sounds
                parts.extend(SPLIT.get(c, [same.get(c, c)]))
        for k, p in enumerate(parts):
            item = (p, long and k == len(parts) - 1)
            out.append(item + (n,) if with_source else item)
    return out


UNSURE = 0.75   # below this probability, a heard sound is reported as uncertain


def base_of(symbol, same):
    n = normalize([symbol], same)
    return n[0][0] if len(n) == 1 else symbol


# ======================================================================
# 3a. Expected pronunciation: Latin spelling -> sounds (classical rules)
# ======================================================================

LONG = {"ā": "a", "ē": "e", "ī": "i", "ō": "o", "ū": "u", "ȳ": "y"}
DIPHTHONGS = {"ae": ["a", "ɪ"], "oe": ["o", "ɪ"], "au": ["a", "ʊ"], "ei": ["e", "ɪ"], "eu": ["e", "ʊ"]}
SHORT_QUALITY = {"e": "ɛ", "i": "ɪ", "o": "ɔ", "u": "ʊ", "y": "ʏ"}   # short vowels are open
CONSONANTS = {"c": "k", "k": "k", "q": "k", "g": "g", "v": "w", "j": "j", "x": None, "z": "z",
              "b": "b", "d": "d", "f": "f", "h": "h", "l": "l", "m": "m", "n": "n",
              "p": "p", "r": "r", "s": "s", "t": "t"}


def classical_sounds(word):
    """Classical pronunciation of one Latin word written with macrons, v and j."""
    w = word.lower().strip(".,;:!?\"'()")
    out, i = [], 0
    while i < len(w):
        c, nxt = w[i], w[i + 1] if i + 1 < len(w) else ""
        if c + nxt in DIPHTHONGS:
            out += [(s, False) for s in DIPHTHONGS[c + nxt]]
            i += 2
            continue
        if c + nxt in ("ph", "th", "ch"):
            out.append(({"ph": "p", "th": "t", "ch": "k"}[c + nxt], False))
            i += 2
            continue
        if c == "q" and nxt == "u":
            out += [("k", False), ("w", False)]
            i += 2
            continue
        if c == "x":
            out += [("k", False), ("s", False)]
        elif c in LONG:
            out.append((LONG[c], True))
        elif c in "aeiouy":
            out.append((SHORT_QUALITY.get(c, c), False))
        elif c in CONSONANTS:
            if not (out and out[-1] == (CONSONANTS[c], False)):   # double consonants: compare as one
                out.append((CONSONANTS[c], False))
        i += 1
    return out


# ======================================================================
# Describing sounds to a learner
# ======================================================================

DESCRIBE = {
    "k": "'k' as in 'skin'", "g": "'g' as in 'get'", "tʃ": "'ch' as in 'church'",
    "dʒ": "'j' as in 'jam'", "ʃ": "'sh' as in 'shoe'", "s": "'s' as in 'sun'", "z": "'z' as in 'zoo'",
    "w": "'w' as in 'wine'", "v": "'v' as in 'vine'", "j": "'y' as in 'yes'", "h": "'h' as in 'hat'",
    "r": "a tapped or rolled 'r'", "ɹ": "an English 'r'", "θ": "'th' as in 'thin'",
    "ð": "'th' as in 'this'", "l": "'l'", "m": "'m'", "n": "'n'", "p": "'p'", "b": "'b'",
    "t": "'t'", "d": "'d'", "f": "'f'", "ŋ": "'ng' as in 'singer'",
    "a": "'a' as in 'father'",
    "e": "closed 'e' as in Italian 'bene', like 'ay' in 'say' without sliding into 'ee'",
    "ɛ": "open 'e' as in 'bed'",
    "i": "'ee' as in 'machine'", "ɪ": "'i' as in 'sit'",
    "o": "closed 'o' as in Italian 'sole', like 'oh' without sliding into 'oo'",
    "ɔ": "open 'o' as in Italian 'notte', close to 'aw' in 'law'",
    "u": "'oo' as in 'food'", "ʊ": "'oo' as in 'book'",
    "y": "French 'u': say 'ee' with rounded lips", "ʏ": "short French 'u'",
    "ə": "a weak 'uh'", "ʌ": "'u' as in 'cup'", "æ": "'a' as in 'cat'",
}
TIPS = {
    ("tʃ", "k"): "In classical Latin, c is always hard like 'k', even before e and i.",
    ("s", "k"): "In classical Latin, c is always hard like 'k', even before e and i.",
    ("v", "w"): "In classical Latin, v is the consonant u, pronounced like English 'w'.",
    ("ɛ", "e"): "Long ē is closed: like Italian 'bene', not the open e of 'bed'.",
    ("e", "ɛ"): "Short e is open, as in 'bed'.",
    ("ɪ", "i"): "Long ī is 'ee' as in 'machine', not the 'i' of 'sit'.",
    ("i", "ɪ"): "Short i is as in 'sit', not 'ee'.",
    ("ɔ", "o"): "Long ō is closed: like Italian 'sole', not the open o of 'notte'.",
    ("o", "ɔ"): "Short o is open, as in Italian 'notte'.",
    ("ʊ", "u"): "Long ū is 'oo' as in 'food', not the 'oo' of 'book'.",
    ("u", "ʊ"): "Short u is as in 'book', not 'food'.",
    ("dʒ", "g"): "g is always hard, as in 'get'.",
    ("z", "s"): "s is always 's' as in 'sun', never 'z'.",
    ("ɹ", "r"): "Tap or roll the r, as in Spanish or Italian, not the English r.",
    ("æ", "a"): "Latin a is open, as in 'father', not as in 'cat'.",
    ("θ", "t"): "Latin th is simply 't'.",
    ("dʒ", "j"): "Consonant i (j) sounds like 'y' in 'yes'.",
}

# Differences we deliberately do not comment on. A tapped Latin r and an American flapped
# d or t (as in 'ladder', 'water') are acoustically too close for the recognizer to tell
# apart reliably, it rarely matters in real speech, and the learner can judge it far better
# by ear than this software can. (heard, expected) pairs:
NOT_REPORTED = {("r", "d"), ("r", "t")}


def accept_unreported(heard, expected):
    """Where a heard sound differs from the expected one only by a NOT_REPORTED pair,
    treat it as the expected sound, so it is neither corrected nor displayed as different."""
    h = [b for b, _ in heard]
    e = [b for b, _ in expected]
    out = list(heard)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=h, b=e, autojunk=False).get_opcodes():
        if op == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                if (h[i1 + k], e[j1 + k]) in NOT_REPORTED:
                    out[i1 + k] = (e[j1 + k], heard[i1 + k][1])
    return out
RESPELL_VOWEL = {"a": "ah", "e": "ay", "ɛ": "eh", "i": "ee", "ɪ": "i", "o": "oh", "ɔ": "aw",
                 "u": "oo", "ʊ": "uu", "y": "ü", "ʏ": "ü", "ə": "uh", "ʌ": "uh", "æ": "a"}
RESPELL_PAIR = {("a", "ɪ"): "eye", ("a", "i"): "eye", ("a", "ʊ"): "ow", ("a", "u"): "ow",
                ("o", "ɪ"): "oy", ("ɔ", "ɪ"): "oy", ("o", "i"): "oy",
                ("e", "ɪ"): "ay-ee", ("e", "i"): "ay-ee", ("o", "ʊ"): "oh-oo", ("o", "u"): "oh-oo"}
RESPELL_CONS = {"tʃ": "ch", "dʒ": "j", "ʃ": "sh", "θ": "th", "ð": "th", "j": "y", "ɹ": "r"}


def ipa(sounds, classical=False):
    """Sounds as an IPA string (vowel qualities are already part of each sound)."""
    return "".join(b + "ː" if long else b for b, long in sounds)


def describe(s):
    """IPA symbol first, then an English hint, e.g. [k] ('k' as in 'skin')."""
    hint = DESCRIBE.get(s)
    return f"[{s}] ({hint})" if hint else f"[{s}]"


def respell(sounds):
    """Rough English-style spelling with syllable breaks, e.g. w i k i -> 'wee-kee'."""
    bases = [b for b, _ in sounds]
    parts, i = [], 0
    while i < len(bases):
        b = bases[i]
        is_vowel = b in VOWELS
        nxt = bases[i + 1] if i + 1 < len(bases) else None
        # hyphen before a consonant that starts a new syllable
        if (not is_vowel and nxt in VOWELS and parts
                and any(x in VOWELS for x in bases[:i])):
            parts.append("-")
        if is_vowel and nxt is not None and (b, nxt) in RESPELL_PAIR and (
                i + 2 >= len(bases) or bases[i + 2] not in VOWELS):
            parts.append(RESPELL_PAIR[(b, nxt)])
            i += 2
            continue
        parts.append(RESPELL_VOWEL.get(b, b) if is_vowel else RESPELL_CONS.get(b, b))
        i += 1
    return "".join(parts)


# Vowel-length feedback settings. The recognizer rarely marks length at all, so a vowel heard
# without a length mark is weak evidence; a vowel heard *with* a length mark where Latin has a
# short one is positive evidence.
VOWEL_LENGTH_MODES = {
    "off": "Off",
    "clear": "Only when clearly heard",
    "all": "All hints",
}
DEFAULT_VOWEL_LENGTH = "clear"


def advice(heard, expected, word, lang, sure=None, vowel_length=DEFAULT_VOWEL_LENGTH):
    """Sound-by-sound differences between heard and expected, as plain-language tips.
    sure: for each heard sound, (probability, runner-up symbol, runner-up probability) or None.
    word: the word as written (shown in vowel-length hints); lang: the language profile.
    vowel_length: "off" (never comment), "clear" (only a vowel clearly heard long where the
    language has a short one), or "all" (also long vowels not heard as long; a hint only)."""
    sure = sure or [None] * len(heard)
    h = [b for b, _ in heard]
    e = [b for b, _ in expected]
    tips, lengths = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=h, b=e, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                hl, el = heard[i1 + k][1], expected[j1 + k][1]
                if h[i1 + k] in VOWELS and hl != el:
                    lengths.append((e[j1 + k], el))
        elif op == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                hs, es = h[i1 + k], e[j1 + k]
                if (hs, es) in NOT_REPORTED:
                    continue
                tip = lang.tips.get((hs, es))
                if tip is None and hs in ("ə", "ʌ") and es in VOWELS:
                    tip = "Give the vowel its full sound; don't reduce it to 'uh'."
                c = sure[i1 + k]
                if c and c[0] < UNSURE and base_of(c[1], lang.same) == es:
                    tips.append(f"I heard {describe(hs)}, but not clearly: it was close to [{es}] "
                                f"({c[0]:.0%} for [{hs}], {c[2]:.0%} for [{es}]). If you made a clear "
                                f"[{es}], this may be my mistake."
                                + (f" If not: {tip[0].lower() + tip[1:]}" if tip else ""))
                else:
                    tips.append(f"You said {describe(hs)}; it should be {describe(es)}."
                                + (f" {tip}" if tip else ""))
        elif op in ("replace", "delete", "insert"):
            said = " + ".join(describe(s) for s in h[i1:i2])
            want = " + ".join(describe(s) for s in e[j1:j2])
            prev = h[i1 - 1] if i1 > 0 else None
            if op == "delete" and h[i1:i2] in (["i"], ["ɪ"], ["u"], ["ʊ"]) and prev in ("e", "o"):
                tips.append(f"Keep the {describe(prev)} pure; don't let it slide into "
                            f"{'ay' if prev == 'e' else 'oh-oo'}.")
            elif op == "delete":
                tips.append(f"You added {said}, which isn't in the word.")
            elif op == "insert":
                tips.append(f"You left out {want}.")
            else:
                tips.append(f"You said {said}; it should be {want}.")
    too_long = [v for v, should_be_long in lengths if not should_be_long]
    not_long = [v for v, should_be_long in lengths if should_be_long]
    if vowel_length in ("clear", "all") and too_long:
        tips.append("Vowel length: you held " + ", ".join(f"[{v}]" for v in too_long)
                    + f" long, but it is short in {word}. Keep it brief.")
    if vowel_length == "all" and not_long:
        tips.append(f"Vowel length: hold the vowels marked with a line longer: {word}. "
                    "(A hint only: length is hard to judge from a recording.)")
    return tips


# ======================================================================
# 2. Matching heard sounds to Latin words (by sound only)
# ======================================================================

MATCH_PROMPT = """You help a Latin pronunciation trainer. You receive the speech sounds a learner
actually made, as space-separated IPA phoneme symbols from a phoneme recognizer.

Split the symbols into words and, for each word, give the real Latin word form the learner
was most likely attempting, judged by SOUND ONLY.

Rules:
- Copy the symbols exactly. Each word's "sounds" must be a run of the given symbols, in order,
  and all words together must reproduce the full sequence: nothing added, removed, or changed.
- Match by sound, not by grammar. Keep the ending the learner actually said: if the sounds point
  to "puellam", answer "puellam" even when "puella" would be grammatical. Never fix grammar.
- Allow for pronunciation errors (e.g. English-style 'v', 'ch', 'ay', reduced vowels).
- Write Latin with macrons for long vowels, v for consonantal u, j for consonantal i.
- If no Latin word is plausible for some sounds, use "" for word.
- translation: the English meaning of the matched words."""

MATCH_SCHEMA = {
    "name": "word_match",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["words", "translation"],
        "properties": {
            "translation": {"type": "string"},
            "words": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["sounds", "word"],
                    "properties": {"sounds": {"type": "string"}, "word": {"type": "string"}},
                },
            },
        },
    },
}


def match_words(symbols, lang):
    """Split the heard sounds into words of the language (lang.match_prompt), by sound only.
    The model is the language's: lang.check_model."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from common import llm_chat            # the app's one way to ask a language model
    reply = llm_chat(lang.check_model,
                     [{"role": "system", "content": lang.match_prompt},
                      {"role": "user", "content": " ".join(symbols)}],
                     schema=MATCH_SCHEMA, exact=True)
    return json.loads(reply)


def check_unaltered(symbols, match):
    """The matcher may only split the heard sounds, never change them."""
    original = [s for s in symbols if s != "|"]
    returned = [s for w in match["words"] for s in w["sounds"].split() if s != "|"]
    return original == returned, original, returned


# ======================================================================
# Report
# ======================================================================

UNRECOGNIZED = "(unrecognized)"   # stands in the sentence where sounds matched no word


def analyze(symbols, match, lang, certainty=None, vowel_length=DEFAULT_VOWEL_LENGTH):
    """All results as data, used by both the text report and the app. lang: language profile."""
    certainty = certainty or [None] * len(symbols)
    out = {
        "heard_ipa": " ".join(symbols), "heard_rough": respell(normalize(symbols, lang.same)),
        "unsure": [(sym, c) for sym, c in zip(symbols, certainty)
                   if c and c[0] < UNSURE and base_of(sym, lang.same) != base_of(c[1], lang.same)
                   and (base_of(sym, lang.same), base_of(c[1], lang.same)) not in NOT_REPORTED],
        "problem": None, "words": None, "score": None,
    }
    if match is None:
        return out
    ok, original, returned = check_unaltered(symbols, match)
    if not ok:
        out["problem"] = (" ".join(original), " ".join(returned))
        return out

    kept = [c for sym, c in zip(symbols, certainty) if sym != "|"]
    offset, words, right, total = 0, [], 0, 0
    for w in match["words"]:
        tokens = [t for t in w["sounds"].split() if t != "|"]
        word_certainty = kept[offset:offset + len(tokens)]
        offset += len(tokens)
        heard_src = normalize(tokens, lang.same, with_source=True)
        heard = [(b, l) for b, l, _ in heard_src]
        sure = [word_certainty[n] for _, _, n in heard_src]
        entry = {"word": w["word"], "plain": lang.plain(w["word"])}
        if w["word"]:
            expected = lang.sounds(w["word"])
            heard = accept_unreported(heard, expected)   # differences we deliberately ignore
            entry.update(target_ipa=ipa(expected, classical=True), target_rough=respell(expected),
                         tips=advice(heard, expected, w["word"], lang, sure, vowel_length))
            # Score: share of the word's sounds said right (vowel length not counted).
            sm = difflib.SequenceMatcher(a=[b for b, _ in heard], b=[b for b, _ in expected],
                                         autojunk=False)
            right += sum(block.size for block in sm.get_matching_blocks())
            total += max(len(heard), len(expected))
        else:
            entry["tips"] = None
            total += len(heard)
        entry.update(said_ipa=ipa(heard), said_rough=respell(heard))
        words.append(entry)

    # "What you said" with the deliberately ignored differences set aside.
    out["heard_ipa"] = " ".join(w["said_ipa"] for w in words)
    out["heard_rough"] = " ".join(w["said_rough"] for w in words)
    # The sentence is built here from the matched words, never taken from the model's
    # own summary, so it can't drop or merge words. Unrecognized sounds stay in place:
    #   sentence        for the grammar check and the character: the gap is marked UNRECOGNIZED
    #   sentence_shown  for the learner: the gap shows what it sounded like
    #   recognized      True if at least one word was recognized
    sentence = " ".join(w["plain"] if w["word"] else UNRECOGNIZED for w in words)
    sentence_shown = " ".join(w["plain"] if w["word"] else f'(unrecognized, sounds like "{w["said_rough"]}")'
                              for w in words)
    out.update(words=words, sentence=sentence, sentence_shown=sentence_shown,
               recognized=any(w["word"] for w in words), translation=match["translation"],
               score=round(100 * right / total) if total else None)
    return out


def report(symbols, match, lang, certainty=None, details=False, vowel_length=DEFAULT_VOWEL_LENGTH):
    r = analyze(symbols, match, lang, certainty, vowel_length)
    lines = ["WHAT YOU SAID"]
    if not symbols:
        return lines + ["  (no speech sounds heard)"]
    lines += [f"  /{r['heard_ipa']}/", f"  roughly: \"{r['heard_rough']}\""]
    if details and r["unsure"]:
        lines.append("  not clearly heard: " + ", ".join(
            f"[{sym}] {c[0]:.0%} (next best [{c[1]}] {c[2]:.0%})" for sym, c in r["unsure"]))
    lines.append("")
    if r["problem"]:
        return lines + ["PROBLEM: the word matcher changed the heard sounds, so its result is not used.",
                        f"  heard:    {r['problem'][0]}", f"  returned: {r['problem'][1]}"]
    if r["words"] is None:
        return lines
    lines += ["WHAT YOU SEEM TO BE SAYING", f"  {r['sentence_shown']}  -  \"{r['translation']}\"", "",
              f"HOW TO FIX IT ({lang.standard})   score: {r['score']}"]
    for w in r["words"]:
        if w["tips"] is None:
            lines.append(f"  /{w['said_ipa']}/ (\"{w['said_rough']}\"): I couldn't match this to a {lang.name} word.")
        elif not w["tips"]:
            lines.append(f"  {w['plain']}: good. You said /{w['said_ipa']}/ (\"{w['said_rough']}\").")
        else:
            lines.append(f"  {w['plain']}: you said /{w['said_ipa']}/ (\"{w['said_rough']}\"); "
                         f"{lang.standard_short} is /{w['target_ipa']}/ (\"{w['target_rough']}\").")
            lines += [f"    - {t}" for t in w["tips"]]
    if all(w["tips"] == [] for w in r["words"]):
        lines.append("  " + lang.praise_sounds)
    return lines


def main():
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import languages                       # the language profiles (latin, maori, ...)
    p = argparse.ArgumentParser()
    p.add_argument("--language", required=True, choices=sorted(languages.LANGUAGES),
                   help="which language profile to use")
    p.add_argument("recording", nargs="?")
    p.add_argument("--sounds", help="phoneme symbols to use instead of a recording "
                                    "(for testing; 'r@0.58/d@0.31' adds a certainty)")
    p.add_argument("--no-match", action="store_true", help="only show what was heard")
    p.add_argument("--vowel-length", choices=list(VOWEL_LENGTH_MODES), default=DEFAULT_VOWEL_LENGTH,
                   help="vowel-length feedback: off, clear (only when clearly heard; default), all")
    p.add_argument("--details", action="store_true",
                   help="also show sounds the recognizer was unsure about (for checking the software)")
    args = p.parse_args()
    print(f"pronounce.py version {VERSION}")
    lang = languages.get(args.language)
    if not args.recording and not args.sounds:
        import glob
        here = os.path.dirname(os.path.abspath(__file__))
        found = [f for f in glob.glob(os.path.join(here, "recordings", "*.webm"))]
        if not found:
            p.error("no recordings found: record something in the app first")
        args.recording = max(found, key=os.path.getmtime)
        print(f"Testing the newest recording: {os.path.basename(args.recording)}\n")

    if args.sounds:
        symbols, certainty = [], []
        for tok in args.sounds.split():
            if "@" in tok:
                (sym, p1), (alt, p2) = (x.split("@") for x in tok.split("/"))
                symbols.append(sym)
                certainty.append((float(p1), alt, float(p2)))
            else:
                symbols.append(tok)
                certainty.append(None)
    else:
        symbols, certainty = hear(args.recording)
    try:
        match = None if args.no_match or not symbols else match_words(symbols, lang)
    except RuntimeError as err:
        sys.exit(str(err))
    print("\n".join(report(symbols, match, lang, certainty, args.details, args.vowel_length)))


if __name__ == "__main__":
    main()
