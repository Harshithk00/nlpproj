"""End-to-end pipeline: image/text -> OCR -> normalise -> NER -> classify -> explain."""
import time

from PIL import Image

from .classify import classify
from .ner import extract_entities, group_entities
from .ocr import ocr_image
from .script import detect_language, normalize
from .english import english
from .simplify import explain


def analyze_text(text, lang="auto", use_llm=False, ocr=None, translate=False):
    t0 = time.time()
    text = normalize(text)
    if lang == "auto":
        lang = detect_language(text) or "sa"
    ents = extract_entities(text, lang)
    topic = classify(text, lang)
    expl = explain(text, lang, ents, topic["label_native"], use_llm=use_llm)
    return {
        "lang": lang,
        "text": text,
        "ocr": ocr,
        "entities": ents,
        "entity_groups": {k: [e["lemma"] for e in v] for k, v in group_entities(ents).items()},
        "topic": topic,
        "explanation": expl,
        "english": english(text, lang, ents, topic["label_en"], full=translate),
        "seconds": round(time.time() - t0, 3),
    }


def analyze_image(path_or_img, lang="auto", use_llm=False, binarize="sauvola", translate=False):
    img = Image.open(path_or_img) if not isinstance(path_or_img, Image.Image) else path_or_img
    t0 = time.time()
    o = ocr_image(img, lang=lang, method=binarize)
    o["seconds"] = round(time.time() - t0, 2)
    return analyze_text(o["text"], lang=o["lang"], use_llm=use_llm, ocr=o, translate=translate)
