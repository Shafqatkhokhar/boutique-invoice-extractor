from pathlib import Path
from reportlab.pdfgen import canvas

DOCS = {
    "extra_1": ["Sampleton Trims (Sample)", "Invoice Number: A-551", "Issued on 3 March 2026", "",
                "Ribbon roll    4 x 600 = 2,400", "", "Amount Payable: 2,400"],
    "extra_2": ["Mockford Tailoring Supplies (Sample)", "Date: 12/04/2026", "",
                "Lining cloth    10 x 300 = 3,000", "", "Subtotal 3,000", "Total 3,000"],
    "extra_3": ["Demoville Embroidery (Sample)", "Bill No. 778", "",
                "Motif patch    20 x 50 = 1,000", "", "Sub Total: 1,000", "GST: 180", "Total Due: 1,180"],
}

folder = Path("extra_inputs")
folder.mkdir(exist_ok=True)
for name, lines in DOCS.items():
    c = canvas.Canvas(str(folder / f"{name}.pdf"), invariant=1)
    for i, line in enumerate(lines + ["", "GENERATED SAMPLE DATA - not a real invoice"]):
        c.drawString(60, 780 - i * 22, line)
    c.save()
print("Created 3 extra invoices")
