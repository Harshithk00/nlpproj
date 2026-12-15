"""Reproduce every number in the report:  python evaluate.py  (writes eval/results.json)"""
import glob
import json
import os

from PIL import Image

from ami.classify import cross_validate, load_corpus, make_pipeline
from ami.ner import extract_entities
from ami.ocr import cer, ocr_image
from ami.script import normalize

ROOT = os.path.dirname(os.path.abspath(__file__))
NE_TYPES = {"PERSON", "PLACE", "DYNASTY", "DEITY", "TEXT", "DATE", "ERA"}


def eval_ocr():
    rows = []
    for gt in sorted(glob.glob(os.path.join(ROOT, "samples", "*.txt"))):
        name = os.path.basename(gt)[:-4]
        ref = normalize(open(gt, encoding="utf-8").read())
        for kind, img in [("clean", f"{name}_clean.png"), ("aged", f"{name}.png")]:
            row = {"sample": name, "image": kind}
            for m in ["none", "otsu", "sauvola"]:
                o = ocr_image(Image.open(os.path.join(ROOT, "samples", img)), lang="auto", method=m)
                row[m] = round(cer(ref, o["text"]), 3)
                row[f"{m}_lang_ok"] = o["lang"] == name[:2]
            rows.append(row)
    avg = {m: round(sum(r[m] for r in rows if r["image"] == "aged") / sum(r["image"] == "aged" for r in rows), 3)
           for m in ["none", "otsu", "sauvola"]}
    return {"rows": rows, "mean_cer_aged": avg,
            "lang_id_accuracy": sum(r["sauvola_lang_ok"] for r in rows) / len(rows)}


def eval_classifier():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.naive_bayes import MultinomialNB
    from sklearn.pipeline import Pipeline
    out = {}
    corpus = load_corpus()["samples"]
    for lang in ["sa", "ta"]:
        r = cross_validate(lang)
        X = [s["text"] for s in corpus if s["lang"] == lang]
        y = [s["label"] for s in corpus if s["lang"] == lang]
        skf = StratifiedKFold(n_splits=4, shuffle=True, random_state=0)
        base = Pipeline([("tf", TfidfVectorizer(analyzer="word")), ("nb", MultinomialNB())])
        out[lang] = {
            "n": r["n"],
            "char_ngram_svm_accuracy": round(r["accuracy"], 3),
            "macro_f1": round(r["report"]["macro avg"]["f1-score"], 3),
            "word_tfidf_nb_baseline_accuracy": round(cross_val_score(base, X, y, cv=skf).mean(), 3),
            "per_class_f1": {k: round(r["report"][k]["f1-score"], 3) for k in r["labels"]},
            "confusion": r["confusion"], "labels": r["labels"],
        }
    return out


def eval_ner():
    gold = json.load(open(os.path.join(ROOT, "eval", "ner_gold.json"), encoding="utf-8"))
    res = {}
    for lang in ["sa", "ta", "all"]:
        tp = fp = fn = 0
        for g in gold:
            if lang != "all" and g["lang"] != lang:
                continue
            spans = []
            for surf, typ in g["gold"]:
                s = g["text"].find(surf)
                spans.append((s, s + len(surf), typ))
            pred = [e for e in extract_entities(g["text"], g["lang"]) if e["type"] in NE_TYPES]
            hit = set()
            for p in pred:
                m = [i for i, (s, e, t) in enumerate(spans) if p["start"] < e and p["end"] > s and t == p["type"]]
                if m:
                    hit.add(m[0])
                    tp += 1
                else:
                    fp += 1
            fn += len(spans) - len(hit)
        P = tp / (tp + fp) if tp + fp else 0
        R = tp / (tp + fn) if tp + fn else 0
        res[lang] = {"tp": tp, "fp": fp, "fn": fn, "precision": round(P, 3), "recall": round(R, 3),
                     "f1": round(2 * P * R / (P + R), 3) if P + R else 0}
    return res


if __name__ == "__main__":
    results = {"ocr": eval_ocr(), "classifier": eval_classifier(), "ner": eval_ner()}
    with open(os.path.join(ROOT, "eval", "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("OCR mean CER on aged images:", results["ocr"]["mean_cer_aged"])
    print("Language-ID accuracy:", results["ocr"]["lang_id_accuracy"])
    for lang, r in results["classifier"].items():
        print(f"Classifier {lang}: acc={r['char_ngram_svm_accuracy']} macroF1={r['macro_f1']} "
              f"(word TF-IDF+NB baseline {r['word_tfidf_nb_baseline_accuracy']})")
    for lang, r in results["ner"].items():
        print(f"NER {lang}: P={r['precision']} R={r['recall']} F1={r['f1']}")
