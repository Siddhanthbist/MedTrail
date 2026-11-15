import fitz  # PyMuPDF
from pathlib import Path

src = Path("data/raw_pdfs/synthetic")   # change if your PDFs are elsewhere
out = Path("figures")
out.mkdir(exist_ok=True)

files = {
    "lab_a_2021-03-15.pdf": "lab_a.png",
    "lab_b_2023-06-02.pdf": "lab_b.png",
    "lab_c_2025-02-20.pdf": "lab_c.png",
}

for pdf_name, png_name in files.items():
    page = fitz.open(src / pdf_name)[0]
    r = page.rect
    clip = fitz.Rect(0, 0, r.width, r.height * 0.6)
    page.get_pixmap(dpi=150, clip=clip).save(out / png_name)
    print("saved", out / png_name)