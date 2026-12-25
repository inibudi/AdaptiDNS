from .database import ROOT
from predict import predict
from prepare import clean, fetch
import json, re, os, logging

rules = json.loads((ROOT / "rules.json").read_text())


def classify(domain, grade):
    if domain in rules["whitelist"]:
        return "whitelist", 1.0, "rule"
    for pat, label in rules["patterns"].items():
        if re.search(pat, domain) and grade != "lenient":
            return label, 1.0, "rule"
    file = ROOT / "pages" / (domain + ".txt")
    if file.is_file():
        text = file.read_text(encoding="utf8")
    elif os.getenv("FETCH") == "YES" and domain in rules["fetch_allowlist"]:
        try:
            text = clean(fetch(domain))
        except Exception:
            logging.exception("HTTPS or NLP failure")
            return "unknown", None, "fallback"
    else:
        return "unknown", None, "fallback"
    r = predict(ROOT / "model", text, grade)
    return r["label"], r["confidence"], "svm"
