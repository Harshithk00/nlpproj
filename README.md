# Ancient Manuscript Intelligence System (Sanskrit / Tamil)

NLP microproject (ABL-1, S7CCSI03). Turns a manuscript image into:

1. **OCR text**: image clean-up (median filter, background flattening, Sauvola binarisation) + Tesseract LSTM `san` / `tam`, with automatic language choice
2. **Historical words and entities** (NER): persons, places, dynasties, deities, texts, dates, titles, astronomy terms, archaic words. Matching handles case endings and compounds.
3. **Topic** (text classification): Religion, Medicine, Astronomy, Literature, Inscription. Uses character 2–5-gram TF-IDF with a calibrated linear SVM.
4. **Simplified explanation in the same language**: a summary, the text with modern glosses in brackets, and a glossary

## Setup
```bash
brew install tesseract            # Ubuntu: sudo apt install tesseract-ocr
pip install -r requirements.txt
```
The Sanskrit and Tamil OCR models are in `models/tessdata/` (from tesseract-ocr/tessdata_fast).

## Run
```bash
python app.py                                   # web app at http://127.0.0.1:5050
python cli.py samples/sa_inscription.png        # image -> full analysis
python cli.py --text "இந்நிலம் இறையிலியாக தேவதானமாகக் கொடுக்கப்பட்டது."
python cli.py samples/ta_chola.png --json
python cli.py samples/sa_gita.png --english     # English translation (Gemini)
python cli.py samples/sa_gita.png --llm         # same-language paraphrase (Gemini)
```

## Evaluate / test / report
```bash
python -m pytest -q                 # unit tests
python evaluate.py                  # OCR CER, classifier CV accuracy, NER P/R/F1 -> eval/results.json
python scripts/make_samples.py      # regenerate the aged test images (needs pango-view)
python scripts/make_figures.py      # report figures -> docs/figures
python docs/build_report.py ~/Downloads/ABL-1_Report_Format.docx   # rebuild the Word report
```

## Layout
```
ami/            script.py  ocr.py  ner.py  classify.py  simplify.py  pipeline.py
ami/data/       lexicon_sa.json  lexicon_ta.json  corpus.json (80 labelled passages)
app.py cli.py evaluate.py   templates/ static/   samples/   eval/   docs/
```
