"""Gazetteer + morphology-aware rule-based NER for historical Sanskrit / Tamil.

Sanskrit and Tamil attach case endings (vibhakti / urubu) and form long
compounds (samasa / punarchi), so a plain dictionary lookup misses most
mentions. The matcher therefore allows:
  * short forms (<=3 code points): the token itself plus at most 2 extra code points
  * medium forms (4 code points): a prefix of the token plus an inflectional suffix
  * long forms (>=5 code points): anywhere inside a compound token
A match may never cut an akshara in half (see _boundary_ok). Overlaps are resolved longest-first.
"""
import json
import os
import re
import unicodedata
from functools import lru_cache

from .script import tokens

DATA = os.path.join(os.path.dirname(__file__), "data")
MAX_SUFFIX = {"sa": 6, "ta": 8}
VIRAMA = {"्", "்"}
ENTITY_TYPES = ["PERSON", "PLACE", "DYNASTY", "DEITY", "TEXT", "TITLE", "ERA", "DATE", "ASTRO", "ARCHAIC"]

_NUM = re.compile(r"^[0-9०-९௦-௯]+$")
_TA_ORDINAL = re.compile(r"ஆவது$|ாவது$")


@lru_cache(maxsize=None)
def load_lexicon(lang):
    with open(os.path.join(DATA, f"lexicon_{lang}.json"), encoding="utf-8") as f:
        entries = json.load(f)["entries"]
    forms = []
    for e in entries:
        for form in e["forms"]:
            forms.append((unicodedata.normalize("NFC", form), e))
    forms.sort(key=lambda x: -len(x[0]))
    return entries, forms


def _is_mark(ch):
    return unicodedata.category(ch).startswith("M")


def _boundary_ok(token, start, end, lang="ta"):
    # Sanskrit stems end in an inherent vowel, so a following vowel sign / visarga /
    # anusvara is an inflection (शिव+ाय, भेषज+ं); only a virama would change the stem.
    # Tamil endings start after a consonant, so any following mark cuts the letter.
    if end < len(token):
        nxt = token[end]
        if nxt in VIRAMA or (lang == "ta" and _is_mark(nxt)):
            return False
    if start > 0 and token[start - 1] in VIRAMA:
        return False
    return True


def _match_token(tok, lang, forms):
    found = []
    for form, entry in forms:
        if " " in form:
            continue
        n = len(form)
        if n <= 3:
            if tok.startswith(form) and len(tok) - n <= 2 and _boundary_ok(tok, 0, n, lang):
                found.append((0, n, form, entry))
        elif n == 4:
            if tok.startswith(form) and len(tok) - n <= MAX_SUFFIX[lang] and _boundary_ok(tok, 0, n, lang):
                found.append((0, n, form, entry))
        else:
            i = tok.find(form)
            while i != -1:
                if _boundary_ok(tok, i, i + n, lang):
                    found.append((i, i + n, form, entry))
                i = tok.find(form, i + 1)
    return found


def _resolve(cands):
    """Keep the longest non-overlapping spans."""
    chosen = []
    for c in sorted(cands, key=lambda c: (-(c["end"] - c["start"]), c["start"])):
        if all(c["end"] <= k["start"] or c["start"] >= k["end"] for k in chosen):
            chosen.append(c)
    return sorted(chosen, key=lambda c: c["start"])


def extract_entities(text, lang):
    """Return list of {text, type, start, end, lemma, meaning, modern}."""
    _, forms = load_lexicon(lang)
    cands = []
    # 1. multi-word gazetteer entries (e.g. "இளங்கோ அடிகள்", "நந்தா விளக்கு")
    for form, entry in forms:
        if " " not in form:
            continue
        for m in re.finditer(re.escape(form), text):
            end = m.end()
            while end < len(text) and not text[end].isspace() and text[end] not in "।॥,.;:":
                end += 1  # absorb the case ending on the last word
            cands.append(_cand(text, m.start(), end, form, entry))
    # 2. single tokens (prefix / compound-internal matches)
    toks = list(tokens(text))
    for tok, s, _ in toks:
        for a, b, form, entry in _match_token(tok, lang, forms):
            # extend a prefix match over the inflectional suffix for display
            b2 = len(tok) if (a == 0 and len(form) <= 4) else b
            cands.append(_cand(text, s + a, s + b2, form, entry))
    # 3. dates: era word followed by a number / Tamil ordinal ("संवत् ९३", "யாண்டு ...ஆவது")
    for i, (tok, s, e) in enumerate(toks[:-1]):
        nxt, ns, ne = toks[i + 1]
        if any(tok.startswith(f) for f, en in forms if en["type"] == "ERA") and (
                _NUM.match(nxt) or _TA_ORDINAL.search(nxt)):
            cands.append({"text": text[s:ne], "type": "DATE", "start": s, "end": ne,
                          "lemma": tok, "meaning": "", "modern": "", "en": ""})
    return _resolve(cands)


def _cand(text, s, e, form, entry):
    return {"text": text[s:e], "type": entry["type"], "start": s, "end": e, "lemma": form,
            "meaning": entry.get("meaning", ""), "modern": entry.get("modern", ""),
            "en": entry.get("en", "")}


def group_entities(ents):
    out = {}
    for e in ents:
        bucket = out.setdefault(e["type"], [])
        if e["lemma"] not in [b["lemma"] for b in bucket]:
            bucket.append(e)
    return out
