"""English layer: word meanings and a summary from the lexicon (offline, instant),
plus an optional full translation by Google Gemini (needs GEMINI_API_KEY).

The lexicon's English meanings are given to the model as a glossary, so names,
titles and archaic words are translated the way historians would.
"""
from .llm import LLMError, gemini, model_name
from .ner import group_entities

LANG_NAME = {"sa": "Sanskrit", "ta": "Tamil"}
_GROUPS = [("PERSON", "People mentioned"), ("PLACE", "Places"), ("DYNASTY", "Dynasties"),
           ("DEITY", "Deities"), ("TEXT", "Texts and documents"), ("DATE", "Date"),
           ("ASTRO", "Astronomical terms")]


def _name(e):
    """'Rajaraja – Chola king who …' -> 'Rajaraja'; archaic words have no name part."""
    en = e.get("en", "")
    return en.split(" – ")[0] if " – " in en else (en or e["lemma"])


_DIGITS = str.maketrans("०१२३४५६७८९௦௧௨௩௪௫௬௭௮௯", "01234567890123456789")
_ERA = {"संवत्": "Samvat", "शकवर्ष": "Shaka year", "कलियुग": "Kali Yuga", "யாண்டு": "regnal year"}


def _date(t):
    """'संवत् ९३' -> 'Samvat 93 (संवत् ९३)'. Unknown words stay as they are."""
    en = t.translate(_DIGITS)
    for k, v in _ERA.items():
        en = en.replace(k, v)
    return en if en == t else f"{en} ({t})"


def summary(lang, entities, topic_en):
    out = [f"This {LANG_NAME[lang]} document is about {topic_en}."]
    groups = group_entities(entities)
    for key, label in _GROUPS:
        if key in groups:
            items = [_date(e["text"]) if key == "DATE" else _name(e) for e in groups[key]]
            out.append(f"{label}: {', '.join(dict.fromkeys(items))}.")
    return out


def glossary(entities):
    seen, rows = set(), []
    for e in entities:
        if e.get("en") and e["lemma"] not in seen:
            seen.add(e["lemma"])
            rows.append({"word": e["text"], "type": e["type"], "en": e["en"]})
    return rows


def _parse(reply):
    """Split the model's reply into a word-by-word gloss and the final translation."""
    head, _, tail = reply.partition("TRANSLATION:")
    words = []
    for line in head.splitlines():
        line = line.strip().lstrip("-*• ").strip()
        if " = " in line:
            w, m = line.split(" = ", 1)
            words.append({"word": w.strip(), "en": m.strip()})
    return (tail.strip() or head.strip()), words


def translate(text, lang, entities, model=None):
    """Full English translation from Gemini.

    Returns {"translation", "words", "model"} or {"error"}.
    """
    gl = "\n".join(f"- {g['word']} = {g['en']}" for g in glossary(entities))
    prompt = (f"Translate this ancient {LANG_NAME[lang]} passage into simple modern English. "
              "The text comes from OCR and may contain small spelling errors.\n"
              + (f"Known word meanings:\n{gl}\n" if gl else "")
              + 'First write each word, exactly as written in the original script, with its English meaning, '
              + 'one per line, as "word = meaning". '
              + 'Then write a line "TRANSLATION:" followed by one fluent English translation.\n\n'
              + f"{LANG_NAME[lang]} passage:\n{text}")
    try:
        translation, words = _parse(gemini(prompt))
        return {"translation": translation, "words": words, "model": model_name()}
    except LLMError as exc:
        return {"error": f"Full translation unavailable: {exc}"}


def english(text, lang, entities, topic_en, full=False):
    res = {"summary": summary(lang, entities, topic_en), "glossary": glossary(entities),
           "translation": None, "words": [], "model": None, "error": None}
    if full:
        res.update(translate(text, lang, entities))
    return res
