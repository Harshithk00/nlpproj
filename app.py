"""Flask web interface:  python app.py  ->  http://127.0.0.1:5050"""
import base64
import io
import os

from flask import Flask, render_template, request
from PIL import Image

from ami import analyze_image, analyze_text
from ami.ocr import tesseract_available

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024
COLORS = {"PERSON": "#e76f51", "PLACE": "#2a9d8f", "DYNASTY": "#8d5a97", "DEITY": "#e9a23b",
          "TEXT": "#457b9d", "TITLE": "#6d6875", "ERA": "#588157", "DATE": "#588157",
          "ASTRO": "#3d5a80", "ARCHAIC": "#bc4749"}
SAMPLES = sorted(f for f in os.listdir(os.path.join(app.root_path, "samples"))
                 if f.endswith(".png") and not f.endswith("_clean.png"))


def highlight(text, ents):
    out, pos = [], 0
    from markupsafe import escape
    for e in ents:
        out.append(str(escape(text[pos:e["start"]])))
        title = escape(f"{e['type']}: {e['meaning']}" + (f" → {e['modern']}" if e.get("modern") else ""))
        out.append(f'<mark style="--c:{COLORS[e["type"]]}" title="{title}">{escape(text[e["start"]:e["end"]])}'
                   f'<sub>{e["type"]}</sub></mark>')
        pos = e["end"]
    out.append(str(escape(text[pos:])))
    return "".join(out).replace("\n", "<br>")


@app.route("/", methods=["GET", "POST"])
def index():
    result = img_b64 = error = None
    form = {"lang": "auto", "text": "", "llm": False, "en": True, "sample": ""}
    if request.method == "POST":
        form = {"lang": request.form.get("lang", "auto"), "text": request.form.get("text", ""),
                "llm": bool(request.form.get("llm")), "en": bool(request.form.get("en")),
                "sample": request.form.get("sample", "")}
        try:
            f = request.files.get("image")
            sample = request.form.get("sample")
            if (f and f.filename) or sample:
                raw = f.read() if (f and f.filename) else open(os.path.join(app.root_path, "samples", os.path.basename(sample)), "rb").read()
                img = Image.open(io.BytesIO(raw))
                img_b64 = base64.b64encode(raw).decode()
                result = analyze_image(img, form["lang"], form["llm"], translate=form["en"])
            elif form["text"].strip():
                result = analyze_text(form["text"], form["lang"], form["llm"], translate=form["en"])
            else:
                error = "Upload an image, pick a sample or paste some text."
        except Exception as exc:  # show errors in the page, not a stack trace
            error = f"{type(exc).__name__}: {exc}"
    marked = highlight(result["text"], result["entities"]) if result else None
    return render_template("index.html", result=result, marked=marked, img=img_b64, error=error,
                           form=form, colors=COLORS, samples=SAMPLES, tess=tesseract_available())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5050)), debug=False)
