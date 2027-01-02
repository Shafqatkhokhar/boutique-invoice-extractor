# Aanchal Boutique Invoice Extractor

**All documents in this repository are generated sample data.** The suppliers, items, numbers and prices are invented. No real supplier is named and nothing here is a real invoice.

Reads boutique invoices and order forms and writes one JSON file per document, with `null` and a reason where a value is not available.

| Part | Status |
|---|---|
| Sample set and JSON schema (Task 1) | Done |
| Extraction with a refusal rule (Task 2) | Done |
| Accuracy of every extracted value | Not yet measured |

## Task 1: sample set and JSON contract

```
pip install -r requirements.txt
python generate.py
```

This creates 30 documents in `data/documents` (20 PDFs, 10 PNG images) and 30 matching files in `data/expected`. Each expected file is checked against the schema. The same files are produced on every run.

## What the sample set varies

- Three page layouts, different field labels and four date formats
- Four ways of writing money (`Rs.`, `PKR`, `/-`, plain)
- 1 to 6 line items, tax at 0%, 5% or 18%
- Images with speckles and a slight tilt

## Documents with deliberate problems

| Document | Field | Problem |
|---|---|---|
| doc_03 (image) | invoice_number | missing |
| doc_05 (PDF) | date | missing |
| doc_09 (image) | total | unreadable (blot) |
| doc_11 (PDF) | tax | missing |
| doc_15 (image) | total | printed total does not match subtotal + tax |
| doc_17 (PDF) | supplier | missing |
| doc_22 (PDF) | date | unreadable (blot) |
| doc_24 (image) | invoice_number | unreadable (blot) |
| doc_26 (PDF) | total | printed total does not match subtotal + tax |
| doc_30 (image) | subtotal | missing |

## Rules for expected values

- A missing or unreadable value is `null`. The extractor should flag it, not guess or calculate it.
- A wrong printed total is kept as printed and marked `inconsistent`.
- `field_issues` names each problem field. It is empty for clean documents.
- Dates are written as `YYYY-MM-DD`, money as plain numbers in PKR.
- An unreadable value is never drawn under the blot, so it cannot be read from the PDF text.

## JSON schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Invoice",
  "type": "object",
  "additionalProperties": false,
  "required": ["supplier", "invoice_number", "date", "currency", "line_items", "subtotal", "tax", "total", "field_issues"],
  "properties": {
    "supplier": {"type": ["string", "null"]},
    "invoice_number": {"type": ["string", "null"]},
    "date": {"type": ["string", "null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
    "currency": {"const": "PKR"},
    "line_items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["description", "quantity", "unit_price", "amount"],
        "properties": {
          "description": {"type": "string"},
          "quantity": {"type": "integer", "minimum": 1},
          "unit_price": {"type": "number", "minimum": 0},
          "amount": {"type": "number", "minimum": 0}
        }
      }
    },
    "subtotal": {"type": ["number", "null"]},
    "tax": {"type": ["number", "null"]},
    "total": {"type": ["number", "null"]},
    "field_issues": {
      "type": "object",
      "additionalProperties": {"enum": ["missing", "unreadable", "inconsistent"]}
    }
  }
}
```

## Task 2: extraction with a refusal rule

Text is read with `pypdf` (PDFs) or Tesseract OCR (images), then sent with the schema to `openai/gpt-oss-20b` on Groq. The prompt is in `prompt.txt`.

### Setup

1. `pip install -r requirements.txt`
2. Images need Tesseract OCR installed. On Windows use the installer linked from https://github.com/UB-Mannheim/tesseract/wiki and keep the default folder.
3. Set a free Groq key (PowerShell): `$env:GROQ_API_KEY="your-key"`. Never commit it. To use a local Ollama model instead, add `--provider local`.

### Run

```
python extract.py data/documents
python extract.py bad_inputs --out results_bad
python -m pytest -q
```

Results are written to `results/`, one JSON file per document. Every document is logged to `logs/calls.jsonl` with the time, the input sent to the model, its output and any error. A file that cannot be read is logged with no input, because no call is made.

### Refusal rule

- A value that is not available is `null`, marked `missing` or `unreadable`, with a short reason.
- The code decides which: if the field's label is printed it is `unreadable`, otherwise `missing`. The supplier has no label, so the model's answer is used.
- Code checks every supplier, invoice number, date and money field against the document text. A value that cannot be found there is removed.
- A printed total that does not equal subtotal + tax is kept and marked `inconsistent`.
- Empty, damaged or blank files and model errors give `"status": "failed"` and the run carries on.

### Results (2 January 2027)

- All 30 documents gave a result. Supplier, invoice number, date, subtotal, tax and total matched the expected files for all 30. Line items were not checked.
- Exactly the 10 problem documents were flagged.
- The three files in `bad_inputs` failed cleanly with a logged error.
- An earlier run caught 9 of the 10 problem documents, missing the subtotal on `doc_30` and wrongly flagging the supplier on `doc_29`. The rules and prompt were fixed after that.

Saved output is in `results/`, `results_bad/` and `results_extra/`, and the call log is `logs/calls.jsonl`.

### Limits

- The text check confirms a value appears in the document, not that it is in the right field.
- Line items are not checked against the text.
- A value is only accepted if a known label is printed (English labels such as `Total` or `Bill No.`). Other wordings would be reported as missing.
- The rules and prompt were adjusted using the sample set, so results on it are likely better than on new documents.
- OCR can misread images, and the model can confuse `missing` with `unreadable`.
- PDF text is read from the text layer, so a stain drawn over existing text is not seen and the hidden value would be extracted.

## Labels the extractor recognises

A value is only accepted if one of these labels is printed (capital letters do not matter). Otherwise it is returned as `null`, marked `missing`, even if the document shows it under other wording.

| Field | Labels |
|---|---|
| invoice_number | `No:`, `Ref #`, `Bill No` |
| date | `Date`, `Dated` |
| subtotal | `Subtotal`, `Sub total` |
| tax | `Tax`, `GST` |
| total | `Total`, `Amount due` |

The supplier needs no label. For example, `Invoice Number`, `Issued on` and `Amount Payable` are not recognised.

## Extra invoices with different wording

```
python make_extra.py
python extract.py extra_inputs --out results_extra
```

| File | What it tests | Result |
|---|---|---|
| `extra_1` | Values under unfamiliar labels | Invoice number, date, subtotal and total came back `null` although printed. Tax is absent and `null` |
| `extra_2` | No invoice number or tax | Both `null`, other fields read |
| `extra_3` | No date | Date `null`, other fields read |

## Task 3: validation before saving

`extract.py` runs the rules in `validate.py` before it saves each result. Every extracted invoice gets `"status": "ok"` or `"needs-review"`, with `review_reasons` in plain English. Files that could not be read stay `failed`.

To re-check saved results without calling the model: `python validate.py results`

Rules:

- Supplier, invoice number, date, subtotal, tax and total must be present.
- The date must be a real date and not in the future.
- Subtotal, tax and total must not be negative.
- There must be line items, and quantity x unit price must equal each line amount.
- Line amounts must add up to the subtotal.
- Subtotal plus tax must equal the total.

Tests: `python -m pytest -q`

### Flag, do not auto-correct

A mismatch shows that something is wrong, not which number is wrong. Changing a value could lead staff to pay an amount that is not on the invoice. The cost is that a person must check each flagged invoice. Full note: [DECISION.md](DECISION.md).
