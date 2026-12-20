import fitz
from pathlib import Path
doc = fitz.open(r"D:\repos\apcore\test-invoices\fattura-italiana-3.pdf")
pages = [p.get_pixmap(dpi=150) for p in doc]
W = max(p.width for p in pages); H = sum(p.height for p in pages)
canvas = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, W, H), False)
canvas.set_rect(canvas.irect, (255, 255, 255))
y = 0
for p in pages:
    canvas.copy(p, fitz.IRect(0, y, p.width, y + p.height)); y += p.height
canvas.save(r"C:\temp\claude\s\949873792436\scratchpad\vision\ds\fattura-italiana-3.jpg")
print("pages", len(pages), "size", W, H)
