import fitz
from pathlib import Path
src = Path(r"D:\repos\apcore\test-invoices")
out = Path(r"C:\temp\claude\s\949873792436\scratchpad\vision\ds")
for stem in ["fattura-italiana-1","fattura-italiana-2","fattura-italiana-3","fattura-sporca-1","fattura-sporca-2","fattura-sporca-3"]:
    doc = fitz.open(str(src / f"{stem}.pdf"))
    pix = doc[0].get_pixmap(dpi=150)
    pix.save(str(out / f"{stem}.jpg"))
    print(stem, "pages", len(doc), pix.width, "x", pix.height)
