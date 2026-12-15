"""Run with:  python -m pytest -q   (or  python tests/test_pipeline.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ami import analyze_text  # noqa: E402
from ami.ner import extract_entities  # noqa: E402
from ami.ocr import cer, tesseract_available  # noqa: E402
from ami.script import detect_language, normalize  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_language_detection():
    assert detect_language("धर्मक्षेत्रे कुरुक्षेत्रे") == "sa"
    assert detect_language("அகர முதல எழுத்தெல்லாம்") == "ta"
    assert detect_language("hello") is None


def test_normalize_strips_zwnj_and_pipes():
    assert normalize("கோள்கள்‌") == "கோள்கள்"
    assert normalize("राम || सीता |") == "राम ॥ सीता ।"


def test_sanskrit_inflected_and_compound_entities():
    ents = {(e["text"], e["type"]) for e in extract_entities(
        "स्वस्ति श्रीमहाराजाधिराजचन्द्रगुप्तस्य राज्ये संवत् ९३ वर्षे", "sa")}
    assert ("चन्द्रगुप्त", "PERSON") in ents
    assert ("संवत् ९३", "DATE") in ents


def test_tamil_suffix_does_not_cut_letters():
    # "சேர்த்த" (joined) must not be tagged as the Chera dynasty
    assert not any(e["type"] == "DYNASTY" for e in extract_entities("சுக்கு சேர்த்த கசாயம்", "ta"))
    assert any(e["type"] == "DYNASTY" for e in extract_entities("சேரன் வந்தான்", "ta"))


def test_full_pipeline_tamil_inscription():
    r = analyze_text("இந்நிலம் இறையிலியாக தேவதானமாகக் கொடுக்கப்பட்டது.")
    assert r["lang"] == "ta"
    assert r["topic"]["label"] == "INSCRIPTION"
    assert "(வரி இல்லாத நிலம்)" in r["explanation"]["simplified"][0]
    assert r["explanation"]["summary"][0].startswith("இந்த ஆவணம்")  # explanation stays in Tamil


def test_full_pipeline_sanskrit_medicine():
    r = analyze_text("हरीतकी भेषजं श्रेष्ठम्। सा व्याधीन् हरति।")
    assert r["topic"]["label"] == "MEDICINE"
    assert any("औषधम्" in s for s in r["explanation"]["simplified"])
    assert r["explanation"]["summary"][0].startswith("अयं ग्रन्थः")


def test_cer():
    assert cer("abc", "abc") == 0
    assert abs(cer("abcd", "abxd") - 0.25) < 1e-9


def test_ocr_on_aged_sample():
    if not tesseract_available():
        return
    from ami import analyze_image
    r = analyze_image(os.path.join(ROOT, "samples", "sa_gita.png"))
    ref = normalize(open(os.path.join(ROOT, "samples", "sa_gita.txt"), encoding="utf-8").read())
    assert r["lang"] == "sa"
    assert cer(ref, r["text"]) < 0.05


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
