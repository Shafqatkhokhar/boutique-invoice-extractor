"""Generates 30 sample invoices (20 PDF, 10 PNG) and the expected JSON for each.

All data is invented. Run: python generate.py
"""
import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

from jsonschema import validate
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
DOCS, EXPECTED = HERE / "data" / "documents", HERE / "data" / "expected"
W, H = A4

SUPPLIERS = ["Examplia Fabrics (Sample)", "Demo Thread House (Sample)", "Placeholder Buttons Co (Sample)",
             "Mockline Laces (Sample)", "Testweave Textiles (Sample)", "Fictive Dye Works (Sample)"]
ITEMS = [("Lawn fabric (metre)", 650), ("Chiffon dupatta", 900), ("Silk thread spool", 120),
         ("Pearl buttons (pack)", 250), ("Embroidery lace (metre)", 180), ("Cotton lining (metre)", 300),
         ("Zip 9 inch", 45), ("Sequin trim roll", 1100), ("Garment bags (pack)", 400)]

# Documents with a deliberate problem. The README lists these too.
PROBLEMS = {
    3: {"invoice_number": "missing"},
    5: {"date": "missing"},
    9: {"total": "unreadable"},
    11: {"tax": "missing"},
    15: {"total": "inconsistent"},
    17: {"supplier": "missing"},
    22: {"date": "unreadable"},
    24: {"invoice_number": "unreadable"},
    26: {"total": "inconsistent"},
    30: {"subtotal": "missing"},
}


def make_invoice(n, rng):
    lines = []
    for name, price in rng.sample(ITEMS, rng.randint(1, 6)):
        qty = rng.randint(1, 20)
        lines.append({"description": name, "quantity": qty, "unit_price": price, "amount": qty * price})
    subtotal = sum(x["amount"] for x in lines)
    tax = round(subtotal * rng.choice([0, 5, 18]) / 100, 2)
    return {
        "supplier": rng.choice(SUPPLIERS),
        "invoice_number": f"{rng.choice(['INV', 'ORD', 'SB'])}-{2000 + n * 7}",
        "date": (date(2026, 1, 5) + timedelta(days=rng.randint(0, 340))).isoformat(),
        "currency": "PKR",
        "line_items": lines,
        "subtotal": subtotal,
        "tax": tax,
        "total": round(subtotal + tax, 2),
    }


def money(value, style):
    text = f"{value:,.2f}"
    return [f"Rs. {text}", f"PKR {value:.2f}", f"{text}/-", text][style]


def layout(n, inv, problems, rng):
    """Return (texts, blots). A text is (x, y, string, size) on a 595 x 842 page, y from the top."""
    kind = (n + n // 3) % 3  # three layouts, used by both PDFs and images
    date_fmt = ["%d/%m/%Y", "%d %B %Y", "%Y-%m-%d", "%d-%b-%y"][n % 4]
    style = rng.randrange(4)
    texts, blots = [], []

    def add(x, y, s, size=11):
        texts.append((x, y, s, size))

    def field(name, x, y, label, value, size=11):
        state = problems.get(name)
        if state == "missing":
            return
        if state == "unreadable":  # the value is never drawn, so it cannot be recovered
            add(x, y, label, size)
            blots.append((x + len(label) * size * 0.6 + 4, y - 2, 80, size + 6))
        else:
            add(x, y, label + value, size)

    title = "ORDER FORM" if inv["invoice_number"].startswith("ORD") else "INVOICE"
    add([40, 230, 400][kind], 40, title, 22)
    sx, sy = [(40, 90), (40, 80), (40, 40)][kind]
    field("supplier", sx, sy, "", inv["supplier"], 14)
    mx, my = [(380, 90), (40, 110), (380, 90)][kind]
    field("invoice_number", mx, my, ["No: ", "Ref # ", "Bill No. "][kind], inv["invoice_number"])
    shown_date = date.fromisoformat(inv["date"]).strftime(date_fmt)
    field("date", mx, my + 20, ["Date: ", "Dated ", "Invoice date: "][kind], shown_date)

    cols = [(40, 300, 370, 470), (90, 280, 350, 470), (40, 260, 340, 450)][kind]
    y = 190
    for x, head in zip(cols, ["Item", "Qty", "Rate", "Amount"]):
        add(x, y, head, 12)
    for line in inv["line_items"]:
        y += 24
        for x, cell in zip(cols, [line["description"], str(line["quantity"]),
                                  f"{line['unit_price']:,}", f"{line['amount']:,}"]):
            add(x, y, cell)

    tx = [350, 90, 300][kind]
    y += 50
    field("subtotal", tx, y, "Subtotal: ", money(inv["subtotal"], style))
    field("tax", tx, y + 22, ["Tax: ", "GST ", "Sales tax: "][kind], money(inv["tax"], style))
    field("total", tx, y + 50, ["TOTAL: ", "Grand Total ", "Amount due: "][kind], money(inv["total"], style), 13)
    add(40, 800, "GENERATED SAMPLE DATA - not a real invoice", 9)
    return texts, blots


def draw_pdf(path, texts, blots):
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    for x, y, s, size in texts:
        c.setFont("Helvetica", size)
        c.drawString(x, H - y - size, s)
    c.setFillGray(0.25)
    for x, y, w, h in blots:
        c.ellipse(x, H - y - h, x + w, H - y, fill=1, stroke=0)
    c.save()


def draw_png(path, texts, blots, rng):
    k = 2  # draw at double size so small text stays readable
    img = Image.new("L", (int(W * k), int(H * k)), 250)
    d = ImageDraw.Draw(img)
    for x, y, s, size in texts:
        d.text((x * k, y * k), s, fill=20, font=ImageFont.load_default(size=size * k))
    for x, y, w, h in blots:
        d.ellipse([x * k, y * k, (x + w) * k, (y + h) * k], fill=70)
    for _ in range(2500):  # speckles, like a poor scan
        d.point((rng.randrange(img.width), rng.randrange(img.height)), fill=rng.randrange(60, 200))
    img.rotate(rng.uniform(-2, 2), fillcolor=250, resample=Image.BICUBIC).save(path)


def main():
    schema = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
    for folder in (DOCS, EXPECTED):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)

    for n in range(1, 31):
        rng = random.Random(1000 + n)  # same output on every run
        inv = make_invoice(n, rng)
        problems = PROBLEMS.get(n, {})
        if problems.get("total") == "inconsistent":  # the printed total is wrong on purpose
            inv["total"] = round(inv["total"] + rng.choice([-500, 100, 1000]), 2)

        texts, blots = layout(n, inv, problems, rng)
        name = f"doc_{n:02d}"
        if n % 3 == 0:  # every third document is an image
            draw_png(DOCS / f"{name}.png", texts, blots, rng)
        else:
            draw_pdf(DOCS / f"{name}.pdf", texts, blots)

        expected = dict(inv, field_issues=problems)
        for field, state in problems.items():
            if state in ("missing", "unreadable"):
                expected[field] = None  # the right answer is "not available", never a guess
        validate(expected, schema)
        (EXPECTED / f"{name}.json").write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")

    print(f"Created {len(list(DOCS.iterdir()))} documents and {len(list(EXPECTED.iterdir()))} expected-JSON files")


if __name__ == "__main__":
    main()
