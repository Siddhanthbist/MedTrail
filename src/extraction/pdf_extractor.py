from pathlib import Path
import csv
import fitz  # PyMuPDF


# Project directories
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_PDF_DIR = PROJECT_ROOT / "data" / "raw_pdfs"
RAW_TEXT_DIR = PROJECT_ROOT / "data" / "raw_text"

RAW_TEXT_DIR.mkdir(parents=True, exist_ok=True)


# Extract text from one PDF
def extract_pdf(pdf_path: Path):
    """
    Extract text from a PDF page by page.

    Returns:
        list of dictionaries containing:
        - source_file
        - page_number
        - text
    """

    pages = []

    document = fitz.open(pdf_path)

    try:
        for page_number, page in enumerate(document, start=1):

            text = page.get_text("text")

            pages.append(
                {
                    "source_file": pdf_path.name,
                    "page_number": page_number,
                    "text": text,
                }
            )

    finally:
        document.close()

    return pages


# Save extracted text

def save_report_text(pdf_path: Path, pages):
    """
    Save the complete extracted text for one PDF.
    """

    output_file = RAW_TEXT_DIR / f"{pdf_path.stem}.txt"

    with output_file.open("w", encoding="utf-8") as file:

        for page in pages:

            file.write(
                f"\n{'=' * 80}\n"
                f"PAGE {page['page_number']}\n"
                f"{'=' * 80}\n\n"
            )

            file.write(page["text"])

            file.write("\n")

    return output_file


# Save page-level extraction index

def save_extraction_index(all_pages):
    """
    Save page-level extraction information into CSV.
    """

    output_file = RAW_TEXT_DIR / "extraction_index.csv"

    with output_file.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "source_file",
                "page_number",
                "text_length",
            ],
        )

        writer.writeheader()

        for page in all_pages:

            writer.writerow(
                {
                    "source_file": page["source_file"],
                    "page_number": page["page_number"],
                    "text_length": len(page["text"]),
                }
            )

    return output_file



# Main pipeline

def main():

    pdf_files = sorted(RAW_PDF_DIR.rglob("*.pdf"))

    if not pdf_files:
        print("ERROR: No PDF files found.")
        print(f"Expected PDFs in: {RAW_PDF_DIR}")
        return

    print("=" * 60)
    print("HEALTH REPORT PDF EXTRACTION")
    print("=" * 60)

    all_pages = []

    for pdf_path in pdf_files:

        print(f"\nProcessing: {pdf_path.name}")

        pages = extract_pdf(pdf_path)

        output_file = save_report_text(
            pdf_path,
            pages
        )

        all_pages.extend(pages)

        print(f"Pages extracted : {len(pages)}")
        print(f"Output file     : {output_file}")

    index_file = save_extraction_index(all_pages)

    print("\n" + "=" * 60)
    print("EXTRACTION COMPLETE")
    print("=" * 60)

    print(f"PDF files processed : {len(pdf_files)}")
    print(f"Total pages         : {len(all_pages)}")
    print(f"Raw text directory  : {RAW_TEXT_DIR}")
    print(f"Index file          : {index_file}")


# Program entry point

if __name__ == "__main__":
    main()