'''
Description: This script makes a small PNG picture at the top part of page 1 for every synthetic PDF, so we can use them in the report.
Step for How to run (from the project folder): python scripts/make_figures.py
'''

import fitz  # PyMuPDF
from pathlib import Path

#This the project folder, PDF folder and figures folder
root = Path(__file__).resolve().parents[1]
src = root / "data" / "raw_pdfs" / "synthetic"
out = root / "figures"
out.mkdir(exist_ok=True)

# get all the PDFs in the folder (no need to write each name)
pdf_files = sorted(src.glob("*.pdf"))
if not pdf_files:
    raise SystemExit(f"No PDFs found in {src}. Run scripts/generate_sample_reports.py first.")

#Here we go through each PDF
for pdf in pdf_files:
    doc = fitz.open(pdf)
    page = doc[0]
    r = page.rect
    clip = fitz.Rect(0, 0, r.width, r.height * 0.6)
    #The PNG gets the same name as the PDF
    png = out / (pdf.stem + ".png")
    page.get_pixmap(dpi=150, clip=clip).save(png)
    doc.close()
    print("saved", png)

print(f"Saved {len(pdf_files)} images in {out}")