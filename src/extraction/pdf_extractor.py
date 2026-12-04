
import re
from pathlib import Path
import pdfplumber
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_DIR = PROJECT_ROOT / "data" / "raw_pdfs" / "synthetic"
OUTPUT_DIR = PROJECT_ROOT / "data" / "interim"


# Existing synthetic report format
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


# Real laboratory report format
REAL_MEASUREMENT_PATTERN = re.compile(
    r"^(?P<test_name>.+?)\s+"
    r"(?P<value>[+-]?\d+(?:,\d{3})*(?:\.\d+)?)"
    r"\s*(?P<flag>[#*])?\s*"
    r"(?P<unit>(?:[A-Za-zµμ%][A-Za-zµμ0-9./]*|"
    r"/[A-Za-zµμ0-9./]+))?\s*"
    r"(?P<reference>"
    r"\[[^\]]+\]"
    r"|\([^()]*\)"
    r"|[<>]\s*\d+(?:\.\d+)?"
    r"| \d+(?:\.\d+)?\s*[-–—]\s*\d+(?:\.\d+)?"
    r")\s*.*$",
    re.IGNORECASE
)


def extract_measurements(pdf_path):
    extracted_records = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):

            text = page.extract_text()

            if not text:
                continue

            for line in text.splitlines():
                line = line.strip()

                if not line:
                    continue

                # First try the existing synthetic format
                match = MEASUREMENT_PATTERN.match(line)

                if match:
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

                    continue

                # Then try the real laboratory report format
                match = REAL_MEASUREMENT_PATTERN.match(line)

                if not match:
                    continue

                data = match.groupdict()

                test_name = data["test_name"].strip()

                # Remove the final method description, if present.
                # Example: Serum TSH (CLIA) -> Serum TSH
                test_name = re.sub(
                    r"\s*\([^()]*\)\s*$",
                    "",
                    test_name
                ).strip()

                reference = data["reference"].strip()

                # Remove surrounding brackets from reference range
                if reference.startswith("[") and reference.endswith("]"):
                    reference = reference[1:-1].strip()

                elif reference.startswith("(") and reference.endswith(")"):
                    reference = reference[1:-1].strip()

                value = data["value"].replace(",", "")

                extracted_records.append({
                    "source_file": Path(pdf_path).name,
                    "page_number": page_number,
                    "raw_test_name": test_name,
                    "raw_value": float(value),
                    "raw_unit": (data["unit"] or "").strip(),
                    "raw_reference_range": reference,
                    "raw_flag": data["flag"] or ""
                })

    return extracted_records


def extract_all_reports():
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


def save_records(records, output_path):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(records)
    df.to_csv(output_path, index=False)

    print("\nExtraction CSV saved:")
    print(output_path)

    return df


def main():
    print("MEDTRAIL - STRUCTURED PDF EXTRACTION")

    records = extract_all_reports()

    if not records:
        print("\nNo measurements were extracted.")
        return

    output_file = OUTPUT_DIR / "all_synthetic_extracted.csv"

    df = save_records(records, output_file)

    print("\nEXTRACTION SUMMARY")

    print("\nMeasurements by report:")
    print(df.groupby("source_file").size().to_string())

    print(f"\nTotal measurements extracted: {len(df)}")

    print("\nExtracted records:")
    print(df.to_string(index=False))

    print("\nExtraction completed successfully.")


if __name__ == "__main__":
    main()
