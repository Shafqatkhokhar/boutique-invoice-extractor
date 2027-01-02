from datetime import date

from validate import apply, check_invoice

TODAY = date(2027, 1, 2)


def invoice(**changes):
    data = {"supplier": "Demo (Sample)", "invoice_number": "SB-1", "date": "2026-05-06",
            "line_items": [{"description": "x", "quantity": 2, "unit_price": 50, "amount": 100}],
            "subtotal": 100, "tax": 5, "total": 105, "field_issues": {}}
    data.update(changes)
    return data


def reasons(**changes):
    status, found = check_invoice(invoice(**changes), today=TODAY)
    assert status == ("needs-review" if found else "ok")
    return " ".join(found)


def test_good_invoice_is_ok():
    assert reasons() == ""


def test_wrong_total():
    assert "the total is 900.00" in reasons(total=900)


def test_missing_and_unreadable_fields():
    assert "Tax was not found" in reasons(tax=None)
    assert "Total cannot be read" in reasons(total=None, field_issues={"total": "unreadable"})


def test_line_items_must_add_up_to_subtotal():
    assert "Line items add up to 100.00" in reasons(subtotal=120, total=125)


def test_wrong_line_amount():
    line = {"description": "x", "quantity": 2, "unit_price": 50, "amount": 90}
    assert "Line 1" in reasons(line_items=[line])


def test_no_line_items():
    assert "no line items" in reasons(line_items=[])


def test_bad_dates():
    assert "not a real date" in reasons(date="2026-02-30")
    assert "in the future" in reasons(date="2027-03-01")


def test_negative_value():
    assert "Tax is negative" in reasons(tax=-5, total=95)


def test_values_are_never_changed():
    result = apply({"data": invoice(total=900), "status": "ok"})
    assert result["status"] == "needs-review" and result["data"]["total"] == 900


def test_failed_extraction_is_left_alone():
    assert apply({"data": None, "status": "failed"})["status"] == "failed"
