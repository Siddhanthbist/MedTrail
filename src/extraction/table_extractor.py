
import re
from pathlib import Path

import pdfplumber
import pandas as pd

# PROJECT DIRECTORIES

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SYNTHETIC_DIR = PROJECT_ROOT / "data" / "raw_pdfs" / "synthetic"
OUTPUT_DIR = PROJECT_ROOT / "data" / "interim"


# MEASUREMENT PATTERN

MEASUREMENT_PATTERN = re.compile(
    r"^(?P<test_name>.+?)\s+"
    r"(?P<value>\d+(?:\.\d+)?)\s+"
    r"(?P<unit>%|[A-Za-zµμ]+(?:/[A-Za-zµμ]+)?)\s+"
    r"(?P<reference>"
    r"(?:[<>]\s*\d+(?:\.\d+)?|"
    r"\d+(?:\.\d+)?\s*[-–—]\s*\d+(?:\.\d+)?)"
    r")\s*"
    r"(?P<flag>HIGH|LOW|NORMAL|H|L)?$",
    re.IGNORECASE
)


# EXTRACT MEASUREMENTS FROM ONE PDF

def extract_measurements(pdf_path):
    """
    Extract structured health measurements from a PDF.

    Supports:
    - Lab A: Grid-style report
    - Lab B: Borderless SI-unit report
    - Lab C: Two-page report

    Returns a list of dictionaries.
    """

    extracted_records = []

    with pdfplumber.open(pdf_path) as pdf:

        for page_number, page in enumerate(pdf.pages, start=1):

            text = page.extract_text()

            if not text:
                continue

            for line in text.splitlines():

                line = line.strip()

                match = MEASUREMENT_PATTERN.match(line)

                if not match:
                    continue

                data = match.groupdict()

                extracted_records.append({
                    "source_file": Path(pdf_path).name,
                    "page_number": page_number,
                    "raw_test_name": data["test_name"].strip(),
                    "raw_value": float(data["value"]),
                    "raw_unit": data["unit"],
                    "raw_reference_range": data["reference"].strip(),
                    "raw_flag": data["flag"] or ""
                })

    return extracted_records


# PROCESS ALL SYNTHETIC PDF REPORTS

def extract_all_reports():
    """
    Process all synthetic PDF reports recursively.
    """

    pdf_files = sorted(SYNTHETIC_DIR.rglob("*.pdf"))

    if not pdf_files:
        raise FileNotFoundError(
            f"No PDF files found in {SYNTHETIC_DIR}"
        )

    all_records = []

    for pdf_path in pdf_files:

        print(f"Processing: {pdf_path.name}")

        records = extract_measurements(pdf_path)

        print(f"Measurements extracted: {len(records)}")

        all_records.extend(records)

    return all_records


# SAVE EXTRACTED RECORDS

def save_records(records, output_path):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(records)

    df.to_csv(output_path, index=False)

    print("\nExtraction CSV saved:")
    print(output_path)

    return df


# MAIN PIPELINE

def main():

    print("MEDTRAIL - STRUCTURED PDF EXTRACTION")

    records = extract_all_reports()

    if not records:
        print("\nNo measurements were extracted.")
        return

    output_file = OUTPUT_DIR / "all_synthetic_extracted.csv"

    df = save_records(records, output_file)

    print("EXTRACTION SUMMARY")

    print("\nMeasurements by report:")

    print(
        df.groupby("source_file")
        .size()
        .to_string()
    )

    print(f"\nTotal measurements extracted: {len(df)}")

    print("\nExtracted records:")

    print(df.to_string(index=False))

    print("\nExtraction completed successfully.")


# PROGRAM ENTRY POINT

if __name__ == "__main__":
    main()
