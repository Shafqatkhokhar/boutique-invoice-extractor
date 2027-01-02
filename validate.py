"""Checks extracted invoices and marks each one ok or needs-review. Nothing is corrected.

Usage: python validate.py results        (re-checks saved results, no model calls)
extract.py also runs these rules before it saves each result.
"""
import argparse
import json
from datetime import date
from pathlib import Path

REQUIRED = {"supplier": "Supplier", "invoice_number": "Invoice number", "date": "Date",
            "subtotal": "Subtotal", "tax": "Tax", "total": "Total"}


def differs(a, b):
    return abs(a - b) > 0.01


def check_invoice(data, issues=None, today=None):
    """Return ("ok" or "needs-review", list of plain-English reasons)."""
    issues = issues if issues is not None else data.get("field_issues", {})
    today = today or date.today()
    reasons = []

    for field, name in REQUIRED.items():
        if data.get(field) in (None, ""):
            why = "cannot be read" if issues.get(field) == "unreadable" else "was not found on the document"
            reasons.append(f"{name} {why}.")

    if data.get("date"):
        try:
            if date.fromisoformat(data["date"]) > today:
                reasons.append(f"Date {data['date']} is in the future.")
        except ValueError:
            reasons.append(f"Date {data['date']} is not a real date.")

    for field in ("subtotal", "tax", "total"):
        if data.get(field) is not None and data[field] < 0:
            reasons.append(f"{REQUIRED[field]} is negative.")

    lines = data.get("line_items") or []
    if not lines:
        reasons.append("There are no line items.")
    for i, line in enumerate(lines, 1):
        expected = line["quantity"] * line["unit_price"]
        if differs(expected, line["amount"]):
            reasons.append(f"Line {i} ({line['description']}): {line['quantity']} x {line['unit_price']:,.2f} "
                           f"is {expected:,.2f}, but the line says {line['amount']:,.2f}.")

    subtotal, tax, total = data.get("subtotal"), data.get("tax"), data.get("total")
    if lines and subtotal is not None:
        added = sum(line["amount"] for line in lines)
        if differs(added, subtotal):
            reasons.append(f"Line items add up to {added:,.2f}, but the subtotal is {subtotal:,.2f}.")
    if None not in (subtotal, tax, total) and differs(subtotal + tax, total):
        reasons.append(f"Subtotal plus tax is {subtotal + tax:,.2f}, but the total is {total:,.2f}.")

    return ("needs-review" if reasons else "ok"), reasons


def apply(result):
    """Add the status and review reasons to an extraction result. Failed extractions are left alone."""
    if result.get("data") is not None:
        result["status"], result["review_reasons"] = check_invoice(result["data"])
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    folder = ap.parse_args().folder
    counts = {}
    for path in sorted(folder.glob("*.json")):
        result = apply(json.loads(path.read_text(encoding="utf-8")))
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        counts[result["status"]] = counts.get(result["status"], 0) + 1
        print(f"{path.name:<14} {result['status']:<13} {' '.join(result.get('review_reasons', []))}")
    print("\n" + ", ".join(f"{n} {status}" for status, n in sorted(counts.items())))


if __name__ == "__main__":
    main()
