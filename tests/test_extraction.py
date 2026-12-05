
from pathlib import Path

import pandas as pd

from src.extraction.table_extractor import (
    extract_measurements,
    extract_all_reports,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SYNTHETIC_DIR = PROJECT_ROOT / "data" / "raw_pdfs" / "synthetic"
GROUND_TRUTH = PROJECT_ROOT / "scripts" / "ground_truth_measurements.csv"


def normalize_range(value):
    """Normalize dash characters and spaces for comparison."""
    return (
        str(value)
        .replace("–", "-")
        .replace("—", "-")
        .replace("−", "-")
        .replace(" ", "")
        .strip()
    )


def test_lab_a_extracts_nine_measurements():
    pdf = SYNTHETIC_DIR / "lab_a_2021-03-15.pdf"
    records = extract_measurements(pdf)

    assert len(records) == 9


def test_lab_b_extracts_nine_measurements():
    pdf = SYNTHETIC_DIR / "lab_b_2023-06-02.pdf"
    records = extract_measurements(pdf)

    assert len(records) == 9


def test_lab_c_extracts_ten_measurements():
    pdf = SYNTHETIC_DIR / "lab_c_2025-02-20.pdf"
    records = extract_measurements(pdf)

    assert len(records) == 10


def test_lab_c_preserves_page_numbers():
    pdf = SYNTHETIC_DIR / "lab_c_2025-02-20.pdf"
    records = extract_measurements(pdf)

    page_numbers = {record["page_number"] for record in records}

    assert page_numbers == {1, 2}


def test_all_reports_match_ground_truth_count():
    records = extract_all_reports()
    expected = pd.read_csv(GROUND_TRUTH)

    assert len(records) == len(expected)


def test_extraction_matches_ground_truth():
    extracted = pd.DataFrame(extract_all_reports())
    expected = pd.read_csv(GROUND_TRUTH)

    columns = [
        "source_file",
        "page_number",
        "raw_test_name",
        "raw_value",
        "raw_unit",
        "raw_reference_range",
        "raw_flag",
    ]

    extracted = extracted[columns].fillna("")
    expected = expected[columns].fillna("")

    extracted["raw_reference_range"] = (
        extracted["raw_reference_range"].map(normalize_range)
    )

    expected["raw_reference_range"] = (
        expected["raw_reference_range"].map(normalize_range)
    )

    sort_columns = ["source_file", "page_number", "raw_test_name"]

    extracted = (
        extracted.sort_values(sort_columns).reset_index(drop=True)
    )

    expected = (
        expected.sort_values(sort_columns).reset_index(drop=True)
    )

    pd.testing.assert_frame_equal(extracted, expected)
