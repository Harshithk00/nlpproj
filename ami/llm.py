"""Google Gemini client (REST, no extra packages).

The API key is read from the GEMINI_API_KEY environment variable, or from a
.env file in the project root containing  GEMINI_API_KEY=...
Get a free key at https://aistudio.google.com/apikey
Model: AMI_GEMINI_MODEL (default gemini-2.5-flash).

Note: text sent here leaves the computer and goes to Google.
"""
import json
import os
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _env(name):
    if os.environ.get(name):
        return os.environ[name]
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            k, _, v = line.strip().partition("=")
            if k.strip() == name and v.strip():
                return v.strip().strip('"').strip("'")
    return None


def model_name():
    return _env("AMI_GEMINI_MODEL") or "gemini-2.5-flash"


def available():
    return bool(_env("GEMINI_API_KEY"))


class LLMError(RuntimeError):
    pass


def gemini(prompt, temperature=0.1, timeout=90):
    """Return Gemini's text reply, or raise LLMError with a readable reason."""
    key = _env("GEMINI_API_KEY")
    if not key:
        raise LLMError("no Gemini API key: set GEMINI_API_KEY or put it in .env "
                       "(free key: https://aistudio.google.com/apikey)")
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": temperature}}).encode()
    req = urllib.request.Request(URL.format(model=model_name()), data=body,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as exc:
        try:
            msg = json.loads(exc.read())["error"]["message"]
        except Exception:
            msg = str(exc)
        raise LLMError(f"Gemini error {exc.code}: {msg}") from None
    except Exception as exc:
        raise LLMError(f"cannot reach Gemini ({type(exc).__name__})") from None
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]).strip()
    except (KeyError, IndexError):
        reason = data.get("promptFeedback", {}).get("blockReason") or data.get("candidates", [{}])[0].get("finishReason")
        raise LLMError(f"Gemini returned no text ({reason})") from None
