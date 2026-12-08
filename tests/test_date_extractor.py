
from pathlib import Path

import pdfplumber
import pytest

from src.extraction.date_extractor import extract_report_date


def test_collection_date_textual_format():
    text = """
    Collection Date :
    05 May 2023 08:17
    Reporting Date :
    05 May 2023 12:08
    """

    assert extract_report_date(text) == "2023-05-05"


def test_collection_date_preferred():
    text = """
    Collection Date: 04 May 2023
    Reporting Date: 05 May 2023
    """

    assert extract_report_date(text) == "2023-05-04"


def test_reporting_date_fallback():
    text = "Reporting Date: 05 May 2023"

    assert extract_report_date(text) == "2023-05-05"


def test_iso_date():
    text = "Collection Date: 2023-05-05"

    assert extract_report_date(text) == "2023-05-05"


def test_missing_date_returns_none():
    text = "Laboratory report with no date"

    assert extract_report_date(text) is None


#Here we test the Collected label which is used in the synthetic reports
def test_collected_label_iso_format():
    text = "Collected: 2021-03-15 Ordering physician: Dr. A. Example"

    assert extract_report_date(text) == "2021-03-15"


def test_collected_label_other_formats():
    assert extract_report_date("Collected: 15/03/2021") == "2021-03-15"
    assert extract_report_date("Collected: 15 Mar 2021") == "2021-03-15"
    assert extract_report_date("Collected Date: 2021-03-15") == "2021-03-15"


def test_collection_date_is_preferred_over_collected():
    text = "Collected: 2021-03-18 Collection Date: 2021-03-15"

    assert extract_report_date(text) == "2021-03-15"


def test_collected_is_preferred_over_report_date():
    text = "Report Date: 2021-03-20 Collected: 2021-03-18"

    assert extract_report_date(text) == "2021-03-18"


#Here we check that no date is invented when it is missing or wrong
def test_missing_date_gives_none():
    assert extract_report_date("Patient: Jordan Sample Glucose 98 mg/dL") is None


def test_invalid_collected_date_gives_none():
    assert extract_report_date("Collected: 99-99-2021") is None


#Here we check all synthetic pdfs, the date in the pdf must match the file name
SYNTHETIC_PDFS = sorted(
    (Path(__file__).resolve().parents[1] / "data" / "raw_pdfs" / "synthetic").glob("*.pdf")
)


def test_synthetic_pdfs_exist():
    assert len(SYNTHETIC_PDFS) > 0


@pytest.mark.parametrize("pdf_path", SYNTHETIC_PDFS, ids=lambda p: p.name)
def test_synthetic_pdf_dates_are_found(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        text = pdf.pages[0].extract_text() or ""

    assert extract_report_date(text) == pdf_path.stem[-10:]
