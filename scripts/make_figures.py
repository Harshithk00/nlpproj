"""Figures for the report (docs/figures). Run after evaluate.py."""
import json
import os
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "docs", "figures")
os.makedirs(FIG, exist_ok=True)
import sys  # noqa: E402
sys.path.insert(0, ROOT)
from ami.ocr import preprocess  # noqa: E402


def architecture():
    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=200)
    ax.set_xlim(0, 110); ax.set_ylim(0, 46); ax.axis("off")
    def box(x, y, w, h, title, body, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc=color, ec="#3b2a1a", lw=1.2))
        ax.text(x + w / 2, y + h - 2.6, title, ha="center", va="top", fontsize=9.5, weight="bold")
        ax.text(x + w / 2, y + h - 7.2, body, ha="center", va="top", fontsize=7.4, linespacing=1.45)
    def arrow(x1, y1, x2, y2):
        ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", lw=1.4, color="#3b2a1a"))
    c1, c2, c3 = "#f3e3c3", "#d9ead3", "#dbe6f4"
    box(1, 26, 16, 17, "Input", "Manuscript image\n(palm-leaf / paper /\ninscription photo)\nor typed text", c1)
    box(21, 26, 19, 17, "Pre-processing", "Grayscale, upscale\nMedian denoise\nBackground flattening\nSauvola binarisation", c1)
    box(44, 26, 18, 17, "OCR", "Tesseract LSTM\n'san' + 'tam' models\nAuto language pick\n(confidence × script ratio)", c1)
    box(66, 26, 19, 17, "Normalisation", "Unicode NFC\nstrip ZWJ / ZWNJ\nDanda repair (| to danda)\nsentence split", c1)
    box(89, 26, 20, 17, "Script / Language ID", "Devanagari → Sanskrit\nTamil block → Tamil", c1)
    box(6, 2, 30, 18, "Named-Entity Recognition", "Gazetteer of 200+ historical terms\nMorphology-aware matching\n(case endings, compounds)\nTypes: PERSON PLACE DYNASTY DEITY\nTEXT DATE TITLE ASTRO ARCHAIC", c2)
    box(40, 2, 30, 18, "Topic Classification", "Char 2–5-gram TF-IDF\nCalibrated Linear SVM\n5 classes: Religion, Medicine,\nAstronomy, Literature, Inscription", c2)
    box(74, 2, 35, 18, "Same-language Simplification", "Archaic word → modern word (bracketed)\nTemplate summary in Sanskrit / Tamil\nGlossary of difficult words\n(optional local LLM paraphrase)", c3)
    arrow(17.5, 34.5, 20.5, 34.5); arrow(40.5, 34.5, 43.5, 34.5); arrow(62.5, 34.5, 65.5, 34.5); arrow(85.5, 34.5, 88.5, 34.5)
    arrow(99, 25.5, 21, 20.5); arrow(99, 25.5, 55, 20.5)
    arrow(36.5, 11, 39.5, 11); arrow(70.5, 11, 73.5, 11)
    ax.text(55, 0.2, "Output: web page / CLI / JSON  —  text, highlighted entities, topic with probabilities, simplified explanation",
            ha="center", fontsize=7.6, style="italic")
    fig.savefig(os.path.join(FIG, "architecture.png"), bbox_inches="tight")


def preprocessing():
    src = Image.open(os.path.join(ROOT, "samples", "ta_chola.png"))
    stages = [("(a) Aged manuscript image", src),
              ("(b) Otsu (global threshold)", preprocess(src, "otsu")),
              ("(c) Proposed: flatten + Sauvola", preprocess(src, "sauvola"))]
    fig, axes = plt.subplots(3, 1, figsize=(8, 6), dpi=200)
    for ax, (t, im) in zip(axes, stages):
        ax.imshow(im if im.mode == "RGB" else im, cmap="gray"); ax.set_title(t, fontsize=9); ax.axis("off")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "preprocessing.png"), bbox_inches="tight")


def results():
    r = json.load(open(os.path.join(ROOT, "eval", "results.json"), encoding="utf-8"))
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.6), dpi=200)
    m = r["ocr"]["mean_cer_aged"]
    names = ["No binarisation", "Otsu", "Flatten + Sauvola"]
    vals = [m["none"] * 100, m["otsu"] * 100, m["sauvola"] * 100]
    bars = a.bar(names, vals, color=["#c9b48f", "#a9825a", "#6b3f1d"])
    a.bar_label(bars, fmt="%.1f%%", fontsize=8); a.set_ylabel("Character error rate (%)")
    a.set_title("OCR on aged images (lower is better)", fontsize=10)
    c = r["classifier"]
    x = np.arange(2); w = 0.36
    b1 = b.bar(x - w / 2, [c["sa"]["word_tfidf_nb_baseline_accuracy"] * 100, c["ta"]["word_tfidf_nb_baseline_accuracy"] * 100], w, label="Word TF-IDF + Naive Bayes", color="#c9b48f")
    b2 = b.bar(x + w / 2, [c["sa"]["char_ngram_svm_accuracy"] * 100, c["ta"]["char_ngram_svm_accuracy"] * 100], w, label="Char n-gram + SVM (ours)", color="#6b3f1d")
    b.bar_label(b1, fmt="%.0f%%", fontsize=8); b.bar_label(b2, fmt="%.0f%%", fontsize=8)
    b.set_xticks(x, ["Sanskrit", "Tamil"]); b.set_ylim(0, 100); b.set_ylabel("4-fold CV accuracy (%)")
    b.set_title("Topic classification", fontsize=10); b.legend(fontsize=7.5, loc="upper left")
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False); ax.tick_params(labelsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "results.png"), bbox_inches="tight")


def ui_screenshot():
    """Render one result page to static HTML and screenshot it with headless Chrome."""
    from app import app
    with app.test_client() as cl:
        html = cl.post("/", data={"sample": "ta_chola.png", "lang": "auto"}).get_data(as_text=True)
    css = open(os.path.join(ROOT, "static", "style.css")).read()
    html = html.replace('<link rel="stylesheet" href="/static/style.css">', f"<style>{css}</style>")
    page = os.path.join(FIG, "_ui.html")
    open(page, "w", encoding="utf-8").write(html)
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome):
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--window-size=1200,1150", f"--screenshot={os.path.join(FIG, 'ui.png')}",
                        "file://" + page], capture_output=True, timeout=60)
    os.remove(page)


if __name__ == "__main__":
    architecture(); preprocessing(); results(); ui_screenshot()
    print(sorted(os.listdir(FIG)))
