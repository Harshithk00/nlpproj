"""Script detection and Unicode normalisation for Devanagari (Sanskrit) and Tamil."""
import re
import unicodedata

DEVANAGARI = (0x0900, 0x097F)
TAMIL = (0x0B80, 0x0BFF)
_ZERO_WIDTH = dict.fromkeys(map(ord, "\ufeff\u200b\u200c\u200d\u00ad"), None)


def _in(ch, rng):
    return rng[0] <= ord(ch) <= rng[1]


def detect_language(text):
    """Return 'sa' for Devanagari-majority text, 'ta' for Tamil, None if neither."""
    deva = sum(_in(c, DEVANAGARI) for c in text)
    tam = sum(_in(c, TAMIL) for c in text)
    if deva == 0 and tam == 0:
        return None
    return "sa" if deva >= tam else "ta"


def script_ratio(text, lang):
    """Share of letters in the expected script (used to score OCR output)."""
    rng = DEVANAGARI if lang == "sa" else TAMIL
    letters = [c for c in text if not c.isspace() and not c.isdigit()]
    if not letters:
        return 0.0
    return sum(_in(c, rng) for c in letters) / len(letters)


def normalize(text):
    """NFC-normalise, strip zero-width marks (Tesseract emits ZWNJ after Tamil pulli), tidy dandas/whitespace."""
    text = unicodedata.normalize("NFC", text).translate(_ZERO_WIDTH)
    text = text.replace("||", "॥").replace("|", "।")
    text = re.sub(r"।\s*।", "॥", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


_SENT_SPLIT = re.compile(r"(?<=[।॥.!?])\s+")


def sentences(text):
    parts = [s.strip() for s in _SENT_SPLIT.split(text.replace("\n", " "))]
    return [s for s in parts if s]


_TOKEN = re.compile(r"[^\s।॥,.;:!?\"'()\[\]{}\-–—]+")


def tokens(text):
    """Yield (token, start, end) over script words."""
    for m in _TOKEN.finditer(text):
        yield m.group(0), m.start(), m.end()
