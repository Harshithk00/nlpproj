"""Render synthetic 'aged manuscript' images (Sanskrit + Tamil) for testing OCR.

Text is shaped with Pango (correct conjuncts / vowel signs), then aged with
Pillow: yellowed palm-leaf colour, paper grain, ink fading, stains, blur and a
small skew. Ground truth is written next to each image as .txt.
Usage:  python scripts/make_samples.py
"""
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "samples")

SAMPLES = {
    "sa_gita": ("sa", "धर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः।\nमामकाः पाण्डवाश्चैव किमकुर्वत सञ्जय॥"),
    "sa_ayurveda": ("sa", "हरीतकी भेषजं श्रेष्ठम्। सा व्याधीन् हरति।\nसुश्रुतः शल्यतन्त्रस्य आचार्यः।"),
    "sa_inscription": ("sa", "स्वस्ति श्रीमहाराजाधिराजचन्द्रगुप्तस्य राज्ये\nसंवत् ९३ वर्षे अयं ग्रामः ब्राह्मणेभ्यः दत्तः।"),
    "sa_jyotisha": ("sa", "चन्द्रग्रहणं पूर्णिमायां भवति\nसूर्यग्रहणं च अमावास्यायाम्।"),
    "ta_kural": ("ta", "அகர முதல எழுத்தெல்லாம்\nஆதி பகவன் முதற்றே உலகு."),
    "ta_chola": ("ta", "இவ்வூர்ச் சபையார் இக்கோயிலுக்கு\nநந்தா விளக்கு எரிக்க தொண்ணூறு ஆடு கொடுத்தார்கள்."),
    "ta_siddha": ("ta", "சுக்கு மிளகு திப்பிலி சேர்த்த கசாயம்\nசளிப் பிணியைப் போக்கும்."),
    "ta_astro": ("ta", "ஞாயிறு திங்கள் செவ்வாய் புதன்\nவியாழன் வெள்ளி சனி என்பன கோள்கள்."),
}
FONTS = {"sa": "Devanagari Sangam MN 30", "ta": "Tamil Sangam MN 28"}


def render(text, font, path):
    subprocess.run(["pango-view", "--no-display", f"--font={font}", "--margin=40",
                    "--background=white", "--foreground=black", "-q",
                    f"--text={text}", f"--output={path}"], check=True)


def age(img, seed):
    rng = np.random.default_rng(seed)
    g = np.asarray(img.convert("L"), dtype=np.float64) / 255.0
    h, w = g.shape
    ink = 1 - g
    ink *= rng.uniform(0.75, 0.95, size=ink.shape) * 0.9  # faded, uneven ink
    # low-frequency stains
    stain = Image.fromarray((rng.random((h // 40 + 2, w // 40 + 2)) * 255).astype(np.uint8))
    stain = np.asarray(stain.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(20))) / 255.0
    paper = np.stack([0.93, 0.84, 0.62])[None, None, :] * (0.82 + 0.18 * stain[..., None])
    paper += rng.normal(0, 0.025, size=(h, w, 1))  # grain
    inkc = np.array([0.20, 0.12, 0.06])
    rgb = paper * (1 - ink[..., None]) + inkc * ink[..., None]
    out = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    out = out.filter(ImageFilter.GaussianBlur(0.7))
    return out.rotate(random.Random(seed).uniform(-1.5, 1.5), expand=True, fillcolor=(205, 180, 130))


def main():
    os.makedirs(OUT, exist_ok=True)
    for i, (name, (lang, text)) in enumerate(SAMPLES.items()):
        clean = os.path.join(OUT, f"{name}_clean.png")
        render(text, FONTS[lang], clean)
        age(Image.open(clean), seed=i).save(os.path.join(OUT, f"{name}.png"))
        with open(os.path.join(OUT, f"{name}.txt"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("wrote", name, file=sys.stderr)


if __name__ == "__main__":
    main()
