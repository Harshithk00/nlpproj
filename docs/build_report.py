"""Fill the ABL-1 report template with this project's report.

  python docs/build_report.py ~/Downloads/ABL-1_Report_Format.docx docs/ABL-1_Report_Ancient_Manuscript_Intelligence.docx

Keeps the template's cover page, page border and table of contents; replaces the
title, fills every TOC section (plus Implementation & Results, Conclusion and
References), adds figures and page numbers. Numbers are read from eval/results.json.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "docs", "figures")
R = json.load(open(os.path.join(ROOT, "eval", "results.json"), encoding="utf-8"))
TEXT_W = 9026  # A4 width minus 1" margins, in dxa

TITLE = "Ancient Manuscript Intelligence System for Sanskrit and Tamil"
COVER_TITLE = "Ancient Manuscript Intelligence System"  # one line, so the cover stays on one page
FONT = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Nirmala UI"/>'


# ---------------------------------------------------------------- XML helpers
def runs(text, size=24, bold=False, italic=False, color=None):
    """Text with **bold** spans -> <w:r> elements."""
    out = []
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        b = bold or (i % 2 == 1)
        rpr = FONT + ("<w:b/><w:bCs/>" if b else "") + ("<w:i/>" if italic else "") + \
            (f'<w:color w:val="{color}"/>' if color else "") + f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        out.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def para(text="", size=24, bold=False, italic=False, align="both", before=0, after=120, line=360,
         ind=None, keep_next=False, page_break=False, numbered=None, color=None):
    ppr = ""
    if keep_next:
        ppr += "<w:keepNext/>"
    if page_break:
        ppr += "<w:pageBreakBefore/>"
    if numbered:
        ppr += f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{numbered}"/></w:numPr>'
    ppr += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>'
    if ind:
        ppr += ind
    ppr += f'<w:jc w:val="{align}"/>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs(text, size, bold, italic, color)}</w:p>"


def h1(text):
    return para(text.upper(), size=32, bold=True, align="center", before=0, after=240, keep_next=True, page_break=True)


def h2(text):
    return para(text, size=26, bold=True, align="left", before=200, after=100, keep_next=True)


def body(text):
    return para(text)


def bullet(text):
    return para(text, numbered=BULLET_ID, after=60, ind='<w:ind w:left="720" w:hanging="360"/>')


def numbered(text, num_id):
    return para(text, numbered=num_id, after=60, ind='<w:ind w:left="720" w:hanging="360"/>')


def caption(text):
    return para(text, size=20, italic=True, align="center", before=60, after=240)


def table(headers, rows, widths, size=18, header_fill="D9C7A7"):
    assert sum(widths) == TEXT_W, sum(widths)
    border = '<w:tblBorders>' + "".join(
        f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="7F6A4F"/>'
        for s in ["top", "left", "bottom", "right", "insideH", "insideV"]) + '</w:tblBorders>'
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)

    def cell(t, w, head=False):
        shade = f'<w:shd w:val="clear" w:color="auto" w:fill="{header_fill}"/>' if head else ""
        ps = "".join(para(line, size=size, bold=head, align="left", after=0, line=260)
                     for line in str(t).split("\n"))
        return (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shade}'
                f'<w:tcMar><w:top w:w="40" w:type="dxa"/><w:left w:w="80" w:type="dxa"/>'
                f'<w:bottom w:w="40" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tcMar></w:tcPr>{ps}</w:tc>')
    trs = ['<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' + "".join(cell(h, w, True) for h, w in zip(headers, widths)) + "</w:tr>"]
    for r in rows:
        trs.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(cell(c, w) for c, w in zip(r, widths)) + "</w:tr>")
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{TEXT_W}" w:type="dxa"/><w:jc w:val="center"/>{border}'
            f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>'
            + para("", after=60))


IMAGES = []  # (rid, filename)


def image(path, width_in=6.2):
    idx = len(IMAGES) + 1
    rid, name = f"rIdFig{idx}", f"fig{idx}.png"
    IMAGES.append((rid, name, path))
    w, h = Image.open(path).size
    cx = int(width_in * 914400)
    cy = int(cx * h / w)
    max_cy = int(8.3 * 914400)
    if cy > max_cy:
        cx, cy = int(cx * max_cy / cy), max_cy
    return (f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="0"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{100 + idx}" name="Figure {idx}"/>'
            f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{100 + idx}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            f'</wp:inline></w:drawing></w:r></w:p>')


BULLET_ID, NUM_IDS = 901, [902, 903, 904, 905]


def numbering_xml_additions():
    absn = (f'<w:abstractNum w:abstractNumId="{BULLET_ID}"><w:multiLevelType w:val="singleLevel"/>'
            '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/>'
            '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
            '<w:rPr><w:rFonts w:ascii="Symbol" w:hAnsi="Symbol" w:hint="default"/></w:rPr></w:lvl></w:abstractNum>')
    for n in NUM_IDS:
        absn += (f'<w:abstractNum w:abstractNumId="{n}"><w:multiLevelType w:val="singleLevel"/>'
                 '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/>'
                 '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
                 '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/></w:rPr></w:lvl></w:abstractNum>')
    nums = "".join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="{n}"/></w:num>' for n in [BULLET_ID] + NUM_IDS)
    return absn, nums


# ---------------------------------------------------------------- content
def pct(x):
    return f"{x * 100:.1f}%"


def content():
    c, ocr, ner = R["classifier"], R["ocr"], R["ner"]
    X = []

    # ---------------- Abstract
    X.append(h1("Abstract"))
    X.append(body(
        "Thousands of Sanskrit and Tamil manuscripts on palm leaf, paper and stone are preserved in Indian libraries, "
        "temples and archives, but most of them exist only as images that cannot be searched, indexed or easily read by a "
        "modern reader. This project builds an Ancient Manuscript Intelligence System that turns a photograph of such a "
        "manuscript into structured, understandable knowledge in the same language. The image is first cleaned with "
        "background flattening and Sauvola adaptive binarisation, and the text is then extracted with Tesseract's LSTM "
        "OCR engine using the Sanskrit and Tamil models, with the language chosen automatically from OCR confidence and "
        "script statistics. A morphology-aware, gazetteer-based Named Entity Recognition module identifies historical "
        "persons, places, dynasties, deities, texts, dates and archaic words even when they carry case endings or sit "
        "inside long compounds. A character n-gram TF-IDF representation with a calibrated linear SVM classifies each "
        "document into five topics: religion and philosophy, medicine, astronomy, literature and ethics, and inscriptions "
        "or royal grants. Finally, a simplification module writes an explanation in the same language (Sanskrit or Tamil), "
        "glossing each archaic word with its modern equivalent and summarising the entities and topic. Unlike existing "
        "tools that handle only one of these tasks, or translate the text into English, the proposed system joins OCR, NER, "
        "classification and same-language simplification in one lightweight pipeline that runs offline on a laptop. On "
        f"aged test images the pipeline reaches a character error rate of {pct(ocr['mean_cer_aged']['sauvola'])}, an NER "
        f"F1-score of {ner['all']['f1']:.2f} and topic accuracies of {pct(c['sa']['char_ngram_svm_accuracy'])} (Sanskrit) "
        f"and {pct(c['ta']['char_ngram_svm_accuracy'])} (Tamil) under cross-validation."))
    X.append(para("**Keywords:** Sanskrit, Tamil, manuscript OCR, named entity recognition, text classification, "
                  "text simplification, low-resource NLP, digital heritage.", after=120))

    # ---------------- Literature Survey
    X.append(h1("Literature Survey"))
    X.append(body(
        "The survey below covers the four building blocks of the system: document image binarisation and OCR for Indic "
        "scripts, computational processing of Sanskrit and Tamil, named entity recognition and text classification for "
        "Indian languages, and text simplification. Table 1 summarises each work, the method it uses and the gap that "
        "this project addresses."))
    lit = [
        ("1", "R. Smith (2007)", "An Overview of the Tesseract OCR Engine, ICDAR",
         "Describes Tesseract's architecture: adaptive thresholding, connected-component and line finding, two-pass word recognition with a static and an adaptive classifier.",
         "Designed for printed Latin text; accuracy on degraded or historical Indic documents depends heavily on the input image quality."),
        ("2", "J. Sauvola, M. Pietikäinen (2000)", "Adaptive Document Image Binarization, Pattern Recognition",
         "Local threshold from the mean and standard deviation of a sliding window, T = m(1 + k(s/R − 1)).",
         "Only binarises; it does not recognise text. Window size and k must be tuned for each document type."),
        ("3", "N. Otsu (1979)", "A Threshold Selection Method from Gray-Level Histograms, IEEE Trans. SMC",
         "Chooses a single global threshold that maximises the between-class variance of the histogram.",
         "One threshold for the whole page fails on stains, uneven lighting and yellowed palm leaves."),
        ("4", "K. G. Aparna, A. G. Ramakrishnan (2002)", "A Complete Tamil Optical Character Recognition System, DAS (LNCS 2423)",
         "Segmentation of Tamil printed text into symbols and classification of the symbols with features and a nearest-neighbour style classifier.",
         "Printed modern Tamil only; no handling of old orthography, palm-leaf noise or post-OCR language analysis."),
        ("5", "N. Sankaran, C. V. Jawahar (2012)", "Recognition of Printed Devanagari Text Using BLSTM Neural Network, ICPR",
         "Segmentation-free recognition of whole Devanagari words with a bidirectional LSTM and CTC-style decoding.",
         "Shows the value of sequence models for conjunct-heavy scripts, but stops at text; no understanding of content."),
        ("6", "M. W. A. Kesiman et al. (2018)", "Benchmarking of Document Image Analysis Tasks for Palm Leaf Manuscripts from Southeast Asia, Journal of Imaging",
         "Public palm-leaf datasets and baselines for binarisation, isolated glyph recognition and word transliteration (Balinese, Khmer, Sundanese).",
         "Southeast Asian scripts; the tasks end at recognition and do not include NER, classification or explanation."),
        ("7", "G. Huet (2009)", "Formal Structure of Sanskrit Text: Requirements Analysis for a Mechanical Sanskrit Processor, Sanskrit Computational Linguistics (LNCS 5402)",
         "Finite-state models of Sanskrit morphology and sandhi used in the Sanskrit Heritage segmenter.",
         "Needs clean, correctly encoded input; does not deal with OCR errors, and covers Sanskrit only."),
        ("8", "P. Goyal, G. Huet, A. Kulkarni, P. Scharf, R. Bunker (2012)", "A Distributed Platform for Sanskrit Processing, COLING",
         "Connects segmenters, morphological analysers and parsers from several groups through web services.",
         "Rich linguistic tools but no image input, no topic classification and no simplified explanation for lay readers."),
        ("9", "O. Hellwig, S. Nehrdich (2018)", "Sanskrit Word Segmentation Using Character-level Recurrent and Convolutional Neural Networks, EMNLP",
         "Character-level RNN/CNN models trained on the Digital Corpus of Sanskrit to split sandhi and compounds.",
         "Requires a large annotated corpus and GPU training; supports the idea that character-level features suit Sanskrit."),
        ("10", "A. Krishna et al. (2018)", "Free as in Free Word Order: An Energy Based Model for Word Segmentation and Morphological Tagging in Sanskrit, EMNLP",
         "Graph-based energy model that jointly segments words and assigns morphological tags.",
         "Computationally heavy and Sanskrit-specific; no entity or topic layer."),
        ("11", "D. Kakwani et al. (2020)", "IndicNLPSuite: Monolingual Corpora, Evaluation Benchmarks and Pre-trained Multilingual Language Models for Indian Languages, Findings of EMNLP",
         "Large modern-language corpora, IndicBERT and benchmarks (including news-genre classification) for 11 Indian languages.",
         "Modern web text; Sanskrit is not among the covered languages and classical Tamil vocabulary is rare in the data."),
        ("12", "S. Khanuja et al. (2021)", "MuRIL: Multilingual Representations for Indian Languages, arXiv:2103.10730",
         "BERT-style model pre-trained on 17 Indian languages and their transliterations; strong NER and classification results.",
         "Large model (needs GPU for fine-tuning); trained on modern text, so archaic words and historical entities are weakly represented."),
        ("13", "A. Mhaske et al. (2023)", "Naamapadam: A Large-Scale Named Entity Annotated Data for Indic Languages, ACL",
         "Builds NER training data for 11 Indian languages by projecting entities across parallel corpora; trains IndicNER.",
         "Only PERSON / LOCATION / ORGANISATION in modern text; no DYNASTY, DEITY, TEXT or ERA types and no Sanskrit."),
        ("14", "S. Nisioi, S. Štajner, S. P. Ponzetto, L. P. Dinu (2017)", "Exploring Neural Text Simplification Models, ACL",
         "Sequence-to-sequence neural models trained on aligned English–Simple English Wikipedia sentences.",
         "Requires large parallel simplification data, which does not exist for Sanskrit or classical Tamil."),
        ("15", "F. Sebastiani (2002)", "Machine Learning in Automated Text Categorization, ACM Computing Surveys",
         "Survey of document representation (bag of words, n-grams, TF-IDF) and classifiers (Naive Bayes, SVM, k-NN) for text categorisation.",
         "General framework; linear SVMs with TF-IDF features are shown to be strong, which motivates our classifier choice."),
    ]
    X.append(caption("Table 1: Summary of the literature survey"))
    X.append(table(["#", "Author(s), Year", "Title and Venue", "Method / Contribution", "Limitation w.r.t. this project"],
                   lit, [400, 1500, 2300, 2426, 2400]))
    X.append(body(
        "Taken together, these works show that each step needed for manuscript understanding has been studied, but "
        "separately. OCR work stops at text output, Sanskrit tools assume clean input and target linguists, modern Indic "
        "language models do not cover Sanskrit or historical vocabulary, and simplification research depends on parallel "
        "corpora that do not exist for these languages."))

    # ---------------- Limitations
    X.append(h1("Limitations of the Existing Works"))
    for t in [
        "**Isolated tasks:** OCR systems [1], [4], [5] produce raw text only; Sanskrit platforms [7], [8] analyse grammar only. A user must chain several tools by hand to go from an image to its meaning.",
        "**Poor handling of degraded images:** Global thresholding [3] and default OCR pre-processing break down on stained, yellowed or unevenly lit palm-leaf and paper folios, so recognition errors flow into every later step.",
        "**Modern-language bias:** Multilingual models and NER datasets [11]–[13] are trained on news and web text. Historical entity types such as dynasties, deities, scriptures and regnal-year dates are not represented, and Sanskrit is largely missing.",
        "**Morphology is ignored by simple lookups:** Sanskrit and Tamil attach case endings and join words into long compounds (for example महाराजाधिराजचन्द्रगुप्तस्य or இராசராசதேவர்க்கு), so exact-match dictionaries miss most mentions, while full morphological analysers [7], [10] are heavy and need clean input.",
        "**Large data and hardware needs:** Neural segmentation, NER and simplification models [9], [12], [14] require large annotated corpora and GPUs, which are not available for most manuscript collections or for a student-scale deployment.",
        "**Explanations leave the source language:** Where explanations exist, they are usually translations into English. Readers who know modern Tamil or basic Sanskrit, but not the archaic forms, get no help in their own language.",
        "**No topic organisation:** Digitised archives are rarely categorised by subject (medicine, astronomy, grants, etc.), which makes it hard for researchers to find relevant manuscripts.",
    ]:
        X.append(bullet(t))

    # ---------------- Novelty
    X.append(h1("Novelty of the Proposed Work"))
    for t in [
        "**One end-to-end pipeline** that goes from a manuscript image to OCR text, highlighted historical entities, a topic label with probabilities, and a simplified explanation, available as a web app, a command-line tool and JSON output.",
        "**Same-language simplification:** The explanation is generated in Sanskrit for Sanskrit input and in Tamil for Tamil input. Archaic words keep their original form and receive a bracketed modern equivalent, so scholars still see the source reading while general readers can follow the meaning.",
        "**Morphology-aware historical NER without training data:** A gazetteer of historical terms is matched with script-aware rules that allow inflectional suffixes, find names inside compounds and never split an akshara, plus a rule for era-plus-number dates. It covers types that modern Indic NER does not: DYNASTY, DEITY, TEXT, ERA/DATE, TITLE, ASTRO and ARCHAIC.",
        "**Script-agnostic topic classifier for tiny corpora:** Character 2–5-gram TF-IDF features need no tokenizer, survive OCR noise and sandhi, and with a calibrated linear SVM outperform a word-level Naive Bayes baseline by a wide margin on both languages.",
        "**Degradation-aware pre-processing with automatic language choice:** Background flattening followed by Sauvola binarisation, and selection between the Sanskrit and Tamil OCR models by confidence multiplied by script ratio.",
        "**Lightweight and offline:** Runs on a normal laptop with free, open-source tools only; an optional local LLM can add a fluent paraphrase without sending any manuscript data to the cloud.",
    ]:
        X.append(bullet(t))

    # ---------------- Problem statement
    X.append(h1("Problem Statement"))
    X.append(body(
        "To design and implement a system that accepts an image (or text) of an ancient Sanskrit or Tamil manuscript and "
        "automatically (i) extracts its text through OCR despite physical degradation, (ii) identifies historical named "
        "entities and archaic words even when they are inflected or embedded in compounds, (iii) categorises the document "
        "by topic, and (iv) produces a simplified explanation of the content in the same language, so that the manuscript "
        "becomes searchable, organised and understandable to modern readers without requiring expert knowledge of "
        "classical grammar."))
    X.append(h2("Scope"))
    X.append(body(
        "Input: photographs or scans of printed or neatly written manuscript text in Devanagari (Sanskrit) or Tamil script, "
        "or the same text typed in Unicode. Output: Unicode text, entity list with types and same-language meanings, topic "
        "among five classes, and a simplified explanation. Highly cursive handwriting, Grantha and Vatteluttu scripts and "
        "full machine translation are outside the present scope."))

    # ---------------- Objectives
    X.append(h1("Objectives"))
    for t in [
        "To pre-process degraded manuscript images (noise, stains, uneven illumination, skew) so that OCR accuracy improves over unprocessed images.",
        "To extract Sanskrit and Tamil text with OCR and detect the language automatically.",
        "To identify historical words and phrases—persons, places, dynasties, deities, texts, dates, titles, astronomical terms and archaic words—using a morphology-aware NER method.",
        "To classify documents into topics (religion and philosophy, medicine, astronomy, literature and ethics, inscriptions and royal grants) using text classification.",
        "To generate simplified explanations in the same language as the manuscript, including a glossary of difficult words.",
        "To provide an easy interface (web application and command line) and to evaluate each module with standard metrics: character error rate, precision / recall / F1 and cross-validated accuracy.",
    ]:
        X.append(numbered(t, NUM_IDS[0]))

    # ---------------- Proposed design
    X.append(h1("Proposed Design"))
    X.append(body(
        "Figure 1 shows the architecture. The system is a pipeline of six modules; each module is a separate Python file "
        "in the ami package, so it can be tested and improved independently."))
    X.append(image(os.path.join(FIG, "architecture.png")))
    X.append(caption("Figure 1: Architecture of the Ancient Manuscript Intelligence System"))

    X.append(h2("1. Image pre-processing (ami/ocr.py)"))
    X.append(body(
        "The image is converted to grayscale and upscaled to at least 1600 px width, since Tesseract performs best when "
        "letters are around 30 px high. A 3×3 median filter removes salt-and-pepper noise. To remove stains and the "
        "yellow gradient of old palm leaves, the image is divided by a heavily blurred copy of itself (Gaussian σ = 25), "
        "which flattens the background while keeping strokes. Finally Sauvola's adaptive threshold [2] is applied over a "
        "31×31 window: T(x, y) = m(x, y) · [1 + k (s(x, y) / R − 1)], with k = 0.2 and R = 128, where m and s are the local "
        "mean and standard deviation computed efficiently with integral images. Figure 2 compares this with Otsu's global "
        "threshold [3]."))
    X.append(image(os.path.join(FIG, "preprocessing.png"), width_in=5.2))
    X.append(caption("Figure 2: Pre-processing of an aged Tamil inscription image"))

    X.append(h2("2. OCR and language identification"))
    X.append(body(
        "The binarised image is passed to Tesseract 5 (LSTM engine) with the 'san' and 'tam' trained models in page "
        "segmentation mode 6 (a uniform block of text). Tesseract's TSV output gives word-level confidences. When the "
        "language is set to automatic, both models are run and the result with the highest score = mean confidence × "
        "fraction of characters in the expected Unicode block is kept (Devanagari U+0900–097F, Tamil U+0B80–0BFF)."))
    X.append(h2("3. Text normalisation"))
    X.append(body(
        "The OCR text is converted to Unicode NFC, zero-width joiners / non-joiners and soft hyphens are removed (the Tamil "
        "model emits a ZWNJ after every pulli), ASCII bars are converted to the danda (।) and double danda (॥), and the "
        "text is split into sentences at dandas and full stops."))
    X.append(h2("4. Named Entity Recognition (ami/ner.py)"))
    X.append(body(
        "A hand-built gazetteer of over 200 historical terms (persons, places, dynasties, deities, texts, eras, titles, "
        "astronomical terms and archaic words), each with a meaning written in the same language and, for archaic words, a "
        "modern equivalent, is matched against every token with three rules chosen by the length of the dictionary form:"))
    for t in [
        "Short forms (≤ 3 Unicode code points) must cover the token, allowing at most two extra code points (e.g. शिव → शिवाय).",
        "Medium forms (4 code points) may be a prefix of the token followed by an inflectional suffix of up to 6 (Sanskrit) or 8 (Tamil) code points.",
        "Long forms (≥ 5 code points) may appear anywhere inside a token, which finds names inside compounds (चन्द्रगुप्त in महाराजाधिराजचन्द्रगुप्तस्य, இராசராச in இராசராசதேவர்க்கு).",
        "A match must not cut a letter in half: it may not be followed by a virama (both scripts) or by any vowel sign (Tamil). This stops சேர (Chera dynasty) from matching சேர்த்த (‘mixed’).",
        "Multi-word entries (இளங்கோ அடிகள், நந்தா விளக்கு) are matched on the raw text; an era word followed by a number or Tamil ordinal (संवत् ९३, யாண்டு இருபத்தொன்பதாவது) becomes a DATE.",
        "Overlapping candidates are resolved longest-first, so समुद्रगुप्त (person) wins over गुप्त (dynasty).",
    ]:
        X.append(bullet(t))
    X.append(h2("5. Topic classification (ami/classify.py)"))
    X.append(body(
        "Each document is represented by TF-IDF weights of character n-grams of length 2 to 5 taken inside word boundaries "
        "(sublinear term frequency). Character n-grams capture stems and endings without a tokenizer or morphological "
        "analyser and are robust to OCR mistakes. A linear SVM with balanced class weights is wrapped in Platt-style "
        "calibration (3-fold) so that it outputs class probabilities, which are shown to the user. A separate model is "
        "trained for each language on a corpus of 80 labelled passages (8 per class per language) drawn from classical "
        "sources such as the Bhagavad Gita, Rigveda, Sushruta Samhita, Hitopadesha, Thirukkural, Purananuru and Chola "
        "inscription formulas, together with short sentences written in the same style."))
    X.append(h2("6. Same-language simplification (ami/simplify.py)"))
    X.append(body(
        "The simplifier produces three parts, all in the language of the manuscript: (a) a summary built from templates, "
        "e.g. अयं ग्रन्थः «आयुर्वेदः» इति विषये अस्ति। for Sanskrit and இந்த ஆவணம் «சித்த மருத்துவம்» பற்றியது. "
        "for Tamil, followed by the persons, places, dynasties, deities, texts and dates found; (b) the simplified text, in "
        "which every archaic word is followed by its modern equivalent in brackets, e.g. இறையிலியாக (வரி இல்லாத நிலம்), "
        "भेषजं (औषधम्); and (c) a glossary of difficult words with their meanings. Optionally, the text can also be sent to "
        "a local, free LLM through Ollama for a fluent paraphrase; this is off by default and nothing leaves the machine."))
    X.append(h2("Technology stack"))
    X.append(table(["Layer", "Tools"], [
        ("Language", "Python 3"),
        ("Image processing", "Pillow, NumPy (median filter, background flattening, Sauvola / Otsu implemented from the formulas)"),
        ("OCR", "Tesseract 5 LSTM with tessdata_fast 'san' and 'tam' models"),
        ("Machine learning", "scikit-learn (TfidfVectorizer, LinearSVC, CalibratedClassifierCV, StratifiedKFold)"),
        ("Interface", "Flask web application, command-line tool, JSON output"),
        ("Evaluation & figures", "evaluate.py, pytest unit tests, Matplotlib; test images rendered with Pango and artificially aged"),
    ], [2200, 6826], size=20))

    # ---------------- Implementation and results
    X.append(h1("Implementation and Results"))
    X.append(h2("Test data"))
    X.append(body(
        "Eight test manuscripts (four Sanskrit, four Tamil: Gita, Ayurveda, Gupta-style grant, Jyotisha, Thirukkural, Chola "
        "inscription, Siddha medicine, astronomy) were rendered with correct script shaping and then aged with a yellow "
        "palm-leaf colour, paper grain, faded ink, stains, blur and a random skew of up to ±1.5°. Each image has a ground "
        "truth text file. For NER, 15 new sentences that are not in the training corpus (7 Sanskrit, 8 Tamil) were "
        "annotated by hand with 39 entities."))
    X.append(h2("OCR results"))
    rows = []
    for r in ocr["rows"]:
        if r["image"] == "aged":
            rows.append((r["sample"], pct(r["none"]), pct(r["otsu"]), pct(r["sauvola"])))
    m = ocr["mean_cer_aged"]
    rows.append(("**Mean**", f"**{pct(m['none'])}**", f"**{pct(m['otsu'])}**", f"**{pct(m['sauvola'])}**"))
    X.append(caption("Table 2: Character error rate (CER) on aged images – lower is better"))
    X.append(table(["Sample", "No binarisation", "Otsu", "Flatten + Sauvola (proposed)"], rows,
                   [2600, 2000, 2000, 2426], size=20))
    X.append(body(
        f"The proposed pre-processing reduces the mean CER from {pct(m['none'])} to {pct(m['sauvola'])}. Automatic "
        f"language identification chose the correct OCR model for {pct(ocr['lang_id_accuracy'])} of the images."))
    X.append(h2("Topic classification results"))
    X.append(caption("Table 3: 4-fold stratified cross-validation accuracy (40 passages per language)"))
    X.append(table(["Language", "Word TF-IDF + Naive Bayes (baseline)", "Char n-gram TF-IDF + SVM (proposed)", "Macro F1 (proposed)"], [
        ("Sanskrit", pct(c["sa"]["word_tfidf_nb_baseline_accuracy"]), pct(c["sa"]["char_ngram_svm_accuracy"]), f"{c['sa']['macro_f1']:.2f}"),
        ("Tamil", pct(c["ta"]["word_tfidf_nb_baseline_accuracy"]), pct(c["ta"]["char_ngram_svm_accuracy"]), f"{c['ta']['macro_f1']:.2f}"),
    ], [1800, 2600, 2600, 2026], size=20))
    best = {l: max(c[l]["per_class_f1"], key=c[l]["per_class_f1"].get) for l in ["sa", "ta"]}
    X.append(body(
        "Character n-grams beat the word-level baseline on both languages because the same stem appears with many "
        "different endings, so word features rarely repeat in a small corpus. The strongest classes are "
        f"{best['sa'].title()} (Sanskrit) and {best['ta'].title()} (Tamil), which use distinctive vocabulary; the "
        "Literature and Religion classes overlap most, since classical poetry often praises deities. With only 8 examples "
        "per class these figures are a first estimate, and they will improve as more labelled manuscripts are added."))
    X.append(h2("NER results"))
    X.append(caption("Table 4: NER on 15 unseen, hand-annotated sentences (entity types PERSON, PLACE, DYNASTY, DEITY, TEXT, DATE)"))
    X.append(table(["Language", "Precision", "Recall", "F1-score", "TP / FP / FN"], [
        (n, f"{ner[k]['precision']:.2f}", f"{ner[k]['recall']:.2f}", f"{ner[k]['f1']:.2f}", f"{ner[k]['tp']} / {ner[k]['fp']} / {ner[k]['fn']}")
        for k, n in [("sa", "Sanskrit"), ("ta", "Tamil"), ("all", "Overall")]], [2000, 1600, 1600, 1600, 2226], size=20))
    X.append(body(
        "Precision is perfect because every prediction comes from a curated dictionary entry with script-aware boundary "
        "checks. The misses are entities that are not in the gazetteer (वैकुण्ठ, அதியமான், கொற்கை) or whose inflection "
        "changes the stem (लक्ष्मी → लक्ष्म्या, उज्जयिनी → उज्जयिन्यां). Adding more forms, or a light stemmer, raises recall."))
    X.append(image(os.path.join(FIG, "results.png")))
    X.append(caption("Figure 3: OCR error rate and topic classification accuracy"))
    X.append(h2("User interface"))
    X.append(body(
        "Figure 4 shows the web application on a Chola-style Tamil inscription. The page displays the manuscript, the OCR "
        "text with colour-coded entities, the topic with probabilities, the historical words with their Tamil meanings "
        "and modern equivalents, and the simplified Tamil explanation."))
    X.append(image(os.path.join(FIG, "ui.png"), width_in=5.6))
    X.append(caption("Figure 4: Web interface showing the analysis of a Tamil inscription"))
    X.append(h2("Sample output (Sanskrit)"))
    X.append(table(["Stage", "Output"], [
        ("OCR text", "स्वस्ति श्रीमहाराजाधिराजचन्द्रगुप्तस्य राज्ये संवत् ९३ वर्षे अयं ग्रामः ब्राह्मणेभ्यः दत्तः।"),
        ("Entities", "स्वस्ति (ARCHAIC), महाराजाधिराज (TITLE), चन्द्रगुप्त (PERSON), संवत् ९३ (DATE)"),
        ("Topic", "शासनम् अभिलेखः च (दानपत्रम्) – Inscription / Royal grant"),
        ("Summary", "अयं ग्रन्थः «शासनम् अभिलेखः च (दानपत्रम्)» इति विषये अस्ति। अत्र उल्लिखिताः जनाः — चन्द्रगुप्त। कालः — संवत् ९३।"),
        ("Simplified", "स्वस्ति (शुभम् अस्तु) श्रीमहाराजाधिराजचन्द्रगुप्तस्य राज्ये संवत् ९३ वर्षे अयं ग्रामः ब्राह्मणेभ्यः दत्तः।"),
    ], [1800, 7226], size=20))

    # ---------------- Conclusion
    X.append(h1("Conclusion and Future Work"))
    X.append(body(
        "The project delivers a working, offline system that reads Sanskrit and Tamil manuscript images and returns their "
        "text, historical entities, topic and a simplified explanation in the same language. Combining adaptive "
        "pre-processing with Tesseract's LSTM models gives low error rates on aged images; the morphology-aware gazetteer "
        "finds inflected and compounded historical names with no training data; and character n-gram features make "
        "topic classification possible from very small corpora."))
    X.append(body("Planned extensions:"))
    for t in [
        "Fine-tune Tesseract (or a CRNN model) on real palm-leaf and handwritten folios, and add Grantha and Vatteluttu scripts.",
        "Grow the gazetteer from the Digital Corpus of Sanskrit and Tamil Lexicon, and add a light stemmer to raise NER recall.",
        "Collect a larger labelled corpus and compare with fine-tuned MuRIL / IndicBERT models.",
        "Use a sandhi splitter for better Sanskrit simplification, and an open-source LLM run locally for fluent explanations.",
    ]:
        X.append(bullet(t))

    # ---------------- References
    X.append(h1("References"))
    refs = [
        "R. Smith, “An Overview of the Tesseract OCR Engine,” in Proc. 9th Int. Conf. Document Analysis and Recognition (ICDAR), 2007.",
        "J. Sauvola and M. Pietikäinen, “Adaptive document image binarization,” Pattern Recognition, vol. 33, no. 2, 2000.",
        "N. Otsu, “A Threshold Selection Method from Gray-Level Histograms,” IEEE Trans. Systems, Man, and Cybernetics, vol. 9, no. 1, 1979.",
        "K. G. Aparna and A. G. Ramakrishnan, “A Complete Tamil Optical Character Recognition System,” in Document Analysis Systems V, LNCS 2423, Springer, 2002.",
        "N. Sankaran and C. V. Jawahar, “Recognition of printed Devanagari text using BLSTM Neural Network,” in Proc. 21st Int. Conf. Pattern Recognition (ICPR), 2012.",
        "M. W. A. Kesiman et al., “Benchmarking of Document Image Analysis Tasks for Palm Leaf Manuscripts from Southeast Asia,” Journal of Imaging, vol. 4, no. 2, 2018.",
        "G. Huet, “Formal Structure of Sanskrit Text: Requirements Analysis for a Mechanical Sanskrit Processor,” in Sanskrit Computational Linguistics, LNCS 5402, Springer, 2009.",
        "P. Goyal, G. Huet, A. Kulkarni, P. Scharf and R. Bunker, “A Distributed Platform for Sanskrit Processing,” in Proc. COLING, 2012.",
        "O. Hellwig and S. Nehrdich, “Sanskrit Word Segmentation Using Character-level Recurrent and Convolutional Neural Networks,” in Proc. EMNLP, 2018.",
        "A. Krishna, B. Santra, S. P. Bandaru, G. Sahu, V. D. Sharma, P. Satuluri and P. Goyal, “Free as in Free Word Order: An Energy Based Model for Word Segmentation and Morphological Tagging in Sanskrit,” in Proc. EMNLP, 2018.",
        "D. Kakwani et al., “IndicNLPSuite: Monolingual Corpora, Evaluation Benchmarks and Pre-trained Multilingual Language Models for Indian Languages,” in Findings of EMNLP, 2020.",
        "S. Khanuja et al., “MuRIL: Multilingual Representations for Indian Languages,” arXiv:2103.10730, 2021.",
        "A. Mhaske et al., “Naamapadam: A Large-Scale Named Entity Annotated Data for Indic Languages,” in Proc. ACL, 2023.",
        "S. Nisioi, S. Štajner, S. P. Ponzetto and L. P. Dinu, “Exploring Neural Text Simplification Models,” in Proc. ACL (Short Papers), 2017.",
        "F. Sebastiani, “Machine Learning in Automated Text Categorization,” ACM Computing Surveys, vol. 34, no. 1, 2002.",
        "Tesseract OCR trained data (tessdata_fast), https://github.com/tesseract-ocr/tessdata_fast",
    ]
    for i, r in enumerate(refs, 1):
        X.append(para(f"[{i}] {r}", align="left", after=80, line=300, ind='<w:ind w:left="567" w:hanging="567"/>'))
    return "".join(X)


SECTIONS = ["Abstract", "Literature Survey", "Limitations of the Existing Works", "Novelty of the Proposed Work",
            "Problem Statement", "Objectives", "Proposed Design", "Implementation and Results",
            "Conclusion and Future Work", "References"]


# ---------------------------------------------------------------- assembly
def build(template, out, pages=None):
    tmp = tempfile.mkdtemp()
    with zipfile.ZipFile(template) as z:
        z.extractall(tmp)
    IMAGES.clear()
    W = os.path.join(tmp, "word")
    d = open(os.path.join(W, "document.xml"), encoding="utf-8").read()

    # title
    d = d.replace("TITLE OF THE PROJECT", escape(COVER_TITLE.upper()))
    assert COVER_TITLE.upper() in d

    # TOC: add the extra rows by cloning the last row, then fill page numbers
    tbl_start = d.rfind("<w:tbl>", 0, d.find(">Proposed Design<"))
    tbl_end = d.find("</w:tbl>", tbl_start)
    last_row_s = d.rfind("<w:tr ", tbl_start, d.find(">Proposed Design<"))
    last_row = d[last_row_s:tbl_end]
    extra = "".join(last_row.replace(">Proposed Design<", f">{escape(s)}<") for s in SECTIONS[7:])
    d = d[:tbl_end] + extra + d[tbl_end:]
    if pages:
        for s in SECTIONS:
            i = d.find(f">{escape(s)}<")
            row_end = d.find("</w:tr>", i)
            p_end = d.rfind("</w:p>", i, row_end)
            num = (f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:b/>'
                   f'<w:sz w:val="28"/></w:rPr><w:t>{pages.get(s, "")}</w:t></w:r>')
            # centre the number
            cell_p = d.rfind("<w:p ", i, p_end)
            seg = d[cell_p:p_end].replace('<w:ind w:right="29"/>', '<w:ind w:right="29"/><w:jc w:val="center"/>', 1)
            d = d[:cell_p] + seg + num + d[p_end:]

    # replace the red notes and trailing blank paragraphs with the report body
    note = d.find(">Note<")
    start = d.rfind("<w:p ", 0, note)
    sect = d.rfind("<w:sectPr")
    body_end = d.rfind("</w:p>", 0, sect) + len("</w:p>")
    d = d[:start] + content() + d[body_end:]

    # footer with page numbers (not on the cover page)
    footer = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
              '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
              '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="22"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
              '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
              '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="22"/></w:rPr><w:t>1</w:t></w:r>'
              '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>'
              '</w:p></w:ftr>')
    open(os.path.join(W, "footer1.xml"), "w", encoding="utf-8").write(footer)
    sect = d.rfind("<w:sectPr")
    sect_open_end = d.find(">", sect) + 1
    d = d[:sect_open_end] + '<w:footerReference w:type="default" r:id="rIdFooter1"/>' + d[sect_open_end:]
    # schema order inside sectPr: ... pgBorders, cols, ..., titlePg, ..., docGrid
    cols_end = d.find("/>", d.rfind("<w:cols ")) + 2
    d = d[:cols_end] + "<w:titlePg/>" + d[cols_end:]
    open(os.path.join(W, "document.xml"), "w", encoding="utf-8").write(d)

    # relationships, media, content types
    rels_p = os.path.join(W, "_rels", "document.xml.rels")
    rels = open(rels_p, encoding="utf-8").read()
    add = '<Relationship Id="rIdFooter1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
    for rid, name, path in IMAGES:
        shutil.copy(path, os.path.join(W, "media", name))
        add += f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{name}"/>'
    open(rels_p, "w", encoding="utf-8").write(rels.replace("</Relationships>", add + "</Relationships>"))
    ct_p = os.path.join(tmp, "[Content_Types].xml")
    ct = open(ct_p, encoding="utf-8").read()
    if "footer1.xml" not in ct:
        ct = ct.replace("</Types>", '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
    open(ct_p, "w", encoding="utf-8").write(ct)

    # numbering definitions (abstractNum must precede num)
    num_p = os.path.join(W, "numbering.xml")
    nx = open(num_p, encoding="utf-8").read()
    absn, nums = numbering_xml_additions()
    first_num = nx.find("<w:num ")
    nx = nx[:first_num] + absn + nx[first_num:] if first_num != -1 else nx.replace("</w:numbering>", absn + "</w:numbering>")
    nx = nx.replace("</w:numbering>", nums + "</w:numbering>")
    open(num_p, "w", encoding="utf-8").write(nx)

    # core properties title
    core_p = os.path.join(tmp, "docProps", "core.xml")
    if os.path.exists(core_p):
        core = open(core_p, encoding="utf-8").read()
        core = re.sub(r"<dc:title>.*?</dc:title>", f"<dc:title>{escape(TITLE)}</dc:title>", core)
        open(core_p, "w", encoding="utf-8").write(core)

    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(tmp):
            for f in files:
                full = os.path.join(base, f)
                z.write(full, os.path.relpath(full, tmp))
    shutil.rmtree(tmp)


def page_numbers(docx):
    """Convert to PDF with LibreOffice and find the page where each section heading starts."""
    import fitz
    outdir = tempfile.mkdtemp()
    soffice = shutil.which("soffice") or "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", outdir, docx],
                   capture_output=True, timeout=180, check=True)
    pdf = fitz.open(os.path.join(outdir, os.path.basename(docx)[:-5] + ".pdf"))
    pages = {}
    for i, page in enumerate(pdf):
        if i < 2:
            continue  # cover + TOC
        words = page.get_text().split()
        if words and words[0].isdigit():
            words = words[1:]  # footer page number comes first in the text layer
        first = " ".join(words[:12]).upper()
        for s in SECTIONS:
            if s not in pages and first.startswith(s.upper()):
                pages[s] = i + 1
    shutil.rmtree(outdir)
    return pages


if __name__ == "__main__":
    template = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/Downloads/ABL-1_Report_Format.docx")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "docs", "ABL-1_Report_Ancient_Manuscript_Intelligence.docx")
    build(template, out)
    pages = page_numbers(out)
    print("pages:", pages)
    build(template, out, pages)
    print("wrote", out)
