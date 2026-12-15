"""Topic classification of manuscript text.

Character n-gram TF-IDF (2-5, word-boundary aware) + linear SVM. Character
n-grams need no tokenizer or morphological analyser, survive OCR noise and
sandhi, and capture stems inside compounds - which is why they work for both
Sanskrit and Tamil with very little training data.
"""
import json
import os
import pickle
from functools import lru_cache

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

DATA = os.path.join(os.path.dirname(__file__), "data")
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")


def load_corpus():
    with open(os.path.join(DATA, "corpus.json"), encoding="utf-8") as f:
        return json.load(f)


def make_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=1)),
        ("svm", CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced"), cv=3)),
    ])


def _xy(lang):
    c = load_corpus()
    rows = [s for s in c["samples"] if s["lang"] == lang]
    return [r["text"] for r in rows], [r["label"] for r in rows]


def train(lang, save=True):
    X, y = _xy(lang)
    model = make_pipeline().fit(X, y)
    if save:
        os.makedirs(MODEL_DIR, exist_ok=True)
        with open(os.path.join(MODEL_DIR, f"classifier_{lang}.pkl"), "wb") as f:
            pickle.dump(model, f)
    return model


@lru_cache(maxsize=None)
def get_model(lang):
    path = os.path.join(MODEL_DIR, f"classifier_{lang}.pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    return train(lang)


def classify(text, lang):
    model = get_model(lang)
    probs = model.predict_proba([text])[0]
    labels = load_corpus()["labels"]
    ranked = sorted(zip(model.classes_, probs), key=lambda x: -x[1])
    return {
        "label": ranked[0][0],
        "label_native": labels[ranked[0][0]][lang],
        "label_en": labels[ranked[0][0]]["en"],
        "scores": [{"label": k, "native": labels[k][lang], "en": labels[k]["en"], "p": round(float(p), 3)}
                   for k, p in ranked],
    }


def cross_validate(lang, folds=4, seed=0):
    """Stratified k-fold accuracy + per-class report (for the evaluation section)."""
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
    X, y = _xy(lang)
    skf = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    pred = cross_val_predict(make_pipeline(), X, y, cv=skf)
    labels = sorted(set(y))
    return {
        "accuracy": accuracy_score(y, pred),
        "report": classification_report(y, pred, labels=labels, zero_division=0, output_dict=True),
        "confusion": confusion_matrix(y, pred, labels=labels).tolist(),
        "labels": labels,
        "n": len(y),
    }
