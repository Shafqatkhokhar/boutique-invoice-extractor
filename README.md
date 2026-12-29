# Aanchal Boutique Invoice Extractor

**All documents in this repository are generated sample data.** The suppliers, items, numbers and prices are invented. No real supplier is named and nothing here is a real invoice.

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
