"""Manuscript image pre-processing + Tesseract OCR (Sanskrit 'san', Tamil 'tam')."""
import csv
import io
import os
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .script import normalize, script_ratio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESSDATA = os.environ.get("AMI_TESSDATA", os.path.join(ROOT, "models", "tessdata"))
TESS_LANG = {"sa": "san", "ta": "tam"}


def _integral(a):
    return np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))


def _box_mean(a, w):
    """Mean over a w x w window using an integral image (edge-padded)."""
    r = w // 2
    p = np.pad(a, r, mode="edge")
    s = _integral(p)
    h, wd = a.shape
    tot = s[w:w + h, w:w + wd] - s[0:h, w:w + wd] - s[w:w + h, 0:wd] + s[0:h, 0:wd]
    return tot / (w * w)


def sauvola(gray, window=31, k=0.2, R=128.0):
    """Sauvola adaptive threshold: T = m * (1 + k * (s / R - 1))."""
    g = gray.astype(np.float64)
    m = _box_mean(g, window)
    s = np.sqrt(np.maximum(_box_mean(g * g, window) - m * m, 0))
    return np.where(g > m * (1 + k * (s / R - 1)), 255, 0).astype(np.uint8)


def otsu(gray):
    hist = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    p = hist / hist.sum()
    omega, mu = np.cumsum(p), np.cumsum(p * np.arange(256))
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (mu[-1] * omega - mu) ** 2 / (omega * (1 - omega))
    t = int(np.nanargmax(between))
    return np.where(gray > t, 255, 0).astype(np.uint8)


def preprocess(img, method="sauvola"):
    """Grayscale -> upscale -> denoise -> flatten background -> binarise."""
    img = ImageOps.exif_transpose(img).convert("L")
    if img.width < 1600:
        f = 1600 / img.width
        img = img.resize((int(img.width * f), int(img.height * f)), Image.LANCZOS)
    img = img.filter(ImageFilter.MedianFilter(3))
    g = np.asarray(img, dtype=np.float64)
    # Background normalisation: divide by a heavily blurred copy to remove
    # stains, yellowing and uneven lighting typical of palm-leaf / paper folios.
    bg = np.asarray(img.filter(ImageFilter.GaussianBlur(25)), dtype=np.float64)
    flat = np.clip(g / np.maximum(bg, 1) * 255, 0, 255).astype(np.uint8)
    flat = np.asarray(ImageOps.autocontrast(Image.fromarray(flat), cutoff=1))
    if method == "none":  # baseline: grayscale + upscale only
        return img
    binary = sauvola(flat) if method == "sauvola" else otsu(flat)
    return Image.fromarray(binary)


def tesseract_available():
    return shutil.which("tesseract") is not None


def _run(img, lang, psm=6):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        img.save(f.name)
        path = f.name
    try:
        cmd = ["tesseract", path, "stdout", "-l", TESS_LANG[lang], "--psm", str(psm),
               "--tessdata-dir", TESSDATA, "-c", "tessedit_create_tsv=1"]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=True).stdout
    finally:
        os.unlink(path)
    lines, confs = {}, []
    for row in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        word = (row.get("text") or "").strip()
        if not word:
            continue
        key = (row["block_num"], row["par_num"], row["line_num"])
        lines.setdefault(key, []).append(word)
        try:
            confs.append(float(row["conf"]))
        except (TypeError, ValueError):
            pass
    text = "\n".join(" ".join(w) for _, w in sorted(lines.items(), key=lambda kv: tuple(map(int, kv[0]))))
    return normalize(text), (sum(confs) / len(confs) if confs else 0.0)


def ocr_image(img, lang="auto", method="sauvola"):
    """OCR a PIL image. lang in {'sa','ta','auto'}. Returns dict(text, lang, confidence)."""
    if not tesseract_available():
        raise RuntimeError("Tesseract is not installed (brew install tesseract / apt install tesseract-ocr)")
    clean = preprocess(img, method)
    candidates = ["sa", "ta"] if lang == "auto" else [lang]
    best = None
    for code in candidates:
        text, conf = _run(clean, code)
        score = conf * script_ratio(text, code)
        if best is None or score > best["score"]:
            best = {"text": text, "lang": code, "confidence": round(conf, 1), "score": score}
    best.pop("score")
    return best


def cer(ref, hyp):
    """Character error rate = Levenshtein(ref, hyp) / len(ref)."""
    ref, hyp = list(ref.replace(" ", "")), list(hyp.replace(" ", ""))
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i]
        for j, h in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h)))
        prev = cur
    return prev[-1] / max(len(ref), 1)
