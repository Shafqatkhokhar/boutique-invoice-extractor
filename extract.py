"""Reads a folder of invoices and writes one JSON result per document.

Usage: python extract.py data/documents
Every call is logged to logs/calls.jsonl.
"""
import argparse
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import requests
from jsonschema import ValidationError, validate

from textract import UnreadableFile, get_text
from validate import apply as validate_result

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
PROMPT = (HERE / "prompt.txt").read_text(encoding="utf-8")
FIELDS = ["supplier", "invoice_number", "date", "subtotal", "tax", "total"]
MODELS = {"groq": "openai/gpt-oss-20b", "local": "llama3.2:3b"}
REASONS = {"missing": "not found on the document",
           "unreadable": "label found but the value cannot be read",
           "inconsistent": "printed total does not equal subtotal + tax"}
# Labels as printed on the documents (OCR can drop a letter in "Bill")
LABELS = {"invoice_number": r"\bno\s*:|\bref\s*#|\bbil+\s*no\b",
          "date": r"\bdated?\b",
          "subtotal": r"\bsub\s?total\b",
          "tax": r"\btax\b|\bgst\b",
          "total": r"\btotal\b|\bamount due\b"}


class ModelError(Exception):
    pass


def call_model(prompt, provider):
    model = MODELS[provider]
    try:
        if provider == "groq":
            key = os.getenv("GROQ_API_KEY")
            if not key:
                raise ModelError("GROQ_API_KEY is not set")
            body = {"model": model, "temperature": 0, "reasoning_effort": "low", "include_reasoning": False,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}]}
            for attempt in range(3):
                r = requests.post("https://api.groq.com/openai/v1/chat/completions", json=body,
                                  headers={"Authorization": f"Bearer {key}"}, timeout=60)
                wait = float(r.headers.get("retry-after", 20)) if r.status_code == 429 else 0
                if not wait or wait > 120 or attempt == 2:
                    break
                time.sleep(wait)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        body = {"model": model, "prompt": prompt, "stream": False, "format": "json", "options": {"temperature": 0}}
        r = requests.post("http://localhost:11434/api/generate", json=body, timeout=300)
        r.raise_for_status()
        return r.json()["response"]
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        raise ModelError(f"model call failed: {e}")


def squash(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def in_text(field, value, text):
    """True if the value can be traced back to the document text."""
    if field in ("subtotal", "tax", "total"):
        numbers = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]
        return any(abs(n - value) < 0.005 for n in numbers)
    if field == "date":
        # not date(): an impossible date such as 30 February must reach the validator and be flagged
        year, _, day = (int(n) for n in value.split("-"))
        digits = [int(n) for n in re.findall(r"\d+", text)]
        return day in digits and (year in digits or year % 100 in digits)
    return squash(value) in squash(text)


def check_reply(reply, text):
    """Parse the model's reply strictly, then remove anything not supported by the document."""
    data = json.loads(reply)
    validate(data, SCHEMA)
    # keep only our own field names; the model sometimes adds others, such as a printed label
    issues = data["field_issues"] = {k: v for k, v in data["field_issues"].items() if k in FIELDS}
    if data["supplier"]:  # PDF text can glue the page title onto the supplier name
        data["supplier"] = re.sub(r"^\s*(INVOICE|ORDER FORM)\s*", "", data["supplier"]).strip() or None
    reasons = {}
    for field in FIELDS:
        value = data[field]
        if value is not None and field in LABELS and not re.search(LABELS[field], text, re.I):
            # no label printed, so any value here was copied or calculated from somewhere else
            data[field], issues[field] = None, "missing"
            reasons[field] = "no label for this field on the document, so the model's value was removed"
        elif value is not None and not in_text(field, value, text):
            data[field], issues[field] = None, "unreadable"
            reasons[field] = "model's value is not in the document text, so it was removed"
        elif value is None and field in LABELS:
            # the code, not the model, decides: label printed = unreadable, no label = missing
            issues[field] = "unreadable" if re.search(LABELS[field], text, re.I) else "missing"
        elif value is None:
            issues[field] = issues[field] if issues.get(field) in ("missing", "unreadable") else "missing"
        elif value is not None and issues.get(field) in ("missing", "unreadable"):
            del issues[field]
    sub, tax, total = data["subtotal"], data["tax"], data["total"]
    if None not in (sub, tax, total):
        if abs(sub + tax - total) > 0.01:
            issues["total"] = "inconsistent"
        else:
            issues.pop("total", None)
    for field, state in issues.items():
        reasons.setdefault(field, REASONS[state])
    return data, reasons


def log(path, **entry):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), **entry}) + "\n")


def process(doc, provider, log_path):
    """Always returns a result; a failure never stops the run."""
    prompt = reply = None
    try:
        text = get_text(doc)
        prompt = PROMPT.replace("{schema}", json.dumps(SCHEMA)).replace("{text}", text)
        reply = call_model(prompt, provider)
        data, reasons = check_reply(reply, text)
    except (UnreadableFile, ModelError, ValueError, ValidationError) as e:
        error = f"{type(e).__name__}: {getattr(e, 'message', e)}"
        log(log_path, document=doc.name, input=prompt, output=reply, error=error)
        return {"document": doc.name, "status": "failed", "error": error, "data": None}
    log(log_path, document=doc.name, input=prompt, output=reply, error=None)
    return validate_result({"document": doc.name, "status": "ok", "data": data, "reasons": reasons})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--log", type=Path, default=Path("logs/calls.jsonl"))
    ap.add_argument("--provider", choices=list(MODELS), default=os.getenv("MODEL_PROVIDER", "groq"))
    args = ap.parse_args()
    if not args.folder.is_dir():
        ap.error(f"folder not found: {args.folder}")
    args.out.mkdir(parents=True, exist_ok=True)
    args.log.parent.mkdir(parents=True, exist_ok=True)

    docs = sorted(p for p in args.folder.iterdir() if p.is_file())
    failed = 0
    for doc in docs:
        result = process(doc, args.provider, args.log)
        (args.out / f"{doc.stem}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        failed += result["status"] == "failed"
        print(f"{doc.name:<16} {result['status']} {result.get('error') or result['reasons'] or ''}")
        if args.provider == "groq" and result["status"] != "failed":
            time.sleep(7)  # stay under the free requests-per-minute limit
    print(f"\n{len(docs) - failed} ok, {failed} failed. Results in {args.out}, log in {args.log}")


if __name__ == "__main__":
    main()
