"""Same-language simplified explanation.

Steps: (1) split into sentences, (2) replace archaic / technical words with
their modern equivalents from the lexicon, (3) build a short explanation in
the SAME language from templates filled with the topic and the entities
found, plus a glossary of difficult words. An optional LLM (Google Gemini)
can rewrite the result more fluently; it is off by default.
"""
from .ner import group_entities
from .script import sentences

T = {
    "sa": {
        "topic": "अयं ग्रन्थः «{topic}» इति विषये अस्ति।",
        "PERSON": "अत्र उल्लिखिताः जनाः — {items}।",
        "PLACE": "स्थानानि — {items}।",
        "DYNASTY": "राजवंशाः — {items}।",
        "DEITY": "देवताः — {items}।",
        "TEXT": "ग्रन्थाः लेखाः च — {items}।",
        "DATE": "कालः — {items}।",
        "ASTRO": "ज्योतिषपदानि — {items}।",
        "simple": "सरलः अर्थः",
        "gloss": "कठिनशब्दानाम् अर्थः",
        "summary": "सारांशः",
    },
    "ta": {
        "topic": "இந்த ஆவணம் «{topic}» பற்றியது.",
        "PERSON": "இதில் குறிப்பிடப்படும் நபர்கள் — {items}.",
        "PLACE": "இடங்கள் — {items}.",
        "DYNASTY": "அரச மரபுகள் — {items}.",
        "DEITY": "தெய்வங்கள் — {items}.",
        "TEXT": "நூல்களும் ஆவணங்களும் — {items}.",
        "DATE": "காலம் — {items}.",
        "ASTRO": "வானியல் சொற்கள் — {items}.",
        "simple": "எளிய பொருள்",
        "gloss": "கடினச் சொற்களின் பொருள்",
        "summary": "சுருக்கம்",
    },
}


_STOP = set(" \n\t।॥,.;:!?")


def modernise(text, entities):
    """Put the modern word in brackets after each archaic word: "भेषजं (औषधम्)".

    A bracketed gloss keeps the original reading visible (important for
    scholars) while making the sentence readable for a modern reader.
    Works right to left so earlier offsets stay valid.
    """
    out = text
    done = set()
    for e in sorted(entities, key=lambda e: -e["start"]):
        if not e.get("modern"):
            continue
        end = e["end"]
        while end < len(out) and out[end] not in _STOP:
            end += 1
        if end in done:
            continue
        done.add(end)
        out = out[:end] + f" ({e['modern']})" + out[end:]
    return out


def explain(text, lang, entities, topic_native, use_llm=False):
    t = T[lang]
    groups = group_entities(entities)
    summary = [t["topic"].format(topic=topic_native)]
    for key in ["PERSON", "PLACE", "DYNASTY", "DEITY", "TEXT", "DATE", "ASTRO"]:
        if key in groups:
            items = ", ".join(e["lemma"] if key != "DATE" else e["text"] for e in groups[key])
            summary.append(t[key].format(items=items))
    simple = sentences(modernise(text, entities))
    glossary = []
    seen = set()
    for e in entities:
        if e["lemma"] in seen or not e.get("meaning"):
            continue
        seen.add(e["lemma"])
        glossary.append({"word": e["text"], "meaning": e["meaning"], "modern": e.get("modern", "")})
    result = {"summary": summary, "simplified": simple, "glossary": glossary,
              "headings": {"summary": t["summary"], "simple": t["simple"], "gloss": t["gloss"]},
              "llm": None}
    if use_llm:
        result["llm"] = _paraphrase(text, lang)
    return result


def _paraphrase(text, lang):
    """Optional: ask Gemini for a fluent same-language paraphrase."""
    from .llm import LLMError, gemini
    lang_name = "Sanskrit (Devanagari)" if lang == "sa" else "Tamil"
    prompt = (f"Explain the following ancient {lang_name} passage in simple, modern {lang_name}. "
              f"Reply ONLY in {lang_name}, in 2-4 short sentences.\n\n{text}")
    try:
        return gemini(prompt, temperature=0.3)
    except LLMError as exc:
        return f"[LLM unavailable: {exc}]"
