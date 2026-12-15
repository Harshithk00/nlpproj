"""Command-line interface.

  python cli.py samples/sa_gita.png            # OCR + full analysis of an image
  python cli.py --text "अग्निमीळे पुरोहितं"     # analyse typed text
  python cli.py samples/ta_chola.png --json    # machine-readable output
  python cli.py samples/sa_gita.png --english  # add a full English translation (Gemini)
"""
import argparse
import json
import sys

from ami import analyze_image, analyze_text


def show(r):
    print(f"Language : {'Sanskrit' if r['lang'] == 'sa' else 'Tamil'}")
    if r.get("ocr"):
        print(f"OCR conf : {r['ocr']['confidence']}  ({r['ocr']['seconds']} s)")
    print("\n--- Extracted text ---\n" + r["text"])
    print("\n--- Topic ---")
    for s in r["topic"]["scores"]:
        print(f"  {s['p']:.2f}  {s['native']}  [{s['en']}]")
    print("\n--- Entities / historical words ---")
    for e in r["entities"]:
        extra = f" -> {e['modern']}" if e.get("modern") else ""
        en = f"  = {e['en']}" if e.get("en") else ""
        print(f"  {e['type']:<8} {e['text']}{extra}   ({e['meaning']}){en}")
    ex = r["explanation"]
    print(f"\n--- {ex['headings']['summary']} ---")
    print("\n".join("  " + s for s in ex["summary"]))
    print(f"\n--- {ex['headings']['simple']} ---")
    print("\n".join("  " + s for s in ex["simplified"]))
    if ex["llm"]:
        print("\n--- LLM ---\n  " + ex["llm"])
    en = r["english"]
    print("\n--- English ---")
    print("\n".join("  " + s for s in en["summary"]))
    if en["translation"]:
        print(f"\n  Translation ({en['model']}, machine translation):\n  {en['translation']}")
    elif en["error"]:
        print("  " + en["error"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ancient Manuscript Intelligence System")
    ap.add_argument("image", nargs="?", help="manuscript image (png/jpg/tif)")
    ap.add_argument("--text", help="analyse this text instead of an image")
    ap.add_argument("--lang", default="auto", choices=["auto", "sa", "ta"])
    ap.add_argument("--binarize", default="sauvola", choices=["sauvola", "otsu"])
    ap.add_argument("--llm", action="store_true", help="also ask Gemini for a same-language paraphrase")
    ap.add_argument("--english", action="store_true", help="add a full English translation (Gemini, needs GEMINI_API_KEY)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not a.image and not a.text:
        ap.error("give an image path or --text")
    r = (analyze_text(a.text, a.lang, a.llm, translate=a.english) if a.text
         else analyze_image(a.image, a.lang, a.llm, a.binarize, translate=a.english))
    if a.json:
        json.dump(r, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        show(r)


if __name__ == "__main__":
    main()
