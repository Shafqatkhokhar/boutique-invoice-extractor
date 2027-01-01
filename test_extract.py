import json

import extract

GOOD_TEXT = "Demo Thread House (Sample)\nNo: SB-1\nDate: 06 May 2026\nSubtotal: 100.00\nTax: 5.00\nTOTAL:"


def reply(**changes):
    data = {"supplier": "Demo Thread House (Sample)", "invoice_number": "SB-1", "date": "2026-05-06",
            "currency": "PKR", "line_items": [{"description": "x", "quantity": 1, "unit_price": 100, "amount": 100}],
            "subtotal": 100, "tax": 5, "total": None, "field_issues": {"total": "unreadable"}}
    data.update(changes)
    return json.dumps(data)


def test_guessed_total_is_removed():
    data, reasons = extract.check_reply(reply(total=105, field_issues={}), GOOD_TEXT)
    assert data["total"] is None and "total" in reasons


def test_wrong_printed_total_is_flagged():
    data, _ = extract.check_reply(reply(total=900, field_issues={}), GOOD_TEXT + " 900")
    assert data["total"] == 900 and data["field_issues"]["total"] == "inconsistent"


def test_bad_files_and_model_errors_do_not_crash(tmp_path, monkeypatch):
    def broken(prompt, provider):
        raise extract.ModelError("offline")

    monkeypatch.setattr(extract, "call_model", broken)
    log = tmp_path / "log.jsonl"
    docs = [extract.HERE / "bad_inputs" / n for n in ("empty.pdf", "corrupt.png", "blank.png")]
    docs.append(extract.HERE / "data" / "documents" / "doc_01.pdf")
    for doc in docs:
        assert extract.process(doc, "groq", log)["status"] == "failed"
    assert len(log.read_text().splitlines()) == 4


def test_invalid_reply_fails_cleanly(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "call_model", lambda *a: "not json")
    doc = extract.HERE / "data" / "documents" / "doc_01.pdf"
    assert extract.process(doc, "groq", tmp_path / "log.jsonl")["status"] == "failed"


def test_blotted_field_is_unreadable_and_absent_field_is_missing():
    blotted = reply(date=None, field_issues={"date": "missing"})
    data, _ = extract.check_reply(blotted, GOOD_TEXT.replace("06 May 2026", ""))
    assert data["field_issues"]["date"] == "unreadable"
    data, _ = extract.check_reply(blotted, GOOD_TEXT.replace("Date: 06 May 2026", ""))
    assert data["field_issues"]["date"] == "missing"


def test_value_without_a_label_is_removed():
    text = "INVOICE\nDemo Thread House (Sample)\nNo: SB-1\nDate: 06 May 2026\nGST 0.00\nGrand Total 900.00"
    data, _ = extract.check_reply(reply(subtotal=900, tax=0, total=900, field_issues={}), text)
    assert data["subtotal"] is None and data["field_issues"]["subtotal"] == "missing"
    assert data["total"] == 900


def test_made_up_field_names_are_dropped():
    data, reasons = extract.check_reply(reply(field_issues={"total": "unreadable", "BilNo.": "unreadable"}), GOOD_TEXT)
    assert "BilNo." not in data["field_issues"] and "BilNo." not in reasons


def test_page_title_is_removed_from_supplier():
    data, _ = extract.check_reply(reply(supplier="INVOICEDemo Thread House (Sample)"), "INVOICE" + GOOD_TEXT)
    assert data["supplier"] == "Demo Thread House (Sample)"
