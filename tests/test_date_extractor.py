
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
