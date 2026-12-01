import pandas as pd
import pytest

from src.database.database import connect, get_reports
from src.database.load_data import (
    MEASUREMENT_COLUMNS,
    _parse_range,
    load_all_measurements,
    load_dashboard_stats,
    load_patient_trends,
    save_report_data,
)


@pytest.fixture
def db(tmp_path):
    return tmp_path / "test.db"


def lab_a_records():
    return [
        {"source_file": "lab_a_2021-03-15.pdf", "page_number": 1,
         "raw_test_name": "Hemoglobin", "raw_value": 13.1, "raw_unit": "g/dL",
         "raw_reference_range": "12.0 - 15.5", "raw_flag": None,
         "canonical_test": "Hemoglobin", "canonical_value": 13.1,
         "canonical_unit": "g/dL", "confidence": 1.0, "needs_review": False,
         "match_type": "exact"},
        {"source_file": "lab_a_2021-03-15.pdf", "page_number": 1,
         "raw_test_name": "Cholesterol, Total", "raw_value": 214, "raw_unit": "mg/dL",
         "raw_reference_range": "<200", "raw_flag": "H",
         "canonical_test": "Total Cholesterol", "canonical_value": 214.0,
         "canonical_unit": "mg/dL", "confidence": 0.95, "needs_review": True,
         "match_type": "fuzzy"},
    ]


def lab_b_records():
    return [
        {"source_file": "lab_b_2023-06-02.pdf", "page_number": 1,
         "raw_test_name": "Hb", "raw_value": 128, "raw_unit": "g/L",
         "raw_reference_range": "120 \u2013 155", "raw_flag": None,
         "canonical_test": "Hemoglobin", "canonical_value": 12.8,
         "canonical_unit": "g/dL", "confidence": 1.0, "needs_review": False,
         "match_type": "exact"},
    ]


def test_save_success_returns_status_and_counts(db):
    result = save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    assert result["status"] == "success"
    assert result["measurements_saved"] == 2
    assert result["report_id"] == 1


def test_save_accepts_a_dataframe(db):
    result = save_report_data(pd.DataFrame(lab_a_records()),
                              "lab_a_2021-03-15.pdf", db_path=db)
    assert result["measurements_saved"] == 2


def test_duplicate_report_is_not_saved_twice(db):
    first = save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    second = save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    assert second == {"status": "duplicate", "report_id": first["report_id"],
                      "measurements_saved": 0}
    assert len(load_all_measurements(db_path=db)) == 2


def test_duplicate_is_found_even_with_a_folder_in_the_name(db):
    save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    result = save_report_data(lab_a_records(),
                              "data/raw_pdfs/synthetic/lab_a_2021-03-15.pdf",
                              db_path=db)
    assert result["status"] == "duplicate"


def test_date_and_lab_are_taken_from_the_file_name(db):
    save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    with connect(db) as conn:
        report = get_reports(conn)[0]
    assert report.report_date == "2021-03-15"
    assert report.lab_name == "Lab A"
    assert report.page_count == 1
    assert report.is_synthetic is True


def test_date_and_lab_can_be_given(db):
    save_report_data(lab_a_records(), "scan.pdf", report_date="2020-01-01",
                     lab_name="City Lab", db_path=db)
    with connect(db) as conn:
        report = get_reports(conn)[0]
    assert report.report_date == "2020-01-01"
    assert report.lab_name == "City Lab"


def test_raw_and_canonical_values_are_both_saved(db):
    save_report_data(lab_b_records(), "lab_b_2023-06-02.pdf", db_path=db)
    row = load_all_measurements(db_path=db).iloc[0]
    assert row["raw_test_name"] == "Hb"
    assert row["raw_value"] == "128"
    assert row["raw_unit"] == "g/L"
    assert row["canonical_test"] == "Hemoglobin"
    assert row["canonical_value"] == 12.8
    assert row["canonical_unit"] == "g/dL"


def test_missing_values_become_none_not_nan(db):
    records = pd.DataFrame(lab_a_records())
    save_report_data(records, "lab_a_2021-03-15.pdf", db_path=db)
    data = load_all_measurements(db_path=db)
    assert pd.isna(data.iloc[0]["raw_flag"])
    assert data.iloc[0]["status"] == "Normal"


def test_reference_range_is_saved_in_the_canonical_unit(db):
    save_report_data(lab_b_records(), "lab_b_2023-06-02.pdf", db_path=db)
    row = load_all_measurements(db_path=db).iloc[0]
    assert row["raw_reference_range"] == "120 \u2013 155"
    assert row["ref_low"] == 12.0
    assert row["ref_high"] == 15.5


def test_status_uses_the_lab_flag(db):
    save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    data = load_all_measurements(db_path=db)
    cholesterol = data[data["canonical_test"] == "Total Cholesterol"].iloc[0]
    assert cholesterol["status"] == "High"
    assert cholesterol["ref_high"] == 200.0
    assert pd.isna(cholesterol["ref_low"])
    assert bool(cholesterol["needs_review"]) is True


@pytest.mark.parametrize("text, expected", [
    ("12.0 - 15.5", (12.0, 15.5)),
    ("70-99", (70.0, 99.0)),
    ("<200", (None, 200.0)),
    (">40", (40.0, None)),
    ("not a range", (None, None)),
    (None, (None, None)),
])
def test_parse_range(text, expected):
    assert _parse_range(text) == expected


def test_bad_record_saves_nothing(db):
    records = lab_a_records()
    records[1]["raw_test_name"] = ""
    with pytest.raises(ValueError):
        save_report_data(records, "lab_a_2021-03-15.pdf", db_path=db)
    with connect(db) as conn:
        assert get_reports(conn) == []


def test_empty_records_are_rejected(db):
    with pytest.raises(ValueError):
        save_report_data([], "lab_a_2021-03-15.pdf", db_path=db)


def test_load_all_measurements_empty_database(db):
    data = load_all_measurements(db_path=db)
    assert data.empty
    assert list(data.columns) == MEASUREMENT_COLUMNS


def test_dashboard_stats(db):
    assert load_dashboard_stats(db_path=db) == {
        "reports": 0, "measurements": 0, "unique_tests": 0, "needs_review": 0}
    save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    save_report_data(lab_b_records(), "lab_b_2023-06-02.pdf", db_path=db)
    assert load_dashboard_stats(db_path=db) == {
        "reports": 2, "measurements": 3, "unique_tests": 2, "needs_review": 1}


def test_patient_trends_are_sorted_by_date(db):
    save_report_data(lab_b_records(), "lab_b_2023-06-02.pdf", db_path=db)
    save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    data = load_patient_trends(canonical_test="Hemoglobin", db_path=db)
    assert list(data["canonical_value"]) == [13.1, 12.8]
    assert list(data["canonical_unit"]) == ["g/dL", "g/dL"]
    assert data["report_date"].is_monotonic_increasing
    assert pd.api.types.is_datetime64_any_dtype(data["report_date"])


def test_patient_trends_all_tests_and_unknown_patient(db):
    save_report_data(lab_a_records(), "lab_a_2021-03-15.pdf", db_path=db)
    assert len(load_patient_trends(db_path=db)) == 2
    assert load_patient_trends(patient_name="Nobody", db_path=db).empty
    assert load_patient_trends(canonical_test="TSH", db_path=db).empty 